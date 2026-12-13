/* No Win32 channel or native endpoint. All witnesses have separate symbols.
 * Build the test AND client with DF_NC05_IPC_SYNTHETIC_TEST_R1. */
#include "nc05_ipc_client_r1.h"
#include "nc05_ipc_client_test_witness_r1.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
#undef NDEBUG
#include <assert.h>

static char pipe_obj, event_obj;
static struct df_nc05_native_registration_r1 r;
static struct df_nc05_native_identity_r1 identity;
static BYTE wire_expected[168];

static struct {
    unsigned int lends, sends, results, cancels, closes, times;
    ULONGLONG ticks[5], loan_deadline;
    DWORD read_count, last_error, pipe_flags, mode, handle_flags, max_wait;
    ULONG shown_pid;
    BOOL source, create_event, immediate, io_success, close_success;
    const char *reply;
    OVERLAPPED *request_io;
} w;

BOOL ipc_borrow(const struct df_nc05_native_registration_r1 *provided,
    const struct df_nc05_native_identity_r1 *live, ULONGLONG cap,
    struct df_nc05_ipc_channel_loan_r1 *loan)
{
    ++w.lends;
    assert(provided == &r && live == &identity && cap == 3000);
    if (!w.source) return FALSE;
    loan->pipe = &pipe_obj;
    loan->expected_server_pid = 77;
    loan->deadline_tick_ms = w.loan_deadline;
    return TRUE;
}

ULONGLONG ipc_tick(void)
{
    assert(w.times < sizeof(w.ticks) / sizeof(w.ticks[0]));
    return w.ticks[w.times++];
}

BOOL ipc_handle_flags(HANDLE pipe, DWORD *flags)
{
    assert(pipe == &pipe_obj);
    *flags = w.handle_flags;
    return TRUE;
}
BOOL ipc_pipe_info(HANDLE pipe, DWORD *flags, DWORD *o, DWORD *i, DWORD *n)
{
    assert(pipe == &pipe_obj && o == NULL && i == NULL && n == NULL);
    *flags = w.pipe_flags;
    return TRUE;
}
BOOL ipc_pipe_state(HANDLE pipe, DWORD *mode, DWORD *n, DWORD *m, DWORD *t, wchar_t *u, DWORD s)
{
    assert(pipe == &pipe_obj && n == NULL && m == NULL && t == NULL && u == NULL && s == 0);
    *mode = w.mode;
    return TRUE;
}
BOOL ipc_server_pid(HANDLE pipe, ULONG *pid)
{
    assert(pipe == &pipe_obj);
    *pid = w.shown_pid;
    return TRUE;
}
HANDLE ipc_create_event(SECURITY_ATTRIBUTES *s, BOOL manual, BOOL initial, const wchar_t *name)
{
    assert(s == NULL && manual && !initial && name == NULL);
    return w.create_event ? &event_obj : NULL;
}
BOOL ipc_transact(HANDLE pipe, void *in, DWORD in_n, void *out, DWORD out_n,
                  DWORD *count, OVERLAPPED *io)
{
    assert(pipe == &pipe_obj && io->hEvent == &event_obj && count == NULL);
    assert(in_n == sizeof(wire_expected) && out_n == 8);
    assert(memcmp(in, wire_expected, sizeof(wire_expected)) == 0);
    ++w.sends;
    w.request_io = io;
    memcpy(out, w.reply, 8);
    return w.immediate;
}
BOOL ipc_result(HANDLE pipe, OVERLAPPED *io, DWORD *count, DWORD timeout, BOOL alert)
{
    assert(pipe == &pipe_obj && io == w.request_io && io->hEvent == &event_obj && !alert);
    assert(timeout == w.max_wait);
    ++w.results;
    *count = w.read_count;
    return w.io_success;
}
BOOL ipc_cancel(HANDLE pipe, OVERLAPPED *io)
{
    assert(pipe == &pipe_obj && io == w.request_io && io->hEvent == &event_obj);
    ++w.cancels;
    return TRUE;
}
DWORD ipc_error(void) { return w.last_error; }
BOOL ipc_close(HANDLE h)
{
    assert(h == &event_obj);
    ++w.closes;
    return w.close_success;
}

static void setup(void)
{
    unsigned int i;
    memset(&r, 0, sizeof(r));
    memset(&identity, 0xa5, sizeof(identity));
    memset(&w, 0, sizeof(w));
    df_nc05_ipc_witness_reset_r1();
    identity.sid_size = 28;
    r.expected = identity;
    r.abi = 1;
    memcpy(wire_expected, "NC05REQ1", 8);
    for (i = 0; i < 32; ++i) {
        wire_expected[8u + i] = r.release[i] = (BYTE)(1u + i);
        wire_expected[40u + i] = r.attempt[i] = (BYTE)(33u + i);
        wire_expected[72u + i] = r.registration[i] = (BYTE)(65u + i);
        wire_expected[104u + i] = r.prearmed_observer[i] = (BYTE)(97u + i);
        wire_expected[136u + i] = r.protected_fixture[i] = (BYTE)(129u + i);
    }
    for (i = 0; i < 5; ++i) w.ticks[i] = 1000;
    w.loan_deadline = 6000;
    w.read_count = 8;
    w.last_error = ERROR_IO_PENDING;
    w.pipe_flags = PIPE_TYPE_MESSAGE;
    w.mode = PIPE_READMODE_MESSAGE;
    w.shown_pid = 77;
    w.source = TRUE;
    w.create_event = TRUE;
    w.immediate = TRUE;
    w.io_success = TRUE;
    w.close_success = TRUE;
    w.reply = "NC05ACK1";
}

int main(void)
{
    enum df_nc05_ipc_client_local_observation_r1 expected;
    unsigned int case_no, lend_count, future_calls;
    for (case_no = 0; case_no < 22; ++case_no) {
        setup();
        expected = DF_NC05_IPC_LOCAL_NO_SEND_HOLD_R1;
        switch(case_no) {
        case 0: w.source = FALSE; break;
        case 1: w.shown_pid++; break;
        case 2: w.handle_flags = HANDLE_FLAG_INHERIT; break;
        case 3: w.mode = 0; break;
        case 4: w.pipe_flags = PIPE_TYPE_MESSAGE | PIPE_SERVER_END; break;
        case 5: w.create_event = FALSE; break;
        case 6: w.ticks[1] = 3000; break;
        case 7: identity.session_id++; break;
        case 8: memset(r.registration, 0, sizeof(r.registration)); break;
        case 9: w.loan_deadline = 1000; break;
        default:
            expected = DF_NC05_IPC_LOCAL_DELIVERY_UNKNOWN_HOLD_R1;
            switch(case_no) {
            case 10: expected = DF_NC05_IPC_LOCAL_ACK_CLUE_ONLY_R1; break;
            case 11: w.reply = "NC05HLD1"; expected = DF_NC05_IPC_LOCAL_PEER_HOLD_R1; break;
            case 12: w.read_count = 7; break;
            case 13: w.reply = "NC05BAD1"; break;
            case 14: w.immediate = FALSE; w.last_error = ERROR_MORE_DATA; break;
            case 15: w.immediate = FALSE; w.loan_deadline = 1100; w.ticks[2] = 1001;
                     w.max_wait = 99; w.io_success = FALSE; break;
            case 16: w.immediate = FALSE; w.ticks[2] = 3000; break;
            case 17: w.immediate = FALSE; w.max_wait = 2000;
                     expected = DF_NC05_IPC_LOCAL_ACK_CLUE_ONLY_R1; break;
            case 18: w.ticks[3] = 3000; break;
            case 19: w.close_success = FALSE; break;
            case 20: w.immediate = FALSE; w.last_error = ERROR_BROKEN_PIPE; break;
            case 21: w.immediate = FALSE; w.max_wait = 2000; w.ticks[3] = 3000; break;
            default: assert(0); break;
            }
            break;
        }
        ipc_attempt(&r, &identity);
        assert(ipc_observation() == expected);
        assert(w.sends == (case_no < 10 ? 0u : 1u));
        assert(w.cancels == ((case_no == 15 || case_no == 16) ? 1u : 0u));
        assert(w.closes == ((case_no == 6 ||
            (case_no >= 10 && case_no != 15 && case_no != 16)) ? 1u : 0u));
        assert(w.results == (((case_no >= 10 && case_no <= 13) || case_no == 15 ||
            (case_no >= 17 && case_no <= 19) || case_no == 21) ? 1u : 0u));
        lend_count = w.lends;
        future_calls = w.times;
        ipc_attempt(&r, &identity);
        assert(w.lends == lend_count && w.times == future_calls);
        assert(w.sends == (case_no < 10 ? 0u : 1u));
    }
    puts("SYNTHETIC_TEST_ONLY 22/22; no Windows IPC or controller");
    return 0;
}
