/* Q04 A1-O1d: fixed service read-only diagnostic. Source only.
 * No starts, installs, stops, control calls, storage actions, or network.
 * 79 is always HOLD. Image path is not file hash/custody proof. Caller
 * must independently pin the published file and identify the observer.
 * QueryServiceStatusEx is only a current report; keep the actual process
 * handle open across the second SCM sample and exit readback. No PID
 * handles are exported. Do not archive raw PID/birth outside the test host.
 */
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <winsvc.h>
#include <sddl.h>
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <wchar.h>

#include "a1_token.h"
#define EXPECTED_IMAGE L"C:\\ProgramData\\DistillFlow-W07-Q04-Lab-R1\\Publish-Witness-A1-01\\witness_a1.exe"

static BOOL status_sample(SC_HANDLE service, SERVICE_STATUS_PROCESS *out) {
    DWORD needed=0;
    return QueryServiceStatusEx(service,SC_STATUS_PROCESS_INFO,(BYTE*)out,
        (DWORD)sizeof(*out),&needed) &&
        out->dwServiceType==SERVICE_WIN32_OWN_PROCESS;
}
static BOOL live(SC_HANDLE service, SERVICE_STATUS_PROCESS *out) {
    return status_sample(service,out) &&
        out->dwCurrentState==SERVICE_RUNNING && out->dwProcessId!=0;
}

int wmain(int argc, wchar_t **argv) {
    SC_HANDLE scm=NULL, service=NULL;
    HANDLE process=NULL;
    SERVICE_STATUS_PROCESS before={0}, after={0};
    FILETIME birth={0}, birth2={0}, death, kernel, user;
    SERVICE_STATUS_PROCESS terminal={0};
    wchar_t image[MAX_PATH];
    DWORD chars=ARRAYSIZE(image), exit_code=0, observed_pid=0;
    pin_facts facts={0};
    BOOL observed=FALSE;
    BOOL artifacts=FALSE, terminal_seen=FALSE, clean=TRUE;
    const char *reason="args";
    (void)argv;
    if (argc!=1) goto end;
    reason="scm";
    if (!(scm=OpenSCManagerW(NULL,NULL,SC_MANAGER_CONNECT))) goto end;
    if (!(service=OpenServiceW(scm,SERVICE_NAME,SERVICE_QUERY_STATUS))) goto end;
    reason="status";
    if (!live(service,&before)) goto end;
    reason="process";
    process=OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE,FALSE,before.dwProcessId);
    if (!process || GetProcessId(process)!=before.dwProcessId ||
        WaitForSingleObject(process,0)!=WAIT_TIMEOUT ||
        !GetProcessTimes(process,&birth,&death,&kernel,&user) ||
        (birth.dwLowDateTime==0 && birth.dwHighDateTime==0) ||
        !QueryFullProcessImageNameW(process,0,image,&chars) ||
        _wcsicmp(image,EXPECTED_IMAGE)) goto end;
    reason="token";
    if (!a1_readback(process,&facts)) goto end;
    reason="status_changed";
    if (!live(service,&after) || after.dwProcessId!=before.dwProcessId ||
        !GetProcessTimes(process,&birth2,&death,&kernel,&user) ||
        CompareFileTime(&birth,&birth2)!=0 ||
        WaitForSingleObject(process,0)!=WAIT_TIMEOUT) goto end;
    artifacts=TRUE;
    observed_pid=before.dwProcessId;
    /* This is a diagnostic readiness marker, not authorization.  Keep the
       validated handle open.  A caller can request normal service stop only
       within its separately granted test scope and deadline. */
    reason="readiness_io";
    if (printf("{\"event\":\"a1_observed_ready\",\"local_pid\":%lu,"
               "\"local_birth\":\"%08lX%08lX\",\"gate\":79}\n",
               observed_pid,birth.dwHighDateTime,birth.dwLowDateTime)<0 ||
        fflush(stdout)!=0) goto end;
    reason="terminal_unknown";
    if (WaitForSingleObject(process,12000)!=WAIT_OBJECT_0 ||
        !GetExitCodeProcess(process,&exit_code) || exit_code!=79 ||
        !status_sample(service,&terminal) || terminal.dwCurrentState!=SERVICE_STOPPED ||
        terminal.dwProcessId!=0 || terminal.dwWin32ExitCode!=NO_ERROR ||
        terminal.dwServiceSpecificExitCode!=0) goto end;
    terminal_seen=TRUE;
    reason="a1_bounded_readback_only";
end:
    if (process && !CloseHandle(process)) clean=FALSE;
    if (service && !CloseServiceHandle(service)) clean=FALSE;
    if (scm && !CloseServiceHandle(scm)) clean=FALSE;
    observed=artifacts&&clean&&terminal_seen;
    /* If unknown, all four numeric diagnostics are placeholders, never
       evidence of absence. Masks count only for a single target match. */
    printf("{\"gate\":79,\"reason\":\"%s\",\"bounded_readback\":%s,"
           "\"service_sid_in_enabled_groups\":%s,\"held_exit_stop_pair\":%s,"
           "\"local_pid\":%lu,\"local_birth\":\"%08lX%08lX\","
           "\"pin_diagnostic\":\"A1-O1d\",\"ordinary_reason\":\"%s\","
           "\"ordinary_matches\":%lu,\"ordinary_mask_if_unique\":%lu,"
           "\"restricted_matches\":%lu,\"restricted_mask_if_unique\":%lu,"
           "\"cleanup_proven\":false,\"formal_acceptance\":false}\n",
           clean?reason:"cleanup",observed?"true":"false",
           observed?"true":"false",
           terminal_seen&&clean?"true":"false",
           artifacts&&clean?observed_pid:0ul,
           artifacts&&clean?birth.dwHighDateTime:0ul,
           artifacts&&clean?birth.dwLowDateTime:0ul,
           observed?"enabled_non_deny":"unknown",
           observed?facts.ordinary_matches:0ul,
           observed&&facts.ordinary_matches==1?facts.ordinary_mask:0ul,
           observed?facts.restricted_matches:0ul,
           observed&&facts.restricted_matches==1?facts.restricted_mask:0ul);
    return 79;
}
