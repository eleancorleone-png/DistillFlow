/* Q04 C1 -- synthetic SCM fixture only. C0 contract e25ba27370b34ea062ef2d42ff12a4437573015c.
   No installer, network client, keys, account/ACL modifications, retry or cleanup.
   Compile-only until a separate operator/observer gate has been approved.
   Preconditions external to this binary: pinned image and held validated NTFS
   ancestry, fresh empty protected root outside candidate restore, fixed virtual
   account, OWN_PROCESS / DEMAND_START / restricted service SID, no recovery,
   authenticated observer and bounded stop/reap/SCM deletion readback.
   C0 is a synthetic comparator, not an authority or a source of live receipts. */
#define WIN32_LEAN_AND_MEAN
#define _WIN32_WINNT 0x0A00
#include <windows.h>
#include <winsvc.h>
#include <wchar.h>

#define NAME_W L"DFW07WitnessC1"
#define ROOT_W L"C:\\ProgramData\\DistillFlow-W07-Witness-C1"
static WCHAR name[] = NAME_W;
static const char body[] = "Q04:C0:synthetic-only";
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
    WCHAR domain[64];
    DWORD d = ARRAYSIZE(domain), n = SECURITY_MAX_SID_SIZE;
    SID_NAME_USE type;
    union { SID sid; BYTE bytes[SECURITY_MAX_SID_SIZE]; } expected;
    BOOL ok;
    if (OpenThreadToken(GetCurrentThread(), TOKEN_QUERY, TRUE, &tok)) {
        CloseHandle(tok);
        return FALSE;
    }
    if (GetLastError() != ERROR_NO_TOKEN) return FALSE;
    if (!LookupAccountNameW(NULL, L"NT SERVICE\\" NAME_W, &expected, &n,
                            domain, &d, &type) || !IsValidSid(&expected) ||
        GetLengthSid(&expected) != n || _wcsicmp(domain, L"NT SERVICE") != 0) return FALSE;
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &tok)) return FALSE;
    ok = permission(tok, &expected);
    return CloseHandle(tok) && ok;
}
static DWORD record(void) {
    const DWORD len = (DWORD)(sizeof body - 1);
    DWORD wrote = 0, code = 0;
    HANDLE f;
    DWORD attr = GetFileAttributesW(ROOT_W);
    if (attr == INVALID_FILE_ATTRIBUTES || !(attr & FILE_ATTRIBUTE_DIRECTORY) ||
        (attr & FILE_ATTRIBUTE_REPARSE_POINT)) return 20;
    if (InterlockedCompareExchange(&stopping, 0, 0)) return 21;
    f = CreateFileW(ROOT_W L"\\synthetic-c1.bin", GENERIC_WRITE, 0, NULL,
                    CREATE_NEW, FILE_ATTRIBUTE_NORMAL | FILE_FLAG_OPEN_REPARSE_POINT, NULL);
    if (f == INVALID_HANDLE_VALUE) return 22;
    if (!WriteFile(f, body, len, &wrote, NULL) || wrote != len) code = 23;
    else if (!FlushFileBuffers(f)) code = 24;
    if (!CloseHandle(f)) code = 25;
    /* Any partial/uncertain result is preserved for independent readback. */
    return code;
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
        rc = record();
        if (!rc) {
            for (i = 0; i < 100 && !InterlockedCompareExchange(&stopping, 0, 0); ++i)
                Sleep(50);
            if (!InterlockedCompareExchange(&stopping, 0, 0)) rc = 26;
        }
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
