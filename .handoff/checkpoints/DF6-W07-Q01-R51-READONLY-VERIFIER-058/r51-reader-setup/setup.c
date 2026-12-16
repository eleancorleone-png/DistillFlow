/* R51 only. Normal UAC via build manifest; no networking or launch. */
#define PROFILE_R51 1
#define main fixed_verifier_main
#include "verify.c"
#undef main
#include <lm.h>
#include <aclapi.h>

static const wchar_t account[]=L"DFR51Review";
#define DIR_READ (FILE_READ_ATTRIBUTES|SYNCHRONIZE)
#define DIR_DENY (FILE_LIST_DIRECTORY|FILE_ADD_FILE|FILE_ADD_SUBDIRECTORY|FILE_DELETE_CHILD|FILE_WRITE_ATTRIBUTES|FILE_WRITE_EA|DELETE|WRITE_DAC|WRITE_OWNER)
#define FILE_DENY (FILE_WRITE_DATA|FILE_APPEND_DATA|FILE_WRITE_ATTRIBUTES|FILE_WRITE_EA|DELETE|WRITE_DAC|WRITE_OWNER)

typedef struct {
    wchar_t path[MAX_PATH];
    HANDLE h;
    PSECURITY_DESCRIPTOR before;
    PACL orig, next;
    BOOL changed;
    DWORD allow,deny;
} Object;

static BOOL account_flags(DWORD *flags, PSID sid){
    LPUSER_INFO_4 row=NULL;
    if(NetUserGetInfo(NULL,account,4,(LPBYTE*)&row)!=NERR_Success)return FALSE;
    BOOL ok=EqualSid(sid,row->usri4_user_sid)&&row->usri4_priv==USER_PRIV_USER;
    *flags=row->usri4_flags;
    NetApiBufferFree(row);return ok;
}
static BOOL disabled(PSID sid,BOOL disable){
    DWORD old;
    if(!account_flags(&old,sid))return FALSE;
    USER_INFO_1008 row={disable?(old|UF_ACCOUNTDISABLE):(old&~UF_ACCOUNTDISABLE)};
    return NetUserSetInfo(NULL,account,1008,(LPBYTE)&row,NULL)==NERR_Success;
}
static BOOL wpath(wchar_t *out,const wchar_t *root,const wchar_t *leaf){
    return swprintf(out,MAX_PATH,L"%ls\\%ls",root,leaf)>=0 && validpath(out);
}
static BOOL strict_ascii(const wchar_t *w,char *s,size_t cap){
    if(wcslen(w)>=cap)return FALSE;
    for(size_t i=0;i<=wcslen(w);i++){
        if(w[i]>127)return FALSE;
        s[i]=(char)w[i];
    }return TRUE;
}
static HANDLE security_handle(const wchar_t *p,BOOL dir){
    wchar_t lit[MAX_PATH],actual[MAX_PATH];
    if(!validpath(p)||swprintf(lit,MAX_PATH,L"\\\\?\\%ls",p)<0)return INVALID_HANDLE_VALUE;
    /* Ancestors are never opened with WRITE_DAC. */
    DWORD access=dir?(READ_CONTROL|FILE_READ_ATTRIBUTES):(GENERIC_READ|READ_CONTROL|WRITE_DAC);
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
static BOOL apply(Object *o, PSID sid){
    EXPLICIT_ACCESS_W x;
    ZeroMemory(&x,sizeof(x));
    x.grfAccessPermissions=o->allow;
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
           c->Mask!=o->allow||!EqualSid((PSID)&c->SidStart,sid))return FALSE;
        added=TRUE;
    }
    if(!added||j!=o->orig->AceCount)return FALSE;
    DWORD xrc=SetSecurityInfo(o->h,SE_FILE_OBJECT,DACL_SECURITY_INFORMATION,NULL,NULL,o->next,NULL);
    if(xrc!=ERROR_SUCCESS)return FALSE;
    o->changed=TRUE;
    return actual_acl(o->h,o->next);
}
static BOOL check_access(Object *o,HANDLE imp,DWORD desired,BOOL want){
    PSECURITY_DESCRIPTOR sd=NULL; DWORD grant=0;
    GENERIC_MAPPING map={FILE_GENERIC_READ,FILE_GENERIC_WRITE,FILE_GENERIC_EXECUTE,FILE_ALL_ACCESS};
    union {PRIVILEGE_SET ps; BYTE raw[1024];} ps; DWORD bytes=sizeof(ps);
    BOOL ok=FALSE,allowed=FALSE;
    if(GetSecurityInfo(o->h,SE_FILE_OBJECT,OWNER_SECURITY_INFORMATION|GROUP_SECURITY_INFORMATION|DACL_SECURITY_INFORMATION,
       NULL,NULL,NULL,NULL,&sd)==ERROR_SUCCESS)
        ok=AccessCheck(sd,imp,desired,&map,&ps.ps,&bytes,&grant,&allowed)&&!!allowed==!!want;
    if(sd)LocalFree(sd);
    return ok;
}
static BOOL verify_deny(Object *o,HANDLE imp){
    for(DWORD bit=1;bit;bit<<=1)if((o->deny&bit)&&!check_access(o,imp,bit,FALSE))return FALSE;
    return TRUE;
}
static BOOL token_nonadmin(HANDLE t,PSID sid){
    union { TOKEN_USER user; BYTE bytes[512]; } u;
    union {TOKEN_GROUPS groups;BYTE bytes[8192]; } g;
    TOKEN_ELEVATION e;DWORD n;
    if(!GetTokenInformation(t,TokenElevation,&e,sizeof e,&n)||e.TokenIsElevated||
       !GetTokenInformation(t,TokenUser,&u,sizeof u,&n)||!EqualSid(u.user.User.Sid,sid)||
       !GetTokenInformation(t,TokenGroups,&g,sizeof g,&n))return FALSE;
    for(DWORD i=0;i<g.groups.GroupCount;i++)
        if(IsWellKnownSid(g.groups.Groups[i].Sid,WinBuiltinAdministratorsSid))return FALSE;
    return TRUE;
}
static BOOL pw(wchar_t *s,DWORD cap){
    DWORD mode;HANDLE h=GetStdHandle(STD_INPUT_HANDLE);
    if(!GetConsoleMode(h,&mode)||!SetConsoleMode(h,mode&~ENABLE_ECHO_INPUT))return FALSE;
    BOOL ok=readline(s,cap);
    if(!SetConsoleMode(h,mode))ok=FALSE;
    puts("");
    return ok&&wcslen(s)>=14;
}

typedef struct {
    HANDLE token;
    const wchar_t *first, *second;
} ReaderJob;

static DWORD WINAPI read_as_reviewer(LPVOID arg){
    const ReaderJob *j=arg;
    DWORD n=0;
    char digest[65];
    unsigned char *b=malloc(CAP);
    if(!b)return 3;
    BOOL ok=FALSE;
    if(ImpersonateLoggedOnUser(j->token)){
        ok=read_exact(j->first,b,CAP,&n)&&sha(b,n,digest)&&!strcmp(digest,offpin)&&
           read_exact(j->second,b,CAP,&n)&&sha(b,n,digest)&&!strcmp(digest,listenpin);
        if(!RevertToSelf())ok=FALSE; /* Worker thread exits; caller stays elevated for disable-on-failure. */
    }
    SecureZeroMemory(b,CAP);free(b);
    return ok?0:3;
}

static int launch(void){
    static const char *label[]={"R51 root","R51 Custody","offline receipt","listener receipt"};
    Object o[4];ZeroMemory(o,sizeof o);
    for(int i=0;i<4;i++){o[i].h=INVALID_HANDLE_VALUE;o[i].allow=i<2?DIR_READ:FILE_GENERIC_READ;o[i].deny=i<2?DIR_DENY:FILE_DENY;}
    wchar_t pf[MAX_PATH],leaf[100],confirmation[16],password[131]={0},again[131]={0};
    char asciileaf[100];DWORD err;
    unsigned char *b=NULL;HANDLE anchors[MAX_PATH];size_t count=0;
    HANDLE login=NULL,imp=NULL;
    BYTE sid[SECURITY_MAX_SID_SIZE];BOOL sidvalid=FALSE,created=FALSE,file_stage_entered=FALSE;
    LPBYTE row=NULL;LPWSTR sidtext=NULL;
    const char *reason="ACCOUNT_LOOKUP";
    int ok=0;
    err=NetUserGetInfo(NULL,account,0,&row);if(row)NetApiBufferFree(row);
    if(err!=NERR_UserNotFound)goto end;
    reason="FILENAME";
    puts("Enter the exact custodian-supplied listener-<32 lowercase hex>.json basename (no path):");fflush(stdout);
    if(!readline(leaf,100)||!strict_ascii(leaf,asciileaf,100)||!listener(asciileaf))goto end;
    reason="PATH";
    if(FAILED(SHGetFolderPathW(NULL,CSIDL_PROGRAM_FILES,NULL,SHGFP_TYPE_CURRENT,pf))||!validpath(pf)||
       !wpath(o[0].path,pf,L"DistillFlow-R51")||!wpath(o[1].path,o[0].path,L"Custody")||
       !wpath(o[2].path,o[1].path,L"R51-observer-offline-proof.json")||
       !wpath(o[3].path,o[1].path,leaf))goto end;
    for(size_t i=3;pf[i];++i)if(pf[i]=='\\'){
        pf[i]=0;HANDLE h=hold(pf,1);pf[i]='\\';
        if(h==INVALID_HANDLE_VALUE)goto end;
        anchors[count++]=h;
    }
    HANDLE proj=hold(pf,1);
    if(proj==INVALID_HANDLE_VALUE)goto end;
    anchors[count++]=proj;
    reason="PROTECTED_OBJECT";
    for(int i=0;i<4;i++){
        o[i].h=security_handle(o[i].path,i<2);
        if(o[i].h==INVALID_HANDLE_VALUE||
           GetSecurityInfo(o[i].h,SE_FILE_OBJECT,DACL_SECURITY_INFORMATION,NULL,NULL,
                           &o[i].orig,NULL,&o[i].before)!=ERROR_SUCCESS||!o[i].orig||!IsValidAcl(o[i].orig))goto end;
    }
    reason="ARCHIVED_HASH";
    b=malloc(CAP);
    if(!b||!held_hash(o[2].h,b,offpin)||!held_hash(o[3].h,b,listenpin))goto end;
    puts("Only create DFR51Review and grant non-inheriting read access to these pinned receipts.");
    puts("No directory ACL is changed; missing ancestor metadata access will stop.");
    puts("Type YES to approve exactly this, or anything else to decline:");fflush(stdout);
    reason="CONSENT";
    if(!readline(confirmation,16)||wcscmp(confirmation,L"YES"))goto end;
    reason="PASSWORD";
    puts("Set a new local password of at least 14 characters (not echoed):");fflush(stdout);
    if(!pw(password,131))goto end;
    puts("Repeat that password:");fflush(stdout);
    if(!pw(again,131)||wcscmp(password,again))goto end;
    SecureZeroMemory(again,sizeof again);
    USER_INFO_1 u={0};
    u.usri1_name=(LPWSTR)account;u.usri1_password=password;u.usri1_priv=USER_PRIV_USER;
    u.usri1_flags=UF_SCRIPT|UF_NORMAL_ACCOUNT|UF_ACCOUNTDISABLE;
    reason="CREATE";
    if(NetUserAdd(NULL,1,(LPBYTE)&u,NULL)!=NERR_Success)goto end;
    created=TRUE;
    LPUSER_INFO_4 fresh=NULL;
    if(NetUserGetInfo(NULL,account,4,(LPBYTE*)&fresh)!=NERR_Success)goto end;
    sidvalid=CopySid(sizeof sid,sid,fresh->usri4_user_sid);
    NetApiBufferFree(fresh);
    if(!sidvalid)goto end;
    reason="STANDARD_GROUP";
    BYTE users[SECURITY_MAX_SID_SIZE];DWORD z=sizeof users,nn=256,dd=256;SID_NAME_USE use;
    wchar_t usergroup[256],dom[256];
    if(!CreateWellKnownSid(WinBuiltinUsersSid,NULL,users,&z)||
       !LookupAccountSidW(NULL,users,usergroup,&nn,dom,&dd,&use))goto end;
    LOCALGROUP_MEMBERS_INFO_0 m={sid};
    err=NetLocalGroupAddMembers(NULL,usergroup,0,(LPBYTE)&m,1);
    if(err!=NERR_Success&&err!=ERROR_MEMBER_IN_ALIAS)goto end;
    reason="FRESH_TOKEN";
    if(!disabled(sid,FALSE))goto end;
    if(!LogonUserW(account,L".",password,LOGON32_LOGON_INTERACTIVE,LOGON32_PROVIDER_DEFAULT,&login)||
       !token_nonadmin(login,sid)||!DuplicateToken(login,SecurityImpersonation,&imp))goto end;
    SecureZeroMemory(password,sizeof password);
    reason="ANCESTOR_METADATA_OR_EXISTING_EXCESS_ACCESS";
    for(int i=0;i<2;i++)
        if(!verify_deny(o+i,imp)||!check_access(o+i,imp,o[i].allow,TRUE))goto end;
    reason="EXACT_FILE_DENY_OR_ACCESS";
    file_stage_entered=TRUE;
    for(int i=2;i<4;i++){
        if(!verify_deny(o+i,imp))goto end;
        if(!check_access(o+i,imp,o[i].allow,TRUE)&&!apply(o+i,sid))goto end;
        if(!verify_deny(o+i,imp)||!check_access(o+i,imp,o[i].allow,TRUE))goto end;
    }
    reason="ACTUAL_READ";
    ReaderJob job={imp,o[2].path,o[3].path};
    HANDLE reader=CreateThread(NULL,0,read_as_reviewer,&job,0,NULL);
    if(!reader)goto end;
    DWORD worker_status=3;
    DWORD waited=WaitForSingleObject(reader,INFINITE);
    BOOL verified=waited==WAIT_OBJECT_0&&GetExitCodeThread(reader,&worker_status)&&worker_status==0;
    CloseHandle(reader);
    if(!verified||!ConvertSidToStringSidW(sid,&sidtext))goto end;
    printf("R51_REVIEW_ACCOUNT_STAGED_NO_DISPATCH\n");
    char sidout[128];
    if(strict_ascii(sidtext,sidout,sizeof sidout))printf("Reviewer SID (give privately to authorized verifier): %s\n",sidout);
    ok=1;
end:
    if(login)CloseHandle(login);
    if(imp)CloseHandle(imp);
    if(sidtext)LocalFree(sidtext);
    SecureZeroMemory(password,sizeof password);
    SecureZeroMemory(again,sizeof again);
    if(!ok){
        if(sidvalid){
            if(disabled(sid,TRUE))puts("Fresh exact SID disabled.");
            else puts("HOLD: could not confirm disabling fresh SID; stop and review locally.");
        }
        if(created&&!sidvalid)puts("Fresh account state needs local review; do not rerun.");
        printf("HOLD %s; no trial. No automatic ACL rollback.\n",reason);
        if(file_stage_entered)puts("Before retry, audit BOTH pinned file ACLs for the new SID.");
        for(int i=0;i<4;i++)if(o[i].changed)printf("Review explicit fresh-SID ACL on: %s\n",label[i]);
    }
    if(b){SecureZeroMemory(b,CAP);free(b);}
    for(int i=3;i>=0;i--){if(o[i].next)LocalFree(o[i].next);if(o[i].before)LocalFree(o[i].before);if(o[i].h!=INVALID_HANDLE_VALUE)CloseHandle(o[i].h);}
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
