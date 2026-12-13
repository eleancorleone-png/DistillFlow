/* Fixed local NC05 endpoint lender, PERSONAL BUILD CANDIDATE ONLY.
 * Zero pipe opens before protected-source admission. One narrowly scoped
 * open, no reconnect, no requests, no controller DB, keys or launcher.
 */
#include "nc05_controller_enrollment_byte_r2.h"
#include <stddef.h>
#include <stdint.h>
#include <string.h>

#ifdef DF_NC05_IPC_LENDER_TEST_R1
#include "nc05_ipc_byte_lender_test_witness_r2.h"
#else
#define d_borrow df_nc05_trusted_borrow_controller_enrollment_byte_r2
#define d_confirm df_nc05_trusted_confirm_controller_enrollment_byte_r2
#define d_lend df_nc05_ipc_borrow_verified_controller_channel_r1
#define d_tick GetTickCount64
#define d_flags GetHandleInformation
#define d_proc_id GetProcessId
#define d_proc_times GetProcessTimes
#define d_wait WaitForSingleObject
#define d_token_info GetTokenInformation
#define d_sid IsValidSid
#define d_sid_size GetLengthSid
#define d_open CreateFileW
#define d_pipe_info GetNamedPipeInfo
#define d_pipe_pid GetNamedPipeServerProcessId
#define d_pipe_session GetNamedPipeServerSessionId
#define d_pipe_state GetNamedPipeHandleStateW
#define d_peek PeekNamedPipe
#define d_close CloseHandle
#endif

static const wchar_t endpoint[] = L"\\\\.\\pipe\\DistillFlow.W07.Q04.NC05.R1";
static volatile LONG attempted;
typedef union {
    TOKEN_USER layout;
    BYTE bytes[1024];
} user_storage;

static BOOL nonzero(const BYTE *s)
{
    BYTE z = 0;
    unsigned int i;
    for (i = 0; i < DF_NC05_DIGEST_BYTES; ++i) z = (BYTE)(z | s[i]);
    return z != 0;
}

static BOOL same_pin(const BYTE *a, const BYTE *b)
{
    return nonzero(a) && memcmp(a, b, DF_NC05_DIGEST_BYTES) == 0;
}

static BOOL same_luid(LUID a, LUID b)
{
    return a.LowPart == b.LowPart && a.HighPart == b.HighPart;
}

static BOOL sane_sid_size(DWORD n)
{
    return n >= 8u && n <= SECURITY_MAX_SID_SIZE;
}

static BOOL same_sid(DWORD as, const BYTE *a, DWORD bs, const BYTE *b)
{
    return sane_sid_size(as) && as == bs && memcmp(a, b, (size_t)as) == 0;
}

static BOOL same_birth(FILETIME a, FILETIME b)
{
    return (a.dwLowDateTime != 0 || a.dwHighDateTime != 0) &&
           a.dwHighDateTime == b.dwHighDateTime && a.dwLowDateTime == b.dwLowDateTime;
}

static BOOL same_identity(const struct df_nc05_native_identity_r1 *a,
                          const struct df_nc05_native_identity_r1 *b)
{
    return a->process_id != 0 && a->process_id == b->process_id &&
           a->session_id == b->session_id && same_birth(a->process_birth, b->process_birth) &&
           same_sid(a->sid_size, a->sid, b->sid_size, b->sid) &&
           same_luid(a->token_id, b->token_id) &&
           same_luid(a->authentication_id, b->authentication_id) &&
           same_luid(a->modified_id, b->modified_id);
}

static BOOL same_scope(const struct df_nc05_native_registration_r1 *a,
                       const struct df_nc05_native_registration_r1 *b,
                       const struct df_nc05_native_identity_r1 *client)
{
    return a->abi == DF_NC05_NATIVE_ABI_R1 && a->abi == b->abi &&
           same_identity(&a->expected, client) && same_identity(&b->expected, client) &&
           same_pin(a->profile, b->profile) && same_pin(a->schedule, b->schedule) &&
           same_pin(a->release, b->release) && same_pin(a->host_epoch, b->host_epoch) &&
           same_pin(a->attempt, b->attempt) && same_pin(a->registration, b->registration) &&
           same_pin(a->prearmed_observer, b->prearmed_observer) &&
           same_pin(a->protected_fixture, b->protected_fixture);
}

static BOOL sid_of_token_matches(HANDLE token, const struct df_nc05_native_identity_r1 *p)
{
    user_storage buf;
    DWORD got = 0;
    uintptr_t start, pos;
    size_t offset, needed;
    PSID sid;
    if (!d_token_info(token, TokenUser, &buf, (DWORD)sizeof(buf), &got) ||
        got < (DWORD)sizeof(TOKEN_USER) || got > (DWORD)sizeof(buf))
        return FALSE;
    sid = buf.layout.User.Sid;
    start = (uintptr_t)buf.bytes;
    pos = (uintptr_t)sid;
    if (sid == NULL || pos < start || (pos % sizeof(DWORD)) != 0) return FALSE;
    offset = (size_t)(pos - start);
    if (offset < sizeof(TOKEN_USER) || offset > (size_t)got ||
        (size_t)got - offset < 8u) return FALSE;
    needed = 8u + 4u * (size_t)buf.bytes[offset + 1u];
    return needed <= (size_t)got - offset && d_sid(sid) &&
           needed == (size_t)d_sid_size(sid) &&
           same_sid((DWORD)needed, buf.bytes + offset, p->sid_size, p->sid);
}

static BOOL valid_stats(const TOKEN_STATISTICS *stats,
                        const struct df_nc05_native_identity_r1 *p)
{
    return stats->TokenType == TokenPrimary && same_luid(stats->TokenId, p->token_id) &&
           same_luid(stats->AuthenticationId, p->authentication_id) &&
           same_luid(stats->ModifiedId, p->modified_id);
}

static BOOL fixed_info(HANDLE token, TOKEN_INFORMATION_CLASS cls, void *out, DWORD size)
{
    DWORD got = 0;
    return d_token_info(token, cls, out, size, &got) && got == size;
}

/* The protected source establishes which object is trusted. Numeric PID,
 * pipe path and SID shape alone are never identity/authentication. */
static BOOL live_controller(const struct df_nc05_controller_enrollment_byte_r2 *e)
{
    const struct df_nc05_native_identity_r1 *p = &e->controller_identity;
    HANDLE process = e->controller_process, token = e->controller_primary_query_token;
    FILETIME birth, death, kt, ut;
    TOKEN_STATISTICS s1, s2;
    DWORD flags = 0, token_flags = 0, session = 0;
    BOOL ok;
    if (process == NULL || process == INVALID_HANDLE_VALUE ||
        token == NULL || token == INVALID_HANDLE_VALUE || token == process ||
        !d_flags(token, &token_flags) || (token_flags & HANDLE_FLAG_INHERIT) != 0 ||
        !d_flags(process, &flags) || (flags & HANDLE_FLAG_INHERIT) != 0 ||
        d_wait(process, 0) != WAIT_TIMEOUT || d_proc_id(process) != p->process_id ||
        !d_proc_times(process, &birth, &death, &kt, &ut) ||
        !same_birth(birth, p->process_birth))
        return FALSE;
    ok = fixed_info(token, TokenStatistics, &s1, (DWORD)sizeof(s1)) && valid_stats(&s1, p) &&
         fixed_info(token, TokenSessionId, &session, (DWORD)sizeof(session)) &&
         session == p->session_id && sid_of_token_matches(token, p) &&
         fixed_info(token, TokenStatistics, &s2, (DWORD)sizeof(s2)) && valid_stats(&s2, p);
    return ok && d_wait(process, 0) == WAIT_TIMEOUT; /* borrowed handles */
}

static BOOL matching_endpoint(HANDLE pipe, const struct df_nc05_native_identity_r1 *p)
{
    DWORD flags = 0, pipe_flags = 0, instances = 0;
    ULONG pid = 0, session = 0;
    return d_flags(pipe, &flags) && (flags & HANDLE_FLAG_INHERIT) == 0 &&
           d_pipe_info(pipe, &pipe_flags, NULL, NULL, &instances) &&
           (pipe_flags & PIPE_TYPE_MESSAGE) != 0 && (pipe_flags & PIPE_SERVER_END) == 0 &&
           instances == 1 && d_pipe_pid(pipe, &pid) && pid == p->process_id &&
           d_pipe_session(pipe, &session) && session == p->session_id;
}

BOOL d_lend(const struct df_nc05_native_registration_r1 *registered,
            const struct df_nc05_native_identity_r1 *observed,
            ULONGLONG latest_tick_ms, struct df_nc05_ipc_channel_loan_r1 *out)
{
    struct df_nc05_controller_enrollment_byte_r2 e = {0};
    HANDLE pipe;
    /* The named-pipe query APIs document GENERIC_READ. Do NOT grant
     * GENERIC_WRITE, which includes FILE_CREATE_PIPE_INSTANCE. */
    const DWORD access = GENERIC_READ | FILE_WRITE_DATA;
    DWORD actual = 0, avail = 0, left = 0;
    ULONGLONG now, limit;
    if (out == NULL) return FALSE;
    memset(out, 0, sizeof(*out));
    if (InterlockedCompareExchange(&attempted, 1, 0) != 0) return FALSE;
    now = d_tick();
    if (registered == NULL || observed == NULL || observed->session_id == 0 ||
        latest_tick_ms <= now || latest_tick_ms - now > DF_NC05_IPC_LOCAL_BUDGET_MS_R1 ||
        !d_borrow(latest_tick_ms, &e) || !same_scope(registered, &e.binding, observed) ||
        !nonzero(e.enrollment_original_sha256) || e.controller_identity.process_id == 0 ||
        e.controller_identity.process_id == observed->process_id ||
        !sane_sid_size(e.controller_identity.sid_size) ||
        same_sid(observed->sid_size, observed->sid, e.controller_identity.sid_size,
                 e.controller_identity.sid) || !live_controller(&e))
        return FALSE;
    limit = e.deadline_tick_ms < latest_tick_ms ? e.deadline_tick_ms : latest_tick_ms;
    if (d_tick() >= limit) return FALSE;

    /* Single local OPEN_EXISTING. No waiting to obtain an instance, no connect
     * fallback and no trust in the name. Authentication before any send. */
    pipe = d_open(endpoint, access, 0, NULL, OPEN_EXISTING,
                  FILE_FLAG_OVERLAPPED | SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION,
                  NULL);
    if (pipe == INVALID_HANDLE_VALUE || pipe == NULL) return FALSE;

    if (d_tick() >= limit || !matching_endpoint(pipe, &e.controller_identity) ||
        !d_pipe_state(pipe, &actual, NULL, NULL, NULL, NULL, 0) ||
        (actual & PIPE_READMODE_MESSAGE) != PIPE_READMODE_BYTE || (actual & PIPE_NOWAIT) != 0 ||
        /* Early queue sanity only; not an EOF or stream-completeness proof. */
        !d_peek(pipe, NULL, 0, NULL, &avail, &left) || avail != 0 || left != 0 ||
        !d_confirm(&e, limit) || !live_controller(&e) ||
        !matching_endpoint(pipe, &e.controller_identity) || d_tick() >= limit) {
        (void)d_close(pipe);
        return FALSE;
    }

    /* #25 consumes the loan next, in this one process. Kernel/process lifetime
     * holds the endpoint until exit, including an uncertain overlapped result. */
    out->pipe = pipe;
    out->expected_server_pid = e.controller_identity.process_id;
    out->deadline_tick_ms = limit;
    return TRUE;
}

#ifdef DF_NC05_IPC_LENDER_TEST_R1
void df_nc05_lender_witness_reset_r1(void) { attempted = 0; }
#endif
