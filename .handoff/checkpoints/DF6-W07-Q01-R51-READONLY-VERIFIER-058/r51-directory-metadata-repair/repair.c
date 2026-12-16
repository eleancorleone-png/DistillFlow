/* R51 only. Normal UAC via build manifest; no networking or launch. */
#define PROFILE_R51 1
#define main fixed_verifier_main
#include "verify.c"
#undef main
#include <lm.h>
#include <aclapi.h>

static const wchar_t account[]=L"DFR51Review";
#define DIR_READ (FILE_READ_ATTRIBUTES|SYNCHRONIZE)

typedef struct {
    wchar_t path[MAX_PATH];
    HANDLE h;
    PSECURITY_DESCRIPTOR before;
    PACL orig, next;
    BOOL changed;
} Object;

static BOOL wpath(wchar_t *out,const wchar_t *root,const wchar_t *leaf){
    return swprintf(out,MAX_PATH,L"%ls\\%ls",root,leaf)>=0 && validpath(out);
}
static HANDLE security_handle(const wchar_t *p,BOOL dir){
    wchar_t lit[MAX_PATH],actual[MAX_PATH];
    if(!validpath(p)||swprintf(lit,MAX_PATH,L"\\\\?\\%ls",p)<0)return INVALID_HANDLE_VALUE;
    /* SetSecurityInfo on a MAXIMUM_ALLOWED handle does not propagate ACEs to children. */
    DWORD access=dir?MAXIMUM_ALLOWED:GENERIC_READ;
    HANDLE h=CreateFileW(lit,access,FILE_SHARE_READ,NULL,OPEN_EXISTING,
                 FILE_FLAG_OPEN_REPARSE_POINT|(dir?FILE_FLAG_BACKUP_SEMANTICS:0),NULL);
    if(h==INVALID_HANDLE_VALUE)return h;
    BY_HANDLE_FILE_INFORMATION i;
    DWORD n=GetFinalPathNameByHandleW(h,actual,MAX_PATH,FILE_NAME_NORMALIZED|VOLUME_NAME_DOS);
    if(GetFileType(h)!=FILE_TYPE_DISK||!n||n>=MAX_PATH||
       CompareStringOrdinal(lit,-1,actual,-1,TRUE)!=CSTR_EQUAL||!GetFileInformationByHandle(h,&i)||
       (i.dwFileAttributes&FILE_ATTRIBUTE_REPARSE_POINT)||
       (!!(i.dwFileAttributes&FILE_ATTRIBUTE_DIRECTORY)!=dir)||(!dir&&i.nNumberOfLinks!=1)){
       CloseHandle(h);return INVALID_HANDLE_VALUE;
    }
    return h;
}
static BOOL held_hash(HANDLE h,unsigned char *buf,const char *expected){
    LARGE_INTEGER a,z={0};
    DWORD n=0,e=0;
    unsigned char x;
    char out[65];
    return GetFileSizeEx(h,&a)&&a.QuadPart>0&&a.QuadPart<=CAP&&
           SetFilePointerEx(h,z,NULL,FILE_BEGIN)&&
           ReadFile(h,buf,(DWORD)a.QuadPart,&n,NULL)&&n==(DWORD)a.QuadPart&&
           ReadFile(h,&x,1,&e,NULL)&&!e&&sha(buf,n,out)&&!strcmp(out,expected);
}
static BOOL sameacl(PACL a,PACL b){
    ACL_SIZE_INFORMATION ai,bi;
    return a&&b&&GetAclInformation(a,&ai,sizeof ai,AclSizeInformation)&&
          GetAclInformation(b,&bi,sizeof bi,AclSizeInformation)&&ai.AclBytesInUse==bi.AclBytesInUse&&
          a->AclRevision==b->AclRevision&&a->AceCount==b->AceCount&&
          !memcmp((BYTE*)a+sizeof(ACL),(BYTE*)b+sizeof(ACL),ai.AclBytesInUse-sizeof(ACL));
}
static BOOL actual_acl(HANDLE h,PACL expected){
    PACL current=NULL;PSECURITY_DESCRIPTOR sd=NULL;
    DWORD x=GetSecurityInfo(h,SE_FILE_OBJECT,DACL_SECURITY_INFORMATION,NULL,NULL,&current,NULL,&sd);
    BOOL ok=x==ERROR_SUCCESS&&sameacl(current,expected);
    if(sd)LocalFree(sd);
    return ok;
}
static BOOL prepare(Object *o, PSID sid){
    EXPLICIT_ACCESS_W x;
    ZeroMemory(&x,sizeof(x));
    x.grfAccessPermissions=DIR_READ;
    x.grfAccessMode=GRANT_ACCESS;
    x.grfInheritance=NO_INHERITANCE;
    BuildTrusteeWithSidW(&x.Trustee,sid);
    if(SetEntriesInAclW(1,&x,o->orig,&o->next)!=ERROR_SUCCESS||!actual_acl(o->h,o->orig))return FALSE;
    /* Validate existing ACE bytes remain identical in the same order,
       with only the expected literal explicit new SID grant inserted. */
    if(o->next->AceCount!=o->orig->AceCount+1)return FALSE;
    WORD j=0;BOOL added=FALSE;
    for(WORD i=0;i<o->next->AceCount;i++){
        void *out=NULL,*old=NULL;
        if(!GetAce(o->next,i,&out))return FALSE;
        ACE_HEADER *a=out;
        if(j<o->orig->AceCount&&GetAce(o->orig,j,&old)){
            ACE_HEADER *b=old;
            if(a->AceSize==b->AceSize&&!memcmp(a,b,a->AceSize)){j++;continue;}
        }
        ACCESS_ALLOWED_ACE *c=out;
        if(added||a->AceType!=ACCESS_ALLOWED_ACE_TYPE||a->AceFlags||
           a->AceSize!=FIELD_OFFSET(ACCESS_ALLOWED_ACE,SidStart)+GetLengthSid(sid)||
           c->Mask!=DIR_READ||!EqualSid((PSID)&c->SidStart,sid))return FALSE;
        added=TRUE;
    }
    if(!added||j!=o->orig->AceCount)return FALSE;
    return TRUE;
}

static BOOL fixed_sid(const wchar_t *name,BYTE *out,DWORD size,BOOL need_disabled){
    LPUSER_INFO_4 u=NULL;
    if(NetUserGetInfo(NULL,name,4,(LPBYTE*)&u)!=NERR_Success)return FALSE;
    BOOL ok=u->usri4_user_sid&&IsValidSid(u->usri4_user_sid)&&
        u->usri4_priv==USER_PRIV_USER&&(u->usri4_flags&UF_NORMAL_ACCOUNT)&&
        (!need_disabled||(u->usri4_flags&UF_ACCOUNTDISABLE))&&
        CopySid(size,out,u->usri4_user_sid);
    NetApiBufferFree(u);
    return ok;
}
static BOOL only_users(void){
    BYTE users[SECURITY_MAX_SID_SIZE];DWORD z=sizeof users,nn=256,dd=256;
    SID_NAME_USE use;wchar_t group[256],domain[256];
    if(!CreateWellKnownSid(WinBuiltinUsersSid,NULL,users,&z)||
       !LookupAccountSidW(NULL,users,group,&nn,domain,&dd,&use))return FALSE;
    for(int i=0;i<2;i++){
        LPLOCALGROUP_USERS_INFO_0 row=NULL;DWORD read=0,total=0;
        NET_API_STATUS rc=NetUserGetLocalGroups(NULL,account,0,i?LG_INCLUDE_INDIRECT:0,
                 (LPBYTE*)&row,MAX_PREFERRED_LENGTH,&read,&total);
        BOOL ok=rc==NERR_Success&&read==1&&total==1&&row&&
                CompareStringOrdinal(group,-1,row[0].lgrui0_name,-1,TRUE)==CSTR_EQUAL;
        if(row)NetApiBufferFree(row);
        if(!ok)return FALSE;
    }
    return TRUE;
}
static BOOL expected_acl(PACL a,PSID observer,BOOL custody){
    BYTE system[SECURITY_MAX_SID_SIZE],admin[SECURITY_MAX_SID_SIZE];
    DWORD x=sizeof system,y=sizeof admin;
    if(a->AceCount!=3||!CreateWellKnownSid(WinLocalSystemSid,NULL,system,&x)||
       !CreateWellKnownSid(WinBuiltinAdministratorsSid,NULL,admin,&y))return FALSE;
    PSID want[]={system,admin,observer};
    DWORD masks[]={FILE_ALL_ACCESS,FILE_ALL_ACCESS,FILE_GENERIC_READ|FILE_GENERIC_EXECUTE|
        (custody?(FILE_GENERIC_WRITE|DELETE):0)};
    unsigned seen=0;
    for(WORD i=0;i<a->AceCount;i++){
        void *entry=NULL;
        if(!GetAce(a,i,&entry))return FALSE;
        ACCESS_ALLOWED_ACE *g=entry;
        if(g->Header.AceType!=ACCESS_ALLOWED_ACE_TYPE||
           g->Header.AceFlags!=(CONTAINER_INHERIT_ACE|OBJECT_INHERIT_ACE))return FALSE;
        unsigned j;
        for(j=0;j<3;j++)if(g->Header.AceSize==FIELD_OFFSET(ACCESS_ALLOWED_ACE,SidStart)+GetLengthSid(want[j])&&
              EqualSid(&g->SidStart,want[j])&&g->Mask==masks[j])break;
        if(j==3||(seen&(1u<<j)))return FALSE;
        seen|=1u<<j;
    }
    return seen==7;
}
static int launch(void){
    Object o[4];ZeroMemory(o,sizeof o);
    for(int i=0;i<4;i++)o[i].h=INVALID_HANDLE_VALUE;
    wchar_t pf[MAX_PATH],confirmation[16],leaf[100];
    char asciileaf[100];
    BYTE sid[SECURITY_MAX_SID_SIZE],observer[SECURITY_MAX_SID_SIZE],fresh[SECURITY_MAX_SID_SIZE];
    HANDLE anchors[MAX_PATH];size_t count=0;
    unsigned char *b=NULL;
    const char *reason="DISABLED_STANDARD_ACCOUNT";
    int ok=0;BOOL attempted=FALSE;
    if(!fixed_sid(account,sid,sizeof sid,TRUE)||!only_users()||
       !fixed_sid(L"DFR51Observer",observer,sizeof observer,FALSE)||EqualSid(sid,observer))goto end;
    reason="EXACT_LISTENER_FILENAME";
    puts("Paste the exact listener-<32 lowercase hex>.json basename (no path):");fflush(stdout);
    if(!readline(leaf,100)||wcslen(leaf)>=sizeof asciileaf)goto end;
    size_t leafn=wcslen(leaf);
    for(size_t i=0;i<=leafn;i++){if(leaf[i]>127)goto end;asciileaf[i]=(char)leaf[i];}
    if(!listener(asciileaf))goto end;
    reason="FIXED_PATHS";
    if(FAILED(SHGetFolderPathW(NULL,CSIDL_PROGRAM_FILES,NULL,SHGFP_TYPE_CURRENT,pf))||!validpath(pf)||
       !wpath(o[0].path,pf,L"DistillFlow-R51")||!wpath(o[1].path,o[0].path,L"Custody")||
       !wpath(o[2].path,o[1].path,L"R51-observer-offline-proof.json")||
       !wpath(o[3].path,o[1].path,leaf))goto end;
    for(size_t i=3;pf[i];++i)if(pf[i]=='\\'){
        pf[i]=0;HANDLE a=hold(pf,1);pf[i]='\\';
        if(a==INVALID_HANDLE_VALUE)goto end;
        anchors[count++]=a;
    }
    HANDLE a=hold(pf,1);
    if(a==INVALID_HANDLE_VALUE)goto end;
    anchors[count++]=a;
    reason="PROTECTED_OBJECT";
    for(int i=0;i<4;i++){
        o[i].h=security_handle(o[i].path,i<2);
        if(o[i].h==INVALID_HANDLE_VALUE)goto end;
    }
    reason="ARCHIVED_HASH";
    b=malloc(CAP);
    if(!b||!held_hash(o[2].h,b,offpin)||!held_hash(o[3].h,b,listenpin))goto end;
    reason="EXPECTED_DIRECTORY_ACL";
    for(int i=0;i<2;i++){
        PSID owner=NULL;
        if(GetSecurityInfo(o[i].h,SE_FILE_OBJECT,OWNER_SECURITY_INFORMATION|DACL_SECURITY_INFORMATION,
             &owner,NULL,&o[i].orig,NULL,&o[i].before)!=ERROR_SUCCESS||
           !owner||EqualSid(owner,sid)||!o[i].orig||!IsValidAcl(o[i].orig)||
           !expected_acl(o[i].orig,observer,i==1)||!prepare(o+i,sid))goto end;
    }
    reason="EXACT_FILE_DACL_SNAPSHOT";
    for(int i=2;i<4;i++){
        if(GetSecurityInfo(o[i].h,SE_FILE_OBJECT,DACL_SECURITY_INFORMATION,
             NULL,NULL,&o[i].orig,NULL,&o[i].before)!=ERROR_SUCCESS||
           !o[i].orig||!IsValidAcl(o[i].orig))goto end;
    }
    puts("Only DFR51Review gets read attributes + synchronize on the R51 root and Custody themselves.");
    puts("No list, traverse, inheritance, file ACL change, account change or trial. Account stays disabled.");
    puts("Type YES to apply exactly this, or anything else to decline:");fflush(stdout);
    reason="CONSENT";
    if(!readline(confirmation,16)||wcscmp(confirmation,L"YES"))goto end;
    reason="STATE_CHANGED";
    if(!fixed_sid(account,fresh,sizeof fresh,TRUE)||!EqualSid(sid,fresh)||!only_users()||
       !actual_acl(o[0].h,o[0].orig)||!actual_acl(o[1].h,o[1].orig)||
       !held_hash(o[2].h,b,offpin)||!held_hash(o[3].h,b,listenpin))goto end;
    reason="DIRECTORY_WRITE_OR_READBACK";
    for(int i=0;i<2;i++){
        if(!actual_acl(o[i].h,o[i].orig))goto end;
        attempted=TRUE;
        if(SetSecurityInfo(o[i].h,SE_FILE_OBJECT,DACL_SECURITY_INFORMATION,
                           NULL,NULL,o[i].next,NULL)!=ERROR_SUCCESS)goto end;
        o[i].changed=TRUE;
        if(!actual_acl(o[i].h,o[i].next))goto end;
    }
    reason="FINAL_PIN_OR_ACCOUNT_CHANGED";
    if(!fixed_sid(account,fresh,sizeof fresh,TRUE)||!EqualSid(sid,fresh)||!only_users()||
       !actual_acl(o[0].h,o[0].next)||!actual_acl(o[1].h,o[1].next)||
       !actual_acl(o[2].h,o[2].orig)||!actual_acl(o[3].h,o[3].orig)||
       !held_hash(o[2].h,b,offpin)||!held_hash(o[3].h,b,listenpin))goto end;
    puts("R51_DIRECTORY_METADATA_REPAIR_PASS_REVIEWER_DISABLED_NO_DISPATCH");
    ok=1;
end:
    if(!ok){
        printf("HOLD %s; no trial and no account changes.\n",reason);
        if(attempted)puts("A directory ACL write was attempted. Audit BOTH ACLs; do not rerun automatically.");
        else puts("No ACL writes attempted.");
        if(o[0].changed)puts("R51 root ACL write reported success.");
        if(o[1].changed)puts("R51 Custody ACL write reported success.");
    }
    if(b){SecureZeroMemory(b,CAP);free(b);}
    for(int i=3;i>=0;i--){
        if(o[i].next)LocalFree(o[i].next);
        if(o[i].before)LocalFree(o[i].before);
        if(o[i].h!=INVALID_HANDLE_VALUE)CloseHandle(o[i].h);
    }
    while(count)CloseHandle(anchors[--count]);
    return ok;
}

int main(int argc,char **argv){
    (void)argv;HANDLE t=NULL;DWORD n=0,mode=0;TOKEN_ELEVATION e;
    if(argc!=1||!GetConsoleMode(GetStdHandle(STD_OUTPUT_HANDLE),&mode)||
       !GetConsoleMode(GetStdHandle(STD_INPUT_HANDLE),&mode))return 2;
    BOOL ok=OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&t)&&
       GetTokenInformation(t,TokenElevation,&e,sizeof e,&n)&&e.TokenIsElevated;
    if(t)CloseHandle(t);
    int pass=ok?launch():0;
    if(!ok)puts("HOLD: normal local UAC administrator approval required.");
    puts("Press Enter to close.");fflush(stdout);
    wchar_t end[8]; (void)readline(end,8);
    return pass?0:2;
}

