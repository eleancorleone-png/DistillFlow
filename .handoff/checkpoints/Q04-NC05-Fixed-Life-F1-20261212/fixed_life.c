/* W07 Q04 F1 / SOURCE ONLY. Not a launcher for other programs.
 * Fixed 3 sibling diagnostic, inspired by 9da32c589de8aa1fb75ab6d1d924f2bc5e173b69.
 * Externally require pinned image + protected non-reparse publish ancestors,
 * isolated synthetic account with independently pinned SID, no privilege,
 * explicit trusted environment, 15s external wall deadline and observer.
 * No action is authorized by this file. No keys, policy changes, filesystem
 * writes, arbitrary paths, inherited handles, breakaway, IPC or service use.
 * 79 = bounded lifecycle sample complete, still HOLD. Never promotes NC05.
 * 10 bad invocation, 11 identity, 12 leaf outside Job, 13 image, 20 setup,
 * 21 spawn, 22 live sample, 23 wait/exit, 24 closing accounting, 25 cleanup.
 * 41 internal child success only. MSVC x64 Windows 10+; Advapi32, Kernel32.
 * Microsoft: /windows/win32/procthread/job-objects
 * /windows/win32/api/processthreadsapi/nf-processthreadsapi-updateprocthreadattribute
 * /windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information
 */
#define _WIN32_WINNT 0x0A00
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wchar.h>
#include <stdio.h>
#if !defined(_M_X64) || !defined(PROC_THREAD_ATTRIBUTE_JOB_LIST)
#error x64 Microsoft toolchain and Windows 10 Job list support required
#endif

#define DIR L"C:\\ProgramData\\DistillFlow-W07-Q04-Lab-R1\\Publish-Life-F1-01"
#define EXE DIR L"\\fixed_life.exe"
#define FLAGS (JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE | JOB_OBJECT_LIMIT_ACTIVE_PROCESS)
#define N 3u

static BOOL role(void) {
    HANDLE h = NULL;
    DWORD n, got, sidlen = SECURITY_MAX_SID_SIZE;
    DWORD domainlen = 256;
    WCHAR account[128], domain[256], host[MAX_COMPUTERNAME_LENGTH+1];
    union { DWORD a; BYTE bytes[SECURITY_MAX_SID_SIZE]; } expected, admin;
    union { TOKEN_USER user; BYTE bytes[sizeof(TOKEN_USER)+SECURITY_MAX_SID_SIZE]; } info;
    SID_NAME_USE kind;
    TOKEN_ELEVATION_TYPE type;
    TOKEN_ELEVATION elevation;
    BOOL isAdmin=TRUE, ok=FALSE;
    if (OpenThreadToken(GetCurrentThread(), TOKEN_QUERY, TRUE, &h)) {
        CloseHandle(h); return FALSE;
    }
    if (GetLastError()!=ERROR_NO_TOKEN) return FALSE;
    n=ARRAYSIZE(host);
    if (!GetComputerNameW(host,&n) ||
        swprintf_s(account,ARRAYSIZE(account),L"%ls\\DFW07Exec01",host)<0 ||
        !LookupAccountNameW(NULL,account,expected.bytes,&sidlen,domain,&domainlen,&kind) ||
        kind!=SidTypeUser || _wcsicmp(domain,host)!=0) return FALSE;
    n=sizeof(admin.bytes);
    if (!CreateWellKnownSid(WinBuiltinAdministratorsSid,NULL,admin.bytes,&n) ||
        !CheckTokenMembership(NULL,admin.bytes,&isAdmin) || isAdmin) return FALSE;
    if (!OpenProcessToken(GetCurrentProcess(),TOKEN_QUERY,&h)) return FALSE;
    ok=GetTokenInformation(h,TokenElevation,&elevation,sizeof(elevation),&got) &&
       got==sizeof(elevation) && !elevation.TokenIsElevated &&
       GetTokenInformation(h,TokenElevationType,&type,sizeof(type),&got) &&
       got==sizeof(type) && type==TokenElevationTypeDefault &&
       GetTokenInformation(h,TokenUser,&info,sizeof(info),&got) &&
       got>=sizeof(TOKEN_USER) && got<=sizeof(info) &&
       IsValidSid(info.user.User.Sid) && EqualSid(info.user.User.Sid,expected.bytes);
    return CloseHandle(h) && ok;
}

static BOOL sample(HANDLE job,DWORD total,DWORD active) {
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION e={0};
    JOBOBJECT_BASIC_ACCOUNTING_INFORMATION a={0};
    DWORD n=0;
    return QueryInformationJobObject(job,JobObjectExtendedLimitInformation,&e,sizeof(e),&n) &&
           n==sizeof(e) && e.BasicLimitInformation.LimitFlags==FLAGS &&
           e.BasicLimitInformation.ActiveProcessLimit==N &&
           QueryInformationJobObject(job,JobObjectBasicAccountingInformation,&a,sizeof(a),&n) &&
           n==sizeof(a) && a.TotalProcesses==total && a.ActiveProcesses==active &&
           a.TotalTerminatedProcesses==0;
}

int wmain(int argc,wchar_t **argv) {
    DWORD n,i,j,code,count=0;
    WCHAR image[MAX_PATH];
    SIZE_T bytes=0;
    BOOL inside=FALSE,ready=FALSE,clean=TRUE;
    HANDLE job=NULL,procs[N]={0};
    STARTUPINFOEXW si={0};
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION limits={0};
    int rc=20;
    if (argc!=1 && !(argc==2 && !wcscmp(argv[1],L"--fixed-leaf"))) return 10;
    n=GetModuleFileNameW(NULL,image,ARRAYSIZE(image));
    if (!n || n>=ARRAYSIZE(image) || _wcsicmp(image,EXE)) return 13;
    if (!role()) return 11;
    if (argc==2) {
        if (!IsProcessInJob(GetCurrentProcess(),NULL,&inside) || !inside) return 12;
        Sleep(3000);
        return 41;
    }
    job=CreateJobObjectW(NULL,NULL);
    if (!job) return 20;
    limits.BasicLimitInformation.LimitFlags=FLAGS;
    limits.BasicLimitInformation.ActiveProcessLimit=N;
    if (!SetInformationJobObject(job,JobObjectExtendedLimitInformation,&limits,sizeof(limits)) ||
        !sample(job,0,0)) goto done;
    if (InitializeProcThreadAttributeList(NULL,1,0,&bytes) ||
        GetLastError()!=ERROR_INSUFFICIENT_BUFFER || !bytes || bytes>65536) goto done;
    si.StartupInfo.cb=sizeof(si);
    si.lpAttributeList=HeapAlloc(GetProcessHeap(),0,bytes);
    if (!si.lpAttributeList ||
        !InitializeProcThreadAttributeList(si.lpAttributeList,1,0,&bytes)) goto done;
    ready=TRUE;
    if (!UpdateProcThreadAttribute(si.lpAttributeList,0,PROC_THREAD_ATTRIBUTE_JOB_LIST,
                                   &job,sizeof(job),NULL,NULL)) goto done;
    for (i=0;i<N;i++) {
        WCHAR cmd[]=L"\"" EXE L"\" --fixed-leaf";
        PROCESS_INFORMATION pi={0};
        rc=21;
        if (!CreateProcessW(EXE,cmd,NULL,NULL,FALSE,EXTENDED_STARTUPINFO_PRESENT|CREATE_NO_WINDOW,
                            NULL,DIR,&si.StartupInfo,&pi)) goto done;
        procs[count++]=pi.hProcess;
        rc=22;
        if (!CloseHandle(pi.hThread) || !sample(job,count,count)) goto done;
        for (j=0;j<count;j++) {
            inside=FALSE;
            if (!IsProcessInJob(procs[j],job,&inside) || !inside ||
                WaitForSingleObject(procs[j],0)!=WAIT_TIMEOUT) goto done;
        }
        if (!sample(job,count,count)) goto done;
    }
    rc=23;
    if (WaitForMultipleObjects(count,procs,TRUE,7000)!=WAIT_OBJECT_0) goto done;
    for (i=0;i<count;i++) {
        if (!GetExitCodeProcess(procs[i],&code) || code!=41) goto done;
    }
    rc=24;
done:
    if (rc!=24 && count) {
        if (!TerminateJobObject(job,70)) clean=FALSE;
        if (WaitForMultipleObjects(count,procs,TRUE,4000)!=WAIT_OBJECT_0) clean=FALSE;
    }
    for (i=0;i<count;i++) if (!CloseHandle(procs[i])) clean=FALSE;
    if (ready) DeleteProcThreadAttributeList(si.lpAttributeList);
    if (si.lpAttributeList && !HeapFree(GetProcessHeap(),0,si.lpAttributeList)) clean=FALSE;
    if (rc==24 && clean && sample(job,N,0)) rc=79;
    if (!CloseHandle(job)) clean=FALSE;
    return clean ? rc : 25;
}
