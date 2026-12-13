/* Win8+ private controller only. Link #24 receiver and protected provider.
 * No ledger, grant, impersonation, client-selected target or fixture dispatch. */
#include "nc05_server_channel_r1.h"
#include <string.h>

typedef struct df_nc05_server_pin_r1 Pin;
typedef struct df_nc05_native_identity_r1 Identity;
static volatile LONG used;
static struct {
    Pin pin;
    struct df_nc05_rx_r1 rx;
    OVERLAPPED connect;
    ULONGLONG limit;
    DWORD owner;
    BOOL ready, loan, quarantine;
} channel;

static BOOL valid(HANDLE h) { return h && h != INVALID_HANDLE_VALUE; }
static BOOL private_handle(HANDLE h) {
    DWORD flags;
    return valid(h) && GetHandleInformation(h, &flags) && !(flags & HANDLE_FLAG_INHERIT);
}
static DWORD left(ULONGLONG limit) {
    ULONGLONG t = GetTickCount64();
    return t < limit && limit - t <= 2000 ? (DWORD)(limit - t) : 0;
}
static BOOL sid_ok(BYTE *s, DWORD n) {
    return n >= 8 && n <= SECURITY_MAX_SID_SIZE && n == 8u + 4u*s[1] &&
           IsValidSid(s) && GetLengthSid(s) == n;
}

static BOOL info(HANDLE t, TOKEN_INFORMATION_CLASS kind, void *p, DWORD n) {
    DWORD got;
    return GetTokenInformation(t, kind, p, n, &got) && got == n;
}

/* OS query only; deny even a filtered administrator. No user/group names,
 * broker, OpenProcess by PID, token duplication or privilege request. */
static BOOL token_matches(HANDLE t, BYTE *sid, const Identity *peer) {
    union { TOKEN_USER user; TOKEN_GROUPS groups; BYTE b[16384]; } data;
    DWORD got, i, session;
    TOKEN_ELEVATION elevated;
    TOKEN_ELEVATION_TYPE type;
    TOKEN_STATISTICS stats;
    if (!GetTokenInformation(t, TokenUser, &data, sizeof data, &got) ||
        !EqualSid(data.user.User.Sid, sid)) return FALSE;
    if (!peer) return TRUE;
    if (!info(t, TokenElevation, &elevated, sizeof elevated) || elevated.TokenIsElevated ||
        !info(t, TokenElevationType, &type, sizeof type) || type != TokenElevationTypeDefault ||
        !info(t, TokenSessionId, &session, sizeof session) || session != peer->session_id ||
        !info(t, TokenStatistics, &stats, sizeof stats) || stats.TokenType != TokenPrimary ||
        memcmp(&stats.TokenId, &peer->token_id, sizeof stats.TokenId) ||
        memcmp(&stats.AuthenticationId, &peer->authentication_id, sizeof stats.AuthenticationId) ||
        memcmp(&stats.ModifiedId, &peer->modified_id, sizeof stats.ModifiedId) ||
        !GetTokenInformation(t, TokenGroups, &data, sizeof data, &got) || !data.groups.GroupCount) return FALSE;
    for (i=0; i<data.groups.GroupCount; ++i)
        if (IsWellKnownSid(data.groups.Groups[i].Sid, WinBuiltinAdministratorsSid))
            return FALSE;
    return TRUE;
}
static BOOL identity(HANDLE process, BYTE *sid, const Identity *peer) {
    BOOL result;
    HANDLE t;
    if (!OpenProcessToken(process, TOKEN_QUERY, &t)) return FALSE;
    result = token_matches(t, sid, peer);
    return CloseHandle(t) && result;
}

static BOOL pinned(const Pin *p) {
    const struct df_nc05_native_registration_r1 *r = &p->original;
    static const BYTE zero[32] = {0};
    return memcmp(r->profile,zero,32) && memcmp(r->schedule,zero,32) &&
        memcmp(r->release,zero,32) && memcmp(r->host_epoch,zero,32) &&
        memcmp(r->attempt,zero,32) && memcmp(r->registration,zero,32) &&
        memcmp(r->prearmed_observer,zero,32) && memcmp(r->protected_fixture,zero,32);
}
static BOOL current(HANDLE connected, ULONGLONG limit) {
    Pin *p = &channel.pin;
    Identity *a = &p->original.expected;
    FILETIME birth, exit_time, kernel, user;
    ULONG pid, session;
    HANDLE token;
    if (!left(limit)) return FALSE;
    if (OpenThreadToken(GetCurrentThread(), TOKEN_QUERY, TRUE, &token)) {
        CloseHandle(token);
        return FALSE;
    }
    if (GetLastError() != ERROR_NO_TOKEN) return FALSE;
    if (connected && (!GetNamedPipeClientProcessId(connected, &pid) ||
        !GetNamedPipeClientSessionId(connected, &session) ||
        pid != a->process_id || session != a->session_id)) return FALSE;
    return private_handle(p->executor) && GetProcessId(p->executor) == a->process_id &&
        GetProcessTimes(p->executor, &birth, &exit_time, &kernel, &user) &&
        !memcmp(&birth, &a->process_birth, sizeof birth) &&
        identity(GetCurrentProcess(), p->controller_sid, NULL) &&
        identity(p->executor, a->sid, a) && left(limit) &&
        df_nc05_server_still_current_r1(p, connected, limit) == TRUE &&
        WaitForSingleObject(p->executor, 0) == WAIT_TIMEOUT && left(limit);
}

/* Only the enrolled dedicated peer receives an ACE; no create-instance bit.
 * FILE_GENERIC_WRITE would also grant FILE_CREATE_PIPE_INSTANCE. */
static HANDLE create_channel(Pin *p) {
    union { ACL acl; BYTE b[sizeof(ACL)+sizeof(ACCESS_ALLOWED_ACE)+SECURITY_MAX_SID_SIZE]; } d;
    SECURITY_DESCRIPTOR descriptor;
    SECURITY_ATTRIBUTES sa = {sizeof sa, &descriptor, FALSE};
    DWORD rights = FILE_GENERIC_READ | FILE_WRITE_DATA | FILE_WRITE_ATTRIBUTES;
    if (!InitializeAcl(&d.acl, sizeof d, ACL_REVISION) ||
        !AddAccessAllowedAce(&d.acl, ACL_REVISION, rights, p->original.expected.sid) ||
        !InitializeSecurityDescriptor(&descriptor, SECURITY_DESCRIPTOR_REVISION) ||
        !SetSecurityDescriptorOwner(&descriptor, p->controller_sid, FALSE) ||
        !SetSecurityDescriptorDacl(&descriptor, TRUE, &d.acl, FALSE) ||
        !SetSecurityDescriptorControl(&descriptor, SE_DACL_PROTECTED, SE_DACL_PROTECTED) ||
        !IsValidSecurityDescriptor(&descriptor) || !left(channel.limit)) return NULL;
    return CreateNamedPipeW(L"\\\\.\\pipe\\DistillFlow.W07.Q04.NC05.R1",
        PIPE_ACCESS_DUPLEX | FILE_FLAG_FIRST_PIPE_INSTANCE | FILE_FLAG_OVERLAPPED,
        PIPE_TYPE_MESSAGE | PIPE_READMODE_MESSAGE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS,
        1, 8, 168, 0, &sa);
}

static BOOL accept_once(void) {
    HANDLE h = channel.rx.pipe;
    DWORD err, count = 0;
    if (!left(channel.limit)) return FALSE;
    if (ConnectNamedPipe(h, &channel.connect)) return TRUE;
    err = GetLastError();
    if (err == ERROR_PIPE_CONNECTED) return TRUE;
    if (err != ERROR_IO_PENDING) return FALSE;
    if (GetOverlappedResultEx(h, &channel.connect, &count, left(channel.limit), FALSE))
        return TRUE;
    channel.quarantine = TRUE;
    (void)CancelIoEx(h, &channel.connect);
    return FALSE;
}

struct df_nc05_rx_r1 *df_nc05_rx_claim_connected_r1(ULONGLONG limit) {
    if (channel.owner != GetCurrentThreadId() || !channel.ready) return NULL;
    channel.ready = FALSE;
    if (limit < channel.limit) channel.limit = limit;
    if (!current(channel.rx.pipe, channel.limit)) return NULL;
    channel.loan = TRUE;
    channel.rx.deadline = channel.limit;
    return &channel.rx;
}
BOOL df_nc05_rx_read_current_r1(HANDLE h, ULONGLONG limit,
                               struct df_nc05_native_registration_r1 *out) {
    if (channel.owner != GetCurrentThreadId() || !channel.loan || !out ||
        channel.rx.pipe != h || limit != channel.limit || !current(h,limit)) return FALSE;
    *out = channel.pin.original;
    return TRUE;
}
void df_nc05_rx_retire_r1(struct df_nc05_rx_r1 *s, enum df_nc05_rx_disposition_r1 end) {
    if (channel.owner != GetCurrentThreadId() || s != &channel.rx || !channel.loan) return;
    channel.loan = FALSE;
    if (end != DF_RX_RETIRE) channel.quarantine = TRUE;
}

static void drop(HANDLE h) {
    if (valid(h) && !CloseHandle(h)) channel.quarantine = TRUE;
}
void df_nc05_server_handshake_once_r1(void) {
    Pin *p = &channel.pin;
    Identity *a = &p->original.expected;
    ULONGLONG start = GetTickCount64();
    if (InterlockedCompareExchange(&used, 1, 0) != 0) return;
    channel.limit = start + 2000u;
    if (channel.limit <= start || df_nc05_server_begin_r1(channel.limit, p) != TRUE) return;
    if (p->deadline < channel.limit) channel.limit = p->deadline;
    if (p->original.abi != DF_NC05_NATIVE_ABI_R1 || !pinned(p) || !a->process_id || !a->session_id ||
        !sid_ok(a->sid, a->sid_size) || !sid_ok(p->controller_sid,p->controller_sid_size) ||
        EqualSid(p->controller_sid,a->sid) || !current(NULL,channel.limit)) goto done;
    channel.connect.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
    channel.rx.rd.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
    channel.rx.wr.hEvent = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (!private_handle(channel.connect.hEvent) || !private_handle(channel.rx.rd.hEvent) ||
        !private_handle(channel.rx.wr.hEvent)) goto done;
    channel.rx.pipe = create_channel(p);
    if (!private_handle(channel.rx.pipe) || !accept_once() ||
        !current(channel.rx.pipe, channel.limit)) goto done;
    channel.owner = GetCurrentThreadId();
    channel.ready = TRUE;
    df_nc05_controller_receive_once_r1();
    channel.ready = FALSE;
    channel.owner = 0;
done:
    if (channel.loan) channel.quarantine = TRUE;
    if (!channel.quarantine) {
        drop(channel.rx.pipe);
        drop(channel.rx.wr.hEvent);
        drop(channel.rx.rd.hEvent);
        drop(channel.connect.hEvent);
    }
    df_nc05_server_end_r1(channel.quarantine);
}
