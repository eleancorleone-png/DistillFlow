/* Q01/Q04 local bootstrap only. No worker dispatch, shell, service, network or policy mutation. */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#ifndef _WIN32_WINNT
#define _WIN32_WINNT 0x0A00
#endif
#include <windows.h>
#include <lm.h>
#include <sddl.h>
#include <shlobj.h>
#include <stdio.h>
#include <wchar.h>
#include <io.h>
#include <fcntl.h>

static const wchar_t *name;
static unsigned created_count, verified_count;
static const wchar_t *step=L"START";
static DWORD why;
static BOOL enabled;
static int hold(const wchar_t *label, DWORD code) {
    step=label; why=code; return 0;
}
static int path_plain(const wchar_t *path) {
    DWORD a=GetFileAttributesW(path);
    return a!=INVALID_FILE_ATTRIBUTES && (a&FILE_ATTRIBUTE_DIRECTORY) &&
           !(a&FILE_ATTRIBUTE_REPARSE_POINT);
}
static int plain_ancestry(const wchar_t *path) {
    wchar_t text[MAX_PATH]; size_t n=wcslen(path);
    if(n<4 || n>=MAX_PATH || path[1]!=L':' || path[2]!=L'\\') return 0;
    wcscpy(text,path);
    wchar_t c=text[3]; text[3]=0;
    if(GetDriveTypeW(text)!=DRIVE_FIXED || !path_plain(text)) return 0;
    DWORD flags=0;
    if(!GetVolumeInformationW(text,NULL,0,NULL,NULL,&flags,NULL,0) || !(flags&FILE_PERSISTENT_ACLS)) return 0;
    text[3]=c;
    for(size_t i=3;i<n;i++) if(text[i]==L'\\') {
        text[i]=0; int ok=path_plain(text); text[i]=L'\\'; if(!ok) return 0;
    }
    return path_plain(text);
}
static int path_absent(const wchar_t *path) {
    return GetFileAttributesW(path)==INVALID_FILE_ATTRIBUTES && GetLastError()==ERROR_FILE_NOT_FOUND;
}
static int create_private(const wchar_t *path,const wchar_t *sddl) {
    PSECURITY_DESCRIPTOR d=NULL;
    if(!ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl,SDDL_REVISION_1,&d,NULL)) return 0;
    SECURITY_ATTRIBUTES sa={sizeof(sa),d,FALSE};
    BOOL ok=CreateDirectoryW(path,&sa);
    DWORD e=GetLastError(); LocalFree(d); SetLastError(e);
    return ok!=0;
}
static int read_password(HANDLE input,wchar_t *out,DWORD cap) {
    DWORD n=0, mode=0;
    if(!GetConsoleMode(input,&mode)||!SetConsoleMode(input,(mode|ENABLE_LINE_INPUT)&~ENABLE_ECHO_INPUT)) return 0;
    BOOL ok=ReadConsoleW(input,out,cap-1,&n,NULL);
    BOOL restored=SetConsoleMode(input,mode);
    if(!ok||!restored||n<2||n>=cap||out[n-1]!=L'\n') return 0;
    while(n&& (out[n-1]==L'\n'||out[n-1]==L'\r')) out[--n]=0;
    return n>0 && wcslen(out)==n;
}
static int local_sid(PSID sid,DWORD cap) {
    LPUSER_INFO_4 row=NULL;
    DWORD s=NetUserGetInfo(NULL,name,4,(LPBYTE*)&row);
    if(s) return hold(L"READ_LOCAL_IDENTITY",s);
    BOOL ok=CopySid(cap,sid,row->usri4_user_sid);
    DWORD e=GetLastError(); NetApiBufferFree(row);
    return ok?1:hold(L"PIN_EXACT_SID",e);
}
static int verify_same_sid(PSID expect) {
    BYTE sb[SECURITY_MAX_SID_SIZE];
    if(!local_sid(sb,sizeof(sb))) return 0;
    return EqualSid(expect,sb)?1:hold(L"ACCOUNT_CHANGED",ERROR_INVALID_OWNER);
}
static int only_standard_group(PSID sid) {
    BYTE b[SECURITY_MAX_SID_SIZE]; DWORD dn=sizeof(b), nn=256, kn=256;
    wchar_t users[256],domain[256]; SID_NAME_USE typ;
    if(!CreateWellKnownSid(WinBuiltinUsersSid,NULL,b,&dn) ||
       !LookupAccountSidW(NULL,b,users,&nn,domain,&kn,&typ)) return hold(L"RESOLVE_BUILTIN_USERS",GetLastError());
    LOCALGROUP_MEMBERS_INFO_0 m={sid};
    DWORD s=NetLocalGroupAddMembers(NULL,users,0,(LPBYTE)&m,1);
    if(s && s!=ERROR_MEMBER_IN_ALIAS) return hold(L"ADD_ONLY_BUILTIN_USERS",s);
    LPLOCALGROUP_USERS_INFO_0 rows=NULL; DWORD got=0,total=0;
    s=NetUserGetLocalGroups(NULL,name,0,LG_INCLUDE_INDIRECT,(LPBYTE*)&rows,MAX_PREFERRED_LENGTH,&got,&total);
    int ok=!s&&got==1&&total==1&&_wcsicmp(rows[0].lgrui0_name,users)==0;
    if(rows) NetApiBufferFree(rows);
    return ok?1:hold(L"STANDARD_GROUP_CHECK",s?s:ERROR_ACCESS_DENIED);
}
static void *tokinfo(HANDLE t,TOKEN_INFORMATION_CLASS cls) {
    DWORD n=0;
    if(GetTokenInformation(t,cls,NULL,0,&n) || GetLastError()!=ERROR_INSUFFICIENT_BUFFER || n==0 || n>131072) return NULL;
    void *p=LocalAlloc(LPTR,n);
    if(p&&!GetTokenInformation(t,cls,p,n,&n)) {LocalFree(p);p=NULL;}
    return p;
}
static int verify_token(HANDLE token,PSID sid) {
    TOKEN_USER *u=tokinfo(token,TokenUser); TOKEN_GROUPS *g=tokinfo(token,TokenGroups);
    TOKEN_MANDATORY_LABEL *i=tokinfo(token,TokenIntegrityLevel);
    TOKEN_PRIVILEGES *p=tokinfo(token,TokenPrivileges);
    TOKEN_TYPE kind; TOKEN_ELEVATION e; DWORD n=0;
    int ok=u&&g&&i&&p&&EqualSid(u->User.Sid,sid)&&IsValidSid(i->Label.Sid)
       &&GetTokenInformation(token,TokenType,&kind,sizeof(kind),&n)&&n==sizeof(kind)&&kind==TokenPrimary
       &&GetTokenInformation(token,TokenElevation,&e,sizeof(e),&n)&&n==sizeof(e)&&!e.TokenIsElevated;
    if(ok) {
        PUCHAR count=GetSidSubAuthorityCount(i->Label.Sid);
        ok=count&&*count&&*GetSidSubAuthority(i->Label.Sid,*count-1)==SECURITY_MANDATORY_MEDIUM_RID;
    }
    if(ok) for(DWORD j=0;j<g->GroupCount;j++) if(IsWellKnownSid(g->Groups[j].Sid,WinBuiltinAdministratorsSid)) ok=0;
    const wchar_t *privs[]={L"SeTcbPrivilege",L"SeDebugPrivilege",L"SeAssignPrimaryTokenPrivilege",
        L"SeImpersonatePrivilege",L"SeBackupPrivilege",L"SeRestorePrivilege",
        L"SeTakeOwnershipPrivilege",L"SeLoadDriverPrivilege",L"SeSecurityPrivilege"};
    if(ok) for(size_t j=0;j<sizeof(privs)/sizeof(privs[0]);j++) {
        LUID l;
        if(!LookupPrivilegeValueW(NULL,privs[j],&l)) {ok=0;break;}
        for(DWORD k=0;k<p->PrivilegeCount;k++)
            if(l.HighPart==p->Privileges[k].Luid.HighPart&&l.LowPart==p->Privileges[k].Luid.LowPart) ok=0;
    }
    if(u)LocalFree(u); if(g)LocalFree(g); if(i)LocalFree(i); if(p)LocalFree(p);
    return ok?1:hold(L"ROLE_TOKEN_NOT_STANDARD",ERROR_ACCESS_DENIED);
}
static HANDLE dir_access(const wchar_t *path,DWORD rights) {
    return CreateFileW(path,rights,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,
                       OPEN_EXISTING,FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT,NULL);
}
static int real_workspace_check(HANDLE t,const wchar_t *runtime,const wchar_t *marker) {
    if(!ImpersonateLoggedOnUser(t)) return hold(L"VERIFY_AS_STANDARD_ROLE",GetLastError());
    int ok=1;
    HANDLE dir=dir_access(runtime,FILE_LIST_DIRECTORY);
    if(dir==INVALID_HANDLE_VALUE) ok=0; else CloseHandle(dir);
    const DWORD disallowed[]={FILE_ADD_FILE,FILE_ADD_SUBDIRECTORY,FILE_DELETE_CHILD,DELETE,WRITE_DAC,WRITE_OWNER};
    for(size_t j=0;ok&&j<sizeof(disallowed)/sizeof(disallowed[0]);j++) {
        dir=dir_access(runtime,disallowed[j]);
        if(dir!=INVALID_HANDLE_VALUE) {CloseHandle(dir);ok=0;}
        else if(GetLastError()!=ERROR_ACCESS_DENIED) ok=0;
    }
    if(ok) {
        HANDLE f=CreateFileW(marker,GENERIC_READ|GENERIC_WRITE|DELETE,0,NULL,CREATE_NEW,FILE_FLAG_DELETE_ON_CLOSE,NULL);
        if(f==INVALID_HANDLE_VALUE) ok=0;
        else {
            DWORD n=0; char v=0;
            ok=WriteFile(f,"D",1,&n,NULL)&&n==1&&FlushFileBuffers(f)
               &&SetFilePointer(f,0,NULL,FILE_BEGIN)==0&&ReadFile(f,&v,1,&n,NULL)&&n==1&&v=='D';
            if(!CloseHandle(f)) ok=0;
        }
    }
    if(!RevertToSelf()) ExitProcess(90);
    return ok?1:hold(L"ROLE_EFFECTIVE_ACCESS_NOT_VERIFIED",ERROR_ACCESS_DENIED);
}

typedef struct {
    const wchar_t *account; const wchar_t *domain; const wchar_t *private_path;
    wchar_t pass[256]; BYTE sid[SECURITY_MAX_SID_SIZE]; HANDLE token; BOOL active;
    wchar_t root[MAX_PATH], runtime[MAX_PATH], state[MAX_PATH], marker[MAX_PATH];
} Role;
static Role roles[]={
    {.account=L"DFQ01Authority",.domain=L"DistillFlow-Q01",.private_path=L"Authority"},
    {.account=L"DFQ01Observer",.domain=L"DistillFlow-Q01",.private_path=L"Custody"},
    {.account=L"DFR55Observer",.domain=L"DistillFlow-R55",.private_path=L"Custody"}
};
static const wchar_t *root_acl=L"O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)";
static int missing(const wchar_t *p) {
    DWORD a=GetFileAttributesW(p);
    DWORD e=GetLastError();
    return a==INVALID_FILE_ATTRIBUTES&&(e==ERROR_FILE_NOT_FOUND||e==ERROR_PATH_NOT_FOUND);
}
static int provision_account(Role *r) {
    name=r->account;
    DWORD arg=0;
    USER_INFO_1 row={0};
    row.usri1_name=(LPWSTR)r->account; row.usri1_password=r->pass; row.usri1_priv=USER_PRIV_USER;
    row.usri1_comment=L"DistillFlow dedicated standard evidence role";
    row.usri1_flags=UF_SCRIPT|UF_NORMAL_ACCOUNT|UF_ACCOUNTDISABLE;
    DWORD s=NetUserAdd(NULL,1,(LPBYTE)&row,&arg);
    if(s)return hold(L"CREATE_STANDARD_ACCOUNT",s);
    ++created_count;
    return local_sid(r->sid,sizeof(r->sid))&&only_standard_group(r->sid);
}
static int enable_and_test(Role *r) {
    name=r->account;
    if(!verify_same_sid(r->sid))return 0;
    LPUSER_INFO_1 current=NULL; DWORD param=0;
    DWORD s=NetUserGetInfo(NULL,r->account,1,(LPBYTE*)&current);
    if(s)return hold(L"CHECK_DISABLED_STATE",s);
    DWORD oldflags=current->usri1_flags, priv=current->usri1_priv;
    NetApiBufferFree(current);
    if(priv!=USER_PRIV_USER||!(oldflags&UF_ACCOUNTDISABLE)||!(oldflags&UF_NORMAL_ACCOUNT))
        return hold(L"ACCOUNT_STATE_CHANGED",ERROR_ACCESS_DENIED);
    USER_INFO_1008 flags={oldflags & ~UF_ACCOUNTDISABLE};
    s=NetUserSetInfo(NULL,r->account,1008,(LPBYTE)&flags,&param);
    if(s)return hold(L"ENABLE_NEW_STANDARD_ACCOUNT",s);
    enabled=TRUE; r->active=TRUE;
    BOOL logged=LogonUserW(r->account,L".",r->pass,LOGON32_LOGON_INTERACTIVE,LOGON32_PROVIDER_DEFAULT,&r->token);
    DWORD error=GetLastError();
    SecureZeroMemory(r->pass,sizeof(r->pass));
    if(!logged)return hold(L"ROLE_LOGON_NOT_VERIFIED",error);
    if(!verify_token(r->token,r->sid)||!real_workspace_check(r->token,r->runtime,r->marker))return 0;
    return 1;
}
static int deny_as(HANDLE t,const wchar_t *p,const DWORD rights[],size_t count) {
    if(!ImpersonateLoggedOnUser(t))return 0;
    int ok=1;
    for(size_t i=0;ok&&i<count;i++) {
        HANDLE h=dir_access(p,rights[i]);
        if(h!=INVALID_HANDLE_VALUE){CloseHandle(h);ok=0;}
        else if(GetLastError()!=ERROR_ACCESS_DENIED)ok=0;
    }
    if(!RevertToSelf())ExitProcess(90);
    return ok;
}
static int paths(const wchar_t *pf) {
    for(size_t i=0;i<3;i++) {
        Role *r=&roles[i];
        if(swprintf(r->root,MAX_PATH,L"%ls\\%ls",pf,r->domain)<0 ||
           swprintf(r->runtime,MAX_PATH,L"%ls\\Runtime",r->root)<0 ||
           swprintf(r->state,MAX_PATH,L"%ls\\%ls",r->root,r->private_path)<0 ||
           swprintf(r->marker,MAX_PATH,L"%ls\\df-role-setup-probe.tmp",r->state)<0)
            return hold(L"PATH_LIMIT",ERROR_FILENAME_EXCED_RANGE);
        LPBYTE old=NULL; DWORD status=NetUserGetInfo(NULL,r->account,0,&old);
        if(old)NetApiBufferFree(old);
        if(status!=NERR_UserNotFound||!path_absent(r->root))return hold(L"EXISTING_OR_UNVERIFIED_DO_NOT_OVERWRITE",status);
    }
    return 1;
}
static DWORD disable_fresh(Role *r) {
    if(!r->active)return ERROR_SUCCESS;
    name=r->account;
    if(!verify_same_sid(r->sid))return ERROR_INVALID_OWNER;
    LPUSER_INFO_1 row=NULL;DWORD param=0;
    DWORD status=NetUserGetInfo(NULL,r->account,1,(LPBYTE*)&row);
    if(status)return status;
    USER_INFO_1008 disabled={row->usri1_flags|UF_ACCOUNTDISABLE};
    NetApiBufferFree(row);
    status=NetUserSetInfo(NULL,r->account,1008,(LPBYTE)&disabled,&param);
    if(!status)r->active=FALSE;
    return status;
}
static int install(void) {
    wchar_t pf[MAX_PATH], consent[32]={0}, again[256]={0};
    LPWSTR sidtext[3]={0};
    wchar_t q01_runtime[800], q04_runtime[600], rw[600], q04_authority[MAX_PATH];
    HANDLE in=GetStdHandle(STD_INPUT_HANDLE);
    int result=0;
    if(FAILED(SHGetFolderPathW(NULL,CSIDL_PROGRAM_FILES,NULL,SHGFP_TYPE_CURRENT,pf))||!plain_ancestry(pf))
        return hold(L"VERIFY_PROGRAM_FILES_ANCESTRY",ERROR_ACCESS_DENIED);
    if(!paths(pf))return 0;
    wprintf(L"This creates three dedicated STANDARD local users and two fresh protected folders:\n");
    for(size_t i=0;i<3;i++)wprintf(L"  %ls -> %ls\n",roles[i].account,roles[i].state);
    wprintf(L"No test dispatch, no services, no existing-account or security-policy changes.\n");
    wprintf(L"Type YES and press Enter to prepare these exact roles, or press Enter to cancel: ");fflush(stdout);
    if(!fgetws(consent,32,stdin)||(wcscmp(consent,L"YES\n")&&wcscmp(consent,L"YES\r\n")))return -1;
    for(size_t i=0;i<3;i++) {
        name=roles[i].account;
        wprintf(L"Set a distinct strong NEW local password for %ls (hidden): ",name);fflush(stdout);
        if(!read_password(in,roles[i].pass,256)||wcslen(roles[i].pass)<12){hold(L"PASSWORD_NOT_READ_OR_UNDER_12_CHARACTERS",ERROR_INVALID_DATA);goto done;}
        wprintf(L"\nRepeat the password (hidden): ");fflush(stdout);
        if(!read_password(in,again,256)||wcscmp(roles[i].pass,again)!=0){hold(L"PASSWORDS_DO_NOT_MATCH",ERROR_INVALID_DATA);goto done;}
        SecureZeroMemory(again,sizeof(again));wprintf(L"\n");
        for(size_t j=0;j<i;j++)if(!wcscmp(roles[i].pass,roles[j].pass)){hold(L"PASSWORDS_MUST_BE_DISTINCT",ERROR_INVALID_DATA);goto done;}
    }
    if(!plain_ancestry(pf)){hold(L"PROGRAM_FILES_CHANGED",ERROR_ACCESS_DENIED);goto done;}
    if(!paths(pf))goto done;
    for(size_t i=0;i<3;i++) {
        Role *r=&roles[i];
        if(!provision_account(r))goto done;
        if(!ConvertSidToStringSidW(r->sid,&sidtext[i])){hold(L"SID_PIN",GetLastError());goto done;}
    }
    const wchar_t *rx_prefix=L"O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)";
    if(swprintf(q01_runtime,800,L"%ls(A;OICI;0x1200a9;;;%ls)(A;OICI;0x1200a9;;;%ls)",rx_prefix,sidtext[0],sidtext[1])<0 ||
       swprintf(q04_runtime,600,L"%ls(A;OICI;0x1200a9;;;%ls)",rx_prefix,sidtext[2])<0) {
        hold(L"DESCRIPTOR_LIMIT",ERROR_INVALID_DATA);goto done;
    }
    if(!plain_ancestry(pf)||!path_absent(roles[0].root)||!path_absent(roles[2].root)||
       !create_private(roles[0].root,root_acl)||!create_private(roles[2].root,root_acl)||
       !plain_ancestry(roles[0].root)||!plain_ancestry(roles[2].root)||
       !create_private(roles[0].runtime,q01_runtime)||!create_private(roles[2].runtime,q04_runtime)) {
        hold(L"CREATE_PROTECTED_ROOTS_AND_RUNTIME",GetLastError());goto done;
    }
    for(size_t i=0;i<3;i++) {
        Role *r=&roles[i]; name=r->account;
        if(swprintf(rw,600,L"%ls(A;;0x1201bf;;;%ls)(A;OICIIO;0x1301bf;;;%ls)",rx_prefix,sidtext[i],sidtext[i])<0 ||
           !plain_ancestry(r->root)||!missing(r->state)||!create_private(r->state,rw)||!plain_ancestry(r->state)||
           !plain_ancestry(r->runtime)) {hold(L"CREATE_PRIVATE_ROLE_DIRECTORY",GetLastError());goto done;}
    }
    if(swprintf(q04_authority,MAX_PATH,L"%ls\\Authority",roles[2].root)<0||
       !missing(q04_authority)||!create_private(q04_authority,root_acl)||!plain_ancestry(q04_authority)) {
        hold(L"CREATE_Q04_AUTHORITY_DIRECTORY",GetLastError());goto done;
    }
    for(size_t i=0;i<3;i++)if(!enable_and_test(&roles[i]))goto done;
    const DWORD private_rights[]={FILE_LIST_DIRECTORY,FILE_ADD_FILE,FILE_ADD_SUBDIRECTORY,FILE_DELETE_CHILD,DELETE,WRITE_DAC,WRITE_OWNER};
    const DWORD root_rights[]={FILE_ADD_FILE,FILE_ADD_SUBDIRECTORY,FILE_DELETE_CHILD,DELETE,WRITE_DAC,WRITE_OWNER};
    for(size_t i=0;i<3;i++) {
        Role *r=&roles[i];name=r->account;
        if(!deny_as(r->token,pf,root_rights,sizeof(root_rights)/sizeof(*root_rights))||
           !deny_as(r->token,roles[0].root,root_rights,sizeof(root_rights)/sizeof(*root_rights))||
           !deny_as(r->token,roles[2].root,root_rights,sizeof(root_rights)/sizeof(*root_rights))) {
            hold(L"ANCESTOR_WRITE_OR_UNVERIFIED",ERROR_ACCESS_DENIED);goto done;
        }
        for(size_t j=0;j<3;j++)if(i!=j&&!deny_as(r->token,roles[j].state,private_rights,sizeof(private_rights)/sizeof(*private_rights))){
            hold(L"CROSS_ROLE_ACCESS_OR_UNVERIFIED",ERROR_ACCESS_DENIED);goto done;
        }
        if(!deny_as(r->token,q04_authority,private_rights,sizeof(private_rights)/sizeof(*private_rights))){
            hold(L"Q04_AUTHORITY_CROSS_ROLE_ACCESS",ERROR_ACCESS_DENIED);goto done;
        }
        ++verified_count;
        wprintf(L"STANDARD_ROLE_ACCESS_CHECK_PASS %ls\n",name);
    }
    result=1;
done:
    if(!result) {
        const wchar_t *oldstep=step,*oldname=name; DWORD oldwhy=why;
        for(size_t i=0;i<3;i++) {
            if(roles[i].token){CloseHandle(roles[i].token);roles[i].token=NULL;}
            DWORD status=disable_fresh(&roles[i]);
            if(status)wprintf(L"HOLD COULD_NOT_DISABLE_FRESH_ROLE %ls Win32=%lu\n",roles[i].account,(unsigned long)status);
        }
        enabled=FALSE;
        for(size_t i=0;i<3;i++)if(roles[i].active)enabled=TRUE;
        step=oldstep; name=oldname; why=oldwhy;
    }
    for(size_t i=0;i<3;i++){
        SecureZeroMemory(roles[i].pass,sizeof(roles[i].pass));
        if(roles[i].token)CloseHandle(roles[i].token);
        if(sidtext[i])LocalFree(sidtext[i]);
    }
    SecureZeroMemory(again,sizeof(again));
    return result;
}
int wmain(int argc,wchar_t **argv) {
    (void)argv;
    _setmode(_fileno(stdout),_O_U16TEXT);
    if(argc!=1) {wprintf(L"HOLD: this installer accepts no arguments.\n");return 2;}
    DWORD consoleMode=0;
    if(!GetConsoleMode(GetStdHandle(STD_INPUT_HANDLE),&consoleMode) ||
       !GetConsoleMode(GetStdHandle(STD_OUTPUT_HANDLE),&consoleMode)) return 2;
    TOKEN_ELEVATION own; DWORD n=0; HANDLE token=NULL;
    if(!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&token)) return 2;
    BOOL elevated=GetTokenInformation(token,TokenElevation,&own,sizeof(own),&n)&&n==sizeof(own)&&own.TokenIsElevated;
    CloseHandle(token);
    if(!elevated) {wprintf(L"HOLD: administrator approval required.\n");return 2;}
    int answer=install();
    if(answer>0) wprintf(L"W07_ROLE_BOOTSTRAP_PASS_NO_DISPATCH\n");
    if(answer<0) wprintf(L"CANCELLED_NO_CHANGES\n");
    if(answer==0) wprintf(L"HOLD %ls role=%ls Win32=%lu created=%u verified=%u enabled_any=%d. Do not retry blindly.\n",
                         step,name?name:L"-",(unsigned long)why,created_count,verified_count,enabled);
    wprintf(L"Press Enter to close.\n"); fflush(stdout);
    wchar_t end[8]; (void)fgetws(end,8,stdin);
    return answer==0?2:0;
}

