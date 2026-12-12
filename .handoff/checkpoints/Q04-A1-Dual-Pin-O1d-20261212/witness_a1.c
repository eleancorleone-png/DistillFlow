/* W07 Q04 A1: ordinary dedicated SAM login, same fixed service SID.
   Source only; no evidence or custody I/O. No installation, account creation,
   rights changes, egress or retries. The controller must separately bind
   account, SID type, image, observation, lifetime and cleanup. */
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <winsvc.h>
#include <sddl.h>
#include <wchar.h>

#include "a1_token.h"
static WCHAR name[] = SERVICE_NAME;
static volatile LONG stopping;
static SERVICE_STATUS_HANDLE statusHandle;

static BOOL status(DWORD state, DWORD code) {
    SERVICE_STATUS s = {0};
    s.dwServiceType = SERVICE_WIN32_OWN_PROCESS;
    s.dwCurrentState = state;
    s.dwControlsAccepted = state == SERVICE_RUNNING ? SERVICE_ACCEPT_STOP : 0;
    if (state == SERVICE_START_PENDING || state == SERVICE_STOP_PENDING) {
        s.dwCheckPoint = 1;
        s.dwWaitHint = 5000;
    }
    if (code) {
        s.dwWin32ExitCode = ERROR_SERVICE_SPECIFIC_ERROR;
        s.dwServiceSpecificExitCode = code;
    }
    return SetServiceStatus(statusHandle, &s);
}
static DWORD WINAPI control(DWORD op, DWORD kind, LPVOID data, LPVOID context) {
    (void)kind; (void)data; (void)context;
    if (op == SERVICE_CONTROL_STOP) {
        InterlockedExchange(&stopping, 1);
        return NO_ERROR;
    }
    return op == SERVICE_CONTROL_INTERROGATE ? NO_ERROR : ERROR_CALL_NOT_IMPLEMENTED;
}
static BOOL identity(void) {
    WCHAR user[257]={0};
    DWORD n=ARRAYSIZE(user);
    pin_facts facts={0};
    return no_thread_token() && GetUserNameW(user,&n) &&
        n==ARRAYSIZE(A1_LOCAL_NAME) && !_wcsicmp(user,A1_LOCAL_NAME) &&
        a1_readback(GetCurrentProcess(),&facts);
}
static VOID WINAPI service(DWORD argc, LPWSTR *args) {
    DWORD rc = 0, i;
    statusHandle = RegisterServiceCtrlHandlerExW(name, control, NULL);
    if (!statusHandle) return;
    if (!status(SERVICE_START_PENDING, 0)) rc = 10;
    else if (argc != 1 || !args || !args[0] || wcscmp(args[0], name)) rc = 11;
    else if (!identity()) rc = 12;
    else if (!status(SERVICE_RUNNING, 0)) rc = 13;
    else {
        for (i = 0; i < 200 && !InterlockedCompareExchange(&stopping, 0, 0); ++i)
            Sleep(50);
        if (!InterlockedCompareExchange(&stopping, 0, 0)) rc = 26;
        if (!status(SERVICE_STOP_PENDING, 0) && !rc) rc = 27;
    }
    /* SCM outcome must also be read independently; never infer success from exit. */
    if (!status(SERVICE_STOPPED, rc)) return;
}
int wmain(int argc, wchar_t **argv) {
    SERVICE_TABLE_ENTRYW table[] = { { name, service }, { NULL, NULL } };
    (void)argv;
    if (argc != 1 || !StartServiceCtrlDispatcherW(table)) return 79;
    return 79; /* Never dispatch or qualify via process exit. */
}
