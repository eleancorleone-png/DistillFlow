/* All OS operations are fixtures under a separate symbol namespace. */
#include "nc05_controller_enrollment_r1.h"
#include "nc05_ipc_lender_test_witness_r1.h"
#undef NDEBUG
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

static char p_obj, t_obj, channel_obj;
static struct df_nc05_controller_enrollment_r1 live;
static struct df_nc05_native_registration_r1 expected;
static struct {
    unsigned int n, borrows, opens, confirms, queried_peer, closes_channel, closes_token;
    ULONGLONG tick;
} w;

BOOL d_borrow(ULONGLONG cap, struct df_nc05_controller_enrollment_r1 *out)
{
    assert(cap == 3000);
    ++w.borrows;
    if (w.n == 1) return FALSE;
    *out = live;
    return TRUE;
}
BOOL d_confirm(const struct df_nc05_controller_enrollment_r1 *held, ULONGLONG until)
{
    assert(held->controller_process == &p_obj);
    assert(until == 1500);
    ++w.confirms;
    if (w.n == 15) w.tick = 1500;
    return w.n != 13;
}
ULONGLONG d_tick(void) { return w.tick; }
BOOL d_flags(HANDLE h, DWORD *f)
{
    assert(h == &p_obj || h == &channel_obj);
    *f = (h == &channel_obj && w.n == 17) ? HANDLE_FLAG_INHERIT : 0;
    return TRUE;
}
DWORD d_proc_id(HANDLE h) { assert(h == &p_obj); return 100; }
BOOL d_proc_times(HANDLE h, FILETIME *birth, FILETIME *death, FILETIME *k, FILETIME *u)
{
    assert(h == &p_obj);
    assert(death != NULL && k != NULL && u != NULL);
    birth->dwHighDateTime = 0;
    birth->dwLowDateTime = (w.n == 6) ? 78 : 77;
    return TRUE;
}
DWORD d_wait(HANDLE h, DWORD timeout)
{
    assert(h == &p_obj && timeout == 0);
    return w.n == 5 ? 0 : WAIT_TIMEOUT;
}
BOOL d_open_token(HANDLE h, DWORD a, HANDLE *t)
{
    assert(h == &p_obj && a == TOKEN_QUERY);
    if (w.n == 18) return FALSE;
    *t = &t_obj;
    return TRUE;
}
BOOL d_token_info(HANDLE h, TOKEN_INFORMATION_CLASS which, void *buf, DWORD size, DWORD *count)
{
    const struct df_nc05_native_identity_r1 *p = &live.controller_identity;
    assert(h == &t_obj);
    switch(which) {
    case TokenUser: {
        TOKEN_USER *user = buf;
        assert(size >= (DWORD)(sizeof(TOKEN_USER) + p->sid_size));
        user->User.Sid = (BYTE *)buf + sizeof(TOKEN_USER);
        memcpy(user->User.Sid, p->sid, (size_t)p->sid_size);
        if (w.n == 19) ((BYTE *)user->User.Sid)[7] ^= 1u;
        *count = (DWORD)sizeof(TOKEN_USER) + p->sid_size;
        return TRUE;
    }
    case TokenSessionId:
        assert(size == sizeof(DWORD));
        *(DWORD *)buf = p->session_id;
        *count = size;
        return TRUE;
    case TokenStatistics: {
        TOKEN_STATISTICS *stats = buf;
        assert(size == sizeof(*stats));
        memset(stats, 0, sizeof(*stats));
        stats->TokenId = p->token_id;
        stats->AuthenticationId = p->authentication_id;
        stats->ModifiedId = p->modified_id;
        if (w.n == 14 && w.confirms != 0) stats->ModifiedId.LowPart++;
        stats->TokenType = TokenPrimary;
        *count = size;
        return TRUE;
    }
    default: assert(0); return FALSE;
    }
}
BOOL d_sid(PSID s) { assert(s != NULL); return TRUE; }
DWORD d_sid_size(PSID s) { assert(s != NULL); return 8; }
HANDLE d_open(const wchar_t *path, DWORD a, DWORD share, SECURITY_ATTRIBUTES *sa,
              DWORD disposition, DWORD flags, HANDLE h)
{
    assert(wcscmp(path, L"\\\\.\\pipe\\DistillFlow.W07.Q04.NC05.R1") == 0);
    assert(a == (GENERIC_READ | FILE_WRITE_DATA | FILE_WRITE_ATTRIBUTES));
    assert(share == 0 && sa == NULL && disposition == OPEN_EXISTING && h == NULL);
    assert(flags == (FILE_FLAG_OVERLAPPED | SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION));
    ++w.opens;
    return w.n == 8 ? INVALID_HANDLE_VALUE : &channel_obj;
}
BOOL d_pipe_info(HANDLE h, DWORD *flags, DWORD *o, DWORD *i, DWORD *max)
{
    assert(h == &channel_obj && o == NULL && i == NULL);
    *flags = PIPE_TYPE_MESSAGE;
    *max = w.n == 10 ? 2 : 1;
    return TRUE;
}
BOOL d_pipe_pid(HANDLE h, ULONG *pid)
{
    assert(h == &channel_obj);
    ++w.queried_peer;
    *pid = w.n == 9 || (w.n == 16 && w.queried_peer == 2) ? 101 : 100;
    return TRUE;
}
BOOL d_pipe_session(HANDLE h, ULONG *session)
{
    assert(h == &channel_obj);
    *session = w.n == 20 ? 3 : 0;
    return TRUE;
}
BOOL d_pipe_set(HANDLE h, DWORD *mode, DWORD *m, DWORD *t)
{
    assert(h == &channel_obj && (*mode == (PIPE_READMODE_MESSAGE | PIPE_WAIT)));
    assert(m == NULL && t == NULL);
    return w.n != 11;
}
BOOL d_pipe_state(HANDLE h, DWORD *mode, DWORD *n, DWORD *m, DWORD *t, wchar_t *u, DWORD sz)
{
    assert(h == &channel_obj && n == NULL && m == NULL && t == NULL && u == NULL && sz == 0);
    *mode = w.n == 21 ? 0 : PIPE_READMODE_MESSAGE;
    return TRUE;
}
BOOL d_peek(HANDLE h, void *b, DWORD n, DWORD *got, DWORD *avail, DWORD *left)
{
    assert(h == &channel_obj && b == NULL && n == 0 && got == NULL);
    *avail = w.n == 12 ? 8 : 0;
    *left = *avail;
    return TRUE;
}
BOOL d_close(HANDLE h)
{
    assert(h != &p_obj);
    if (h == &channel_obj) ++w.closes_channel;
    else {
        assert(h == &t_obj);
        ++w.closes_token;
    }
    return TRUE;
}

static void init(unsigned int n)
{
    memset(&live, 0, sizeof(live));
    memset(&expected, 0, sizeof(expected));
    memset(&w, 0, sizeof(w));
    df_nc05_lender_witness_reset_r1();
    w.n = n;
    w.tick = 1000;
    expected.abi = DF_NC05_NATIVE_ABI_R1;
    expected.expected.process_id = 900;
    expected.expected.session_id = 1;
    expected.expected.process_birth.dwLowDateTime = 44;
    expected.expected.sid_size = 8;
    expected.expected.sid[0] = 1;
    expected.expected.sid[7] = 3;
    expected.profile[0] = 1;
    expected.schedule[0] = 2;
    expected.release[0] = 3;
    expected.host_epoch[0] = 4;
    expected.attempt[0] = 5;
    expected.registration[0] = 6;
    expected.prearmed_observer[0] = 7;
    expected.protected_fixture[0] = 8;
    live.binding = expected;
    live.controller_process = &p_obj;
    live.controller_identity.process_id = 100;
    live.controller_identity.process_birth.dwLowDateTime = 77;
    live.controller_identity.sid_size = 8;
    live.controller_identity.sid[0] = 1;
    live.controller_identity.sid[7] = 4;
    live.controller_identity.modified_id.LowPart = 10;
    live.deadline_tick_ms = n == 7 ? 1000 : 1500;
    live.enrollment_original_sha256[0] = n == 4 ? 0 : 9;
    if (n == 2) live.binding.attempt[0]++;
    if (n == 3) live.controller_identity.sid[7] = 3;
    if (n == 22) live.binding.release[0]++;
}

int main(void)
{
    unsigned int n, previous;
    for (n = 0; n <= 22; ++n) {
        const BOOL expect_open = n == 0 || (n >= 8 && n <= 17) || n == 20 || n == 21;
        struct df_nc05_ipc_channel_loan_r1 lease;
        init(n);
        memset(&lease, 0xff, sizeof(lease));
        assert(d_lend(&expected, &expected.expected, 3000, &lease) == (n == 0));
        assert(w.opens == (expect_open ? 1u : 0u));
        assert(w.closes_channel == (expect_open && n != 0 && n != 8 ? 1u : 0u));
        if (n == 0) {
            assert(lease.pipe == &channel_obj && lease.expected_server_pid == 100);
            assert(lease.deadline_tick_ms == 1500 && w.confirms == 1);
            assert(w.closes_token == 2 && w.queried_peer == 2);
        } else {
            assert(lease.pipe == NULL && lease.expected_server_pid == 0 &&
                   lease.deadline_tick_ms == 0);
        }
        previous = w.borrows;
        assert(!d_lend(&expected, &expected.expected, 3000, &lease));
        assert(w.borrows == previous);
        assert(w.opens == (expect_open ? 1u : 0u));
    }
    puts("SYNTHETIC_LENDER_ONLY 23/23; no Windows pipe or actual enrollment");
    return 0;
}
