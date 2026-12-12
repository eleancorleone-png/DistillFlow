/* Q04 C1a: isolated SCM identity observation ONLY; C1 remains blocked.
   Based on 343634795f6350291fb8e01a43cc6968ea9b06a9. No evidence I/O,
   installer, network functionality, policy changes, keys, grant or retry.
   Dedicated virtual account; SID is an offline pin candidate. Before launch,
   independently verify the fixed SID against the local SCM service name.
   External observer must bind actual process handle + creation time + token
   before requesting stop; external bounded reap and deletion proof required.
   No qualification via exit or service state. */
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <winsvc.h>
#include <sddl.h>
#include <wchar.h>

#define NAME_W L"DFW07WitnessC1a"
#define SID_W L"S-1-5-80-3258346878-484105850-1210565807-3595492559-4255740827"
static WCHAR name[] = NAME_W;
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
static BOOL permission(HANDLE tok, PSID sid) {
    /* Fixed bounded buffers. The token is supplied by the operating system.
       Unknown or oversized token output is a refusal, not a reason to retry. */
    union { TOKEN_USER u; TOKEN_GROUPS g; TOKEN_PRIVILEGES p; BYTE raw[16384]; } b;
    DWORD n = 0, k, i;
    TOKEN_ELEVATION e;
    LUID traverse;
    BOOL found = FALSE;
    if (!GetTokenInformation(tok, TokenElevation, &e, sizeof e, &n) ||
        n != sizeof e || e.TokenIsElevated) return FALSE;
    if (!GetTokenInformation(tok, TokenUser, &b, sizeof b, &n) ||
        n < sizeof(TOKEN_USER) || !EqualSid(b.u.User.Sid, sid)) return FALSE;
    if (!LookupPrivilegeValueW(NULL, L"SeChangeNotifyPrivilege", &traverse) ||
        !GetTokenInformation(tok, TokenPrivileges, &b, sizeof b, &n) ||
        n < (DWORD)FIELD_OFFSET(TOKEN_PRIVILEGES, Privileges) ||
        b.p.PrivilegeCount > (n - (DWORD)FIELD_OFFSET(TOKEN_PRIVILEGES, Privileges)) /
                             sizeof(LUID_AND_ATTRIBUTES)) return FALSE;
    for (k = 0; k < b.p.PrivilegeCount; ++k) {
        if (b.p.Privileges[k].Luid.LowPart != traverse.LowPart ||
            b.p.Privileges[k].Luid.HighPart != traverse.HighPart) return FALSE;
    }
    if (!GetTokenInformation(tok, TokenGroups, &b, sizeof b, &n) ||
        n < (DWORD)FIELD_OFFSET(TOKEN_GROUPS, Groups) ||
        b.g.GroupCount > (n - (DWORD)FIELD_OFFSET(TOKEN_GROUPS, Groups)) /
                          sizeof(SID_AND_ATTRIBUTES)) return FALSE;
    for (i = 0; i < b.g.GroupCount; ++i)
        if (IsWellKnownSid(b.g.Groups[i].Sid, WinBuiltinAdministratorsSid)) return FALSE;
    if (!GetTokenInformation(tok, TokenRestrictedSids, &b, sizeof b, &n) ||
        n < (DWORD)FIELD_OFFSET(TOKEN_GROUPS, Groups) ||
        b.g.GroupCount > (n - (DWORD)FIELD_OFFSET(TOKEN_GROUPS, Groups)) /
                          sizeof(SID_AND_ATTRIBUTES)) return FALSE;
    for (i = 0; i < b.g.GroupCount; ++i)
        if (EqualSid(b.g.Groups[i].Sid, sid)) found = TRUE;
    return found;
}
static BOOL identity(void) {
    HANDLE tok = NULL;
    PSID expected = NULL;
    BOOL ok;
    if (OpenThreadToken(GetCurrentThread(), TOKEN_QUERY, TRUE, &tok)) {
        CloseHandle(tok);
        return FALSE;
    }
    if (GetLastError() != ERROR_NO_TOKEN) return FALSE;
    if (!ConvertStringSidToSidW(SID_W, &expected)) return FALSE;
    ok = FALSE;
    if (OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &tok)) {
        ok = permission(tok, expected);
        if (!CloseHandle(tok)) ok = FALSE;
    }
    if (LocalFree(expected)) ok = FALSE;
    return ok;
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
