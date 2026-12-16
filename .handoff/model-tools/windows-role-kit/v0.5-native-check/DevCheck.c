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
#include <string.h>
#include <wchar.h>
#include <io.h>
#include <fcntl.h>

static const wchar_t *name=L"DFDevRunner";
static const wchar_t *step=L"START";
static DWORD why;
#include <aclapi.h>
#include <shellapi.h>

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
/* The only process payload is this fixed protected executable's private smoke mode. */
#define CHECK_OK 0x44465331u
#define STAGE_OK 0x44465332u
typedef struct {
    wchar_t pf[MAX_PATH], root[MAX_PATH], runtime[MAX_PATH], workspace[MAX_PATH];
    wchar_t worker[MAX_PATH], self[MAX_PATH];
    BYTE sid[SECURITY_MAX_SID_SIZE];
} paths_t;

static int join(wchar_t out[MAX_PATH],const wchar_t *base,const wchar_t *tail) {
    int n=swprintf(out,MAX_PATH,L"%ls\\%ls",base,tail);
    return n>0 && n<MAX_PATH;
}
static int path_file(const wchar_t *path) {
    DWORD a=GetFileAttributesW(path);
    return a!=INVALID_FILE_ATTRIBUTES && !(a&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT));
}
static int get_paths(paths_t *p) {
    ZeroMemory(p,sizeof(*p));
    DWORD n=GetModuleFileNameW(NULL,p->self,MAX_PATH);
    if(!n||n>=MAX_PATH||wcschr(p->self,L'"')||
       FAILED(SHGetFolderPathW(NULL,CSIDL_PROGRAM_FILES,NULL,SHGFP_TYPE_CURRENT,p->pf))||
       !plain_ancestry(p->pf)||!join(p->root,p->pf,L"DistillFlow-Dev")||
       !join(p->runtime,p->root,L"Runtime")||!join(p->workspace,p->root,L"Workspace")||
       !join(p->worker,p->runtime,L"DistillFlow-Dev-Check-v0.5.exe")||
       !path_plain(p->root)||!path_plain(p->runtime)||!path_plain(p->workspace)||
       !path_file(p->self)) return hold(L"VERIFY_FIXED_PATHS",ERROR_ACCESS_DENIED);
    return local_sid(p->sid,sizeof(p->sid));
}
static int protected_acl(const wchar_t *path,PSID dev,int directory) {
    PACL dacl=NULL; PSID owner=NULL; PSECURITY_DESCRIPTOR sd=NULL;
    DWORD s=GetNamedSecurityInfoW((LPWSTR)path,SE_FILE_OBJECT,
        OWNER_SECURITY_INFORMATION|DACL_SECURITY_INFORMATION,&owner,NULL,&dacl,NULL,&sd);
    if(s) return hold(L"READ_PROTECTED_ACL",s);
    SECURITY_DESCRIPTOR_CONTROL ctl=0; DWORD rev=0;
    unsigned admins=0, system=0, standard=0;
    int ok=owner && IsWellKnownSid(owner,WinBuiltinAdministratorsSid)
      &&dacl&&GetSecurityDescriptorControl(sd,&ctl,&rev)
      &&(!directory||(ctl&SE_DACL_PROTECTED))&&dacl->AceCount==3;
    for(DWORD j=0;ok&&j<dacl->AceCount;j++){
        void *v=NULL;
        if(!GetAce(dacl,j,&v)) {ok=0;break;}
        ACE_HEADER *h=v;
        if(h->AceType!=ACCESS_ALLOWED_ACE_TYPE ||
           (directory ? (h->AceFlags!=(OBJECT_INHERIT_ACE|CONTAINER_INHERIT_ACE))
                      : (h->AceFlags!=INHERITED_ACE))) {ok=0;break;}
        ACCESS_ALLOWED_ACE *a=v; PSID id=&a->SidStart;
        if(!IsValidSid(id)){ok=0;break;}
        if(IsWellKnownSid(id,WinBuiltinAdministratorsSid)&&a->Mask==FILE_ALL_ACCESS) admins++;
        else if(IsWellKnownSid(id,WinLocalSystemSid)&&a->Mask==FILE_ALL_ACCESS) system++;
        else if(EqualSid(id,dev)&&a->Mask==(FILE_GENERIC_READ|FILE_GENERIC_EXECUTE)) standard++;
        else ok=0;
    }
    LocalFree(sd);
    return ok&&admins==1&&system==1&&standard==1 ? 1:hold(L"RUNTIME_ACL_MISMATCH",ERROR_ACCESS_DENIED);
}
static int matching_files(const wchar_t *a,const wchar_t *b) {
    if(!path_file(a)||!path_file(b)) return 0;
    HANDLE x=CreateFileW(a,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,NULL);
    HANDLE y=CreateFileW(b,GENERIC_READ,FILE_SHARE_READ,NULL,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,NULL);
    int ok=0;
    if(x!=INVALID_HANDLE_VALUE&&y!=INVALID_HANDLE_VALUE){
        LARGE_INTEGER xx,yy;
        if(GetFileSizeEx(x,&xx)&&GetFileSizeEx(y,&yy)&&xx.QuadPart==yy.QuadPart&&xx.QuadPart>0&&xx.QuadPart<=2*1024*1024){
            BYTE p[8192],q[8192]; DWORD pn,qn;
            ok=1;
            do {
                if(!ReadFile(x,p,sizeof(p),&pn,NULL)||!ReadFile(y,q,sizeof(q),&qn,NULL)||pn!=qn||memcmp(p,q,pn)){ok=0;break;}
            }while(pn);
        }
    }
    if(x!=INVALID_HANDLE_VALUE)CloseHandle(x);
    if(y!=INVALID_HANDLE_VALUE)CloseHandle(y);
    return ok;
}
static int elevated(void){
    HANDLE t=NULL; TOKEN_ELEVATION e; DWORD n;
    if(!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&t))return 0;
    int ok=GetTokenInformation(t,TokenElevation,&e,sizeof(e),&n)&&n==sizeof(e)&&e.TokenIsElevated;
    CloseHandle(t);
    return ok;
}
static int verified_worker(paths_t *p){
    return protected_acl(p->root,p->sid,1)&&protected_acl(p->runtime,p->sid,1)&&
        protected_acl(p->worker,p->sid,0)&&
        (matching_files(p->self,p->worker)||hold(L"WORKER_BYTES_CHANGED",ERROR_INVALID_DATA));
}
static DWORD stage(paths_t *p){
    if(!elevated()||!path_absent(p->worker)||!protected_acl(p->root,p->sid,1)||
       !protected_acl(p->runtime,p->sid,1)) return ERROR_ACCESS_DENIED;
    if(MessageBoxW(NULL,L"Stage this fixed, non-elevated Dev test in the existing protected Runtime? No accounts or ACLs change.",
                   L"DistillFlow Dev Check",MB_YESNO|MB_DEFBUTTON2|MB_ICONQUESTION)!=IDYES) return ERROR_CANCELLED;
    if(!plain_ancestry(p->runtime)||!path_absent(p->worker)||
       !protected_acl(p->runtime,p->sid,1)||!CopyFileW(p->self,p->worker,TRUE)) return ERROR_ACCESS_DENIED;
    // Only the fresh fixed worker, never the runtime directory or an existing file.
    // CopyFileW preserves normal attachment metadata; do not unblock it.
    BYTE a[SECURITY_MAX_SID_SIZE]; DWORD n=sizeof(a);
    if(!path_file(p->worker)||!CreateWellKnownSid(WinBuiltinAdministratorsSid,NULL,a,&n))
        return ERROR_ACCESS_DENIED;
    HANDLE h=CreateFileW(p->worker,WRITE_OWNER,FILE_SHARE_READ,NULL,OPEN_EXISTING,
                         FILE_FLAG_OPEN_REPARSE_POINT,NULL);
    if(h==INVALID_HANDLE_VALUE)return ERROR_ACCESS_DENIED;
    DWORD s=SetSecurityInfo(h,SE_FILE_OBJECT,OWNER_SECURITY_INFORMATION,a,NULL,NULL,NULL);
    CloseHandle(h);
    if(s)return s;
    return verified_worker(p)?STAGE_OK:ERROR_ACCESS_DENIED;
}
static int wait_for(HANDLE h,DWORD ms,DWORD expected,const wchar_t *label){
    DWORD result=WaitForSingleObject(h,ms),code=0;
    if(result!=WAIT_OBJECT_0)
        return hold(result==WAIT_TIMEOUT?L"HOLD_CHILD_MAY_BE_ACTIVE_DO_NOT_RETRY":label,
                    result==WAIT_TIMEOUT?ERROR_TIMEOUT:GetLastError());
    if(!GetExitCodeProcess(h,&code)||code==STILL_ACTIVE||code!=expected)
        return hold(label,code?code:ERROR_INVALID_DATA);
    return 1;
}
static int stage_via_owner(paths_t *p){
    if(elevated()){
        DWORD s=stage(p); return s==STAGE_OK?1:hold(L"OWNER_STAGE_NOT_COMPLETED",s);
    }
    SHELLEXECUTEINFOW q={0};q.cbSize=sizeof(q);q.fMask=SEE_MASK_NOCLOSEPROCESS;
    q.lpVerb=L"runas";q.lpFile=p->self;q.lpParameters=L"--stage-dev-check";
    q.lpDirectory=p->runtime;q.nShow=SW_SHOWNORMAL;
    if(!ShellExecuteExW(&q)||!q.hProcess) return hold(L"OWNER_STAGE_NOT_STARTED",GetLastError());
    int ok=wait_for(q.hProcess,180000,STAGE_OK,L"OWNER_STAGE_NOT_COMPLETED");
    CloseHandle(q.hProcess); return ok;
}
static int child_check(paths_t *p) {
    // This mode has no installation, elevation, shell, or arbitrary payload.
    if(_wcsicmp(p->self,p->worker)!=0||!verified_worker(p))return 0;
    HANDLE t=NULL,thread=NULL;
    if(OpenThreadToken(GetCurrentThread(),TOKEN_QUERY,TRUE,&thread)){ CloseHandle(thread);return 0; }
    if(GetLastError()!=ERROR_NO_TOKEN||!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&t))return 0;
    int ok=verify_token(t,p->sid);
    CloseHandle(t);
    if(!ok)return 0;
    HANDLE d=dir_access(p->runtime,FILE_LIST_DIRECTORY);
    if(d==INVALID_HANDLE_VALUE)return 0;
    CloseHandle(d);
    const DWORD disallowed[]={FILE_ADD_FILE,FILE_ADD_SUBDIRECTORY,FILE_DELETE_CHILD,DELETE,WRITE_DAC,WRITE_OWNER};
    for(size_t j=0;j<sizeof(disallowed)/sizeof(disallowed[0]);j++){
        d=dir_access(p->runtime,disallowed[j]);
        if(d!=INVALID_HANDLE_VALUE){CloseHandle(d);return 0;}
        if(GetLastError()!=ERROR_ACCESS_DENIED)return 0;
    }
    wchar_t marker[MAX_PATH],tag[70];
    if(swprintf(tag,70,L"df-check-%lu-%llu.tmp",(unsigned long)GetCurrentProcessId(),
            (unsigned long long)GetTickCount64())<=0||!join(marker,p->workspace,tag))return 0;
    HANDLE f=CreateFileW(marker,GENERIC_READ|GENERIC_WRITE|DELETE,0,NULL,CREATE_NEW,FILE_FLAG_DELETE_ON_CLOSE,NULL);
    if(f==INVALID_HANDLE_VALUE)return 0;
    DWORD n=0; char b=0;
    ok=WriteFile(f,"D",1,&n,NULL)&&n==1&&FlushFileBuffers(f)&&SetFilePointer(f,0,NULL,FILE_BEGIN)==0
       &&ReadFile(f,&b,1,&n,NULL)&&n==1&&b=='D';
    if(!CloseHandle(f))ok=0;
    return ok;
}
static int launch(paths_t *p,HANDLE input){
    if(path_absent(p->worker)&&!stage_via_owner(p))return 0;
    if(!verified_worker(p))return 0;
    wchar_t pass[256]={0},cmd[MAX_PATH+40];
    if(swprintf(cmd,MAX_PATH+40,L"\"%ls\" --dev-workspace-check",p->worker)<=0)
        return hold(L"FIXED_CHILD_PARAMETERS",ERROR_INVALID_PARAMETER);
    wprintf(L"Enter the local DFDevRunner password (hidden). Leave empty to cancel: ");fflush(stdout);
    if(!read_password(input,pass,256)){
        SecureZeroMemory(pass,sizeof(pass));return hold(L"CANCELLED_OR_INVALID_INPUT",ERROR_CANCELLED);
    }
    STARTUPINFOW si={0};si.cb=sizeof(si);
    PROCESS_INFORMATION pi={0};
    // 0 logon flags: real local credentials, no network-only credentials or profile requirement.
    BOOL started=CreateProcessWithLogonW(name,L".",pass,0,p->worker,cmd,CREATE_SUSPENDED|CREATE_NO_WINDOW,
            NULL,p->runtime,&si,&pi);
    DWORD error=GetLastError(); SecureZeroMemory(pass,sizeof(pass));
    if(!started)return hold(L"DEV_LOGON_REFUSED_NO_RETRY",error);
    HANDLE t=NULL;
    int ok=OpenProcessToken(pi.hProcess,TOKEN_QUERY,&t)&&verify_token(t,p->sid);
    if(t)CloseHandle(t);
    if(!ok||ResumeThread(pi.hThread)!=1){
        // Exact newly created process is still suspended; never terminate an arbitrary PID.
        TerminateProcess(pi.hProcess,ERROR_ACCESS_DENIED);
        CloseHandle(pi.hThread);CloseHandle(pi.hProcess);
        return hold(L"CHILD_TOKEN_OR_START_UNVERIFIED",ERROR_ACCESS_DENIED);
    }
    CloseHandle(pi.hThread);
    ok=wait_for(pi.hProcess,30000,CHECK_OK,L"DEV_WORKSPACE_CHECK_NOT_CONFIRMED");
    CloseHandle(pi.hProcess);return ok;
}
int wmain(int argc,wchar_t **argv){
    if(!SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_SYSTEM32|LOAD_LIBRARY_SEARCH_APPLICATION_DIR))return ERROR_ACCESS_DENIED;
    paths_t p;
    if(argc==2&&!wcscmp(argv[1],L"--dev-workspace-check"))
        return get_paths(&p)&&child_check(&p)?CHECK_OK:ERROR_ACCESS_DENIED;
    if(argc==2&&!wcscmp(argv[1],L"--stage-dev-check"))
        return get_paths(&p)?stage(&p):ERROR_ACCESS_DENIED;
    if(argc!=1)return ERROR_INVALID_PARAMETER;
    DWORD mode=0;HANDLE input=GetStdHandle(STD_INPUT_HANDLE);
    if(!GetConsoleMode(input,&mode)||!GetConsoleMode(GetStdHandle(STD_OUTPUT_HANDLE),&mode))return ERROR_ACCESS_DENIED;
    _setmode(_fileno(stdout),_O_U16TEXT);
    wprintf(L"DistillFlow local Dev check. No account creation, model calls, or other lanes.\n");
    int ok=get_paths(&p)&&launch(&p,input);
    if(ok)wprintf(L"DEV_NATIVE_CROSS_ACCOUNT_CHECK_PASS\n");
    else wprintf(L"HOLD %ls Win32=%lu. No automatic retry.\n",step,(unsigned long)why);
    wprintf(L"Press Enter to close.\n");fflush(stdout);
    wchar_t end[8];(void)fgetws(end,8,stdin);
    return ok?0:2;
}
