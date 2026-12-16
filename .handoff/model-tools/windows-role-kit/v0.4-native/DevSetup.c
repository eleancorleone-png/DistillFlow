/* Dev-only Windows installer. No shell, services, network, or policy mutation. */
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

static const wchar_t *name=L"DFDevRunner";
static const wchar_t *step=L"START";
static DWORD why;
static BOOL changed, enabled;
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
    return ok?1:hold(L"DEV_TOKEN_NOT_STANDARD",ERROR_ACCESS_DENIED);
}
static HANDLE dir_access(const wchar_t *path,DWORD rights) {
    return CreateFileW(path,rights,FILE_SHARE_READ|FILE_SHARE_WRITE|FILE_SHARE_DELETE,NULL,
                       OPEN_EXISTING,FILE_FLAG_BACKUP_SEMANTICS|FILE_FLAG_OPEN_REPARSE_POINT,NULL);
}
static int real_workspace_check(HANDLE t,const wchar_t *runtime,const wchar_t *marker) {
    if(!ImpersonateLoggedOnUser(t)) return hold(L"VERIFY_AS_DEV_TOKEN",GetLastError());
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
    return ok?1:hold(L"DEV_EFFECTIVE_ACCESS_NOT_VERIFIED",ERROR_ACCESS_DENIED);
}
static int install(void) {
    wchar_t pf[MAX_PATH],root[MAX_PATH],runtime[MAX_PATH],workspace[MAX_PATH],probe[MAX_PATH];
    if(FAILED(SHGetFolderPathW(NULL,CSIDL_PROGRAM_FILES,NULL,SHGFP_TYPE_CURRENT,pf)) || !plain_ancestry(pf))
        return hold(L"VERIFY_PROGRAM_FILES_ANCESTRY",ERROR_ACCESS_DENIED);
    if(swprintf(root,MAX_PATH,L"%ls\\DistillFlow-Dev",pf)<0 ||
       swprintf(runtime,MAX_PATH,L"%ls\\Runtime",root)<0 ||
       swprintf(workspace,MAX_PATH,L"%ls\\Workspace",root)<0 ||
       swprintf(probe,MAX_PATH,L"%ls\\df-native-proof.tmp",workspace)<0) return hold(L"PATH_LIMIT",ERROR_FILENAME_EXCED_RANGE);
    LPBYTE old=NULL; DWORD s=NetUserGetInfo(NULL,name,0,&old);
    if(old) NetApiBufferFree(old);
    if(s!=NERR_UserNotFound || !path_absent(root)) return hold(L"EXISTING_OR_UNVERIFIED_DO_NOT_OVERWRITE",s);
    wprintf(L"Only creates standard local user DFDevRunner and: %ls\n",root);
    wprintf(L"No services, PowerShell scripts, or changes to existing accounts/security policy.\n");
    wprintf(L"Type INSTALL DEV to proceed; anything else cancels: "); fflush(stdout);
    wchar_t consent[32]={0};
    if(!fgetws(consent,32,stdin) ||
        (wcscmp(consent,L"INSTALL DEV\n")&&wcscmp(consent,L"INSTALL DEV\r\n"))) {
        wprintf(L"CANCELLED_NO_CHANGES\n"); return -1;
    }
    wchar_t secret[256]={0}, again[256]={0};
    HANDLE in=GetStdHandle(STD_INPUT_HANDLE), token=NULL;
    LPWSTR sidtext=NULL;
    int result=0;
    wprintf(L"Set a strong new local Dev password (hidden): "); fflush(stdout);
    if(!read_password(in,secret,256)) {hold(L"PASSWORD_NOT_READ",ERROR_INVALID_DATA);goto done;}
    wprintf(L"\nRepeat it (hidden): "); fflush(stdout);
    if(!read_password(in,again,256)||wcscmp(secret,again)!=0) {hold(L"PASSWORDS_DO_NOT_MATCH",ERROR_INVALID_DATA);goto done;}
    SecureZeroMemory(again,sizeof(again)); wprintf(L"\n");
    if(!plain_ancestry(pf)||!path_absent(root)) {hold(L"PATH_CHANGED",ERROR_ACCESS_DENIED);goto done;}
    USER_INFO_1 row={0};
    row.usri1_name=(LPWSTR)name; row.usri1_password=secret; row.usri1_priv=USER_PRIV_USER;
    row.usri1_comment=L"DistillFlow isolated development only";
    row.usri1_flags=UF_SCRIPT|UF_NORMAL_ACCOUNT|UF_ACCOUNTDISABLE;
    DWORD param=0;
    s=NetUserAdd(NULL,1,(LPBYTE)&row,&param);
    if(s) {hold(L"CREATE_STANDARD_ACCOUNT",s);goto done;}
    changed=TRUE;
    BYTE sb[SECURITY_MAX_SID_SIZE];
    if(!local_sid(sb,sizeof(sb))||!only_standard_group(sb)) goto done;
    if(!ConvertSidToStringSidW(sb,&sidtext)) {hold(L"SID_PIN",GetLastError());goto done;}
    wchar_t rx[512], rw[512];
    if(swprintf(rx,512,L"O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;0x1200a9;;;%ls)",sidtext)<0 ||
       swprintf(rw,512,L"O:BAD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;;0x1201bf;;;%ls)(A;OICIIO;0x1301bf;;;%ls)",sidtext,sidtext)<0) {
        hold(L"DESCRIPTOR_LIMIT",ERROR_INVALID_DATA);goto done;
    }
    if(!path_absent(root)||!create_private(root,rx)||!path_plain(root)||
       !create_private(runtime,rx)||!create_private(workspace,rw)) {hold(L"CREATE_PROTECTED_PATHS",GetLastError());goto done;}
    if(!verify_same_sid(sb)) goto done;
    LPUSER_INFO_1 current=NULL;
    s=NetUserGetInfo(NULL,name,1,(LPBYTE*)&current);
    if(s) {hold(L"CHECK_DISABLED_STATE",s);goto done;}
    DWORD oldflags=current->usri1_flags, priv=current->usri1_priv;
    NetApiBufferFree(current);
    if(priv!=USER_PRIV_USER||!(oldflags&UF_ACCOUNTDISABLE)||!(oldflags&UF_NORMAL_ACCOUNT)) {
        hold(L"ACCOUNT_STATE_CHANGED",ERROR_ACCESS_DENIED);goto done;
    }
    USER_INFO_1008 flags={oldflags & ~UF_ACCOUNTDISABLE};
    s=NetUserSetInfo(NULL,name,1008,(LPBYTE)&flags,&param);
    if(s) {hold(L"ENABLE_NEW_STANDARD_ACCOUNT",s);goto done;}
    enabled=TRUE;
    if(!LogonUserW(name,L".",secret,LOGON32_LOGON_INTERACTIVE,LOGON32_PROVIDER_DEFAULT,&token)) {
        hold(L"DEV_LOGON_NOT_VERIFIED",GetLastError());goto done;
    }
    SecureZeroMemory(secret,sizeof(secret));
    if(!verify_token(token,sb)||!real_workspace_check(token,runtime,probe)) goto done;
    result=1;
done:
    SecureZeroMemory(secret,sizeof(secret)); SecureZeroMemory(again,sizeof(again));
    if(token)CloseHandle(token);
    if(sidtext)LocalFree(sidtext);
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
    if(answer>0) wprintf(L"DEV_NATIVE_SETUP_AND_ACCESS_CHECK_PASS\n");
    if(answer==0) wprintf(L"HOLD %ls Win32=%lu account_created=%d account_enabled=%d. Do not retry blindly.\n",
                         step,(unsigned long)why,changed,enabled);
    wprintf(L"Press Enter to close.\n"); fflush(stdout);
    wchar_t end[8]; (void)fgetws(end,8,stdin);
    return answer==0?2:0;
}
