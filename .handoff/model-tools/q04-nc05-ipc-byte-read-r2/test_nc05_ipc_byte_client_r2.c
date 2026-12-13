/* Fake OS only; actual byte-stream kernel behavior is not emulated/proven. */
#include "nc05_ipc_client_byte_r2.h"
#include "nc05_ipc_byte_client_test_witness_r2.h"
#undef NDEBUG
#include <assert.h>
#include <stdio.h>
#include <string.h>

static char p_obj, write_obj, read_obj;
static struct df_nc05_native_registration_r1 reg;
static struct df_nc05_native_identity_r1 id;
static BYTE expected_wire[168];
static struct {
    unsigned int n, lends, events, writes, reads, results, cancels, closed_write, closed_read;
    ULONGLONG now;
    DWORD error;
    OVERLAPPED *write_io, *read_io;
    const char *response;
} w;

BOOL ipc_borrow(const struct df_nc05_native_registration_r1 *a,
                const struct df_nc05_native_identity_r1 *b,
                ULONGLONG deadline, struct df_nc05_ipc_channel_loan_r1 *loan)
{
    assert(a == &reg && b == &id && deadline == 3000);
    w.lends++;
    if (w.n == 1) return FALSE;
    loan->pipe = &p_obj;
    loan->expected_server_pid = 20;
    loan->deadline_tick_ms = (w.n == 4 || w.n == 19) ? 1100 : 6000;
    return TRUE;
}
ULONGLONG ipc_tick(void) { return w.now; }
BOOL ipc_handle_flags(HANDLE h, DWORD *flags)
{
    assert(h == &p_obj);
    *flags = w.n == 22 ? HANDLE_FLAG_INHERIT : 0;
    return TRUE;
}
BOOL ipc_pipe_info(HANDLE h, DWORD *flags, DWORD *out, DWORD *in, DWORD *n)
{
    assert(h == &p_obj && out == NULL && in == NULL && n == NULL);
    *flags = PIPE_TYPE_MESSAGE;
    return TRUE;
}
BOOL ipc_pipe_state(HANDLE h, DWORD *flags, DWORD *n, DWORD *x, DWORD *y, wchar_t *u, DWORD s)
{
    assert(h == &p_obj && n == NULL && x == NULL && y == NULL && u == NULL && s == 0);
    *flags = w.n == 21 ? PIPE_NOWAIT : w.n == 2 ? PIPE_READMODE_MESSAGE : PIPE_READMODE_BYTE;
    return TRUE;
}
BOOL ipc_server_pid(HANDLE h, ULONG *pid)
{
    assert(h == &p_obj);
    *pid = w.n == 23 ? 21 : 20;
    return TRUE;
}
HANDLE ipc_create_event(SECURITY_ATTRIBUTES *a, BOOL manual, BOOL signaled, const wchar_t *name)
{
    assert(a == NULL && manual && !signaled && name == NULL);
    ++w.events;
    if (w.events == 1) return w.n == 14 ? NULL : &write_obj;
    assert(w.events == 2);
    if (w.n == 19) w.now = 1100;
    return w.n == 3 ? NULL : &read_obj;
}
BOOL ipc_write(HANDLE h, const void *data, DWORD size, DWORD *count, OVERLAPPED *io)
{
    assert(h == &p_obj && size == 168 && count == NULL && io->hEvent == &write_obj);
    assert(memcmp(data, expected_wire, 168) == 0);
    ++w.writes;
    w.write_io = io;
    if (w.n == 5) w.error = ERROR_BROKEN_PIPE;
    else w.error = ERROR_IO_PENDING;
    return w.n != 4 && w.n != 5 && w.n != 12 && w.n != 15;
}
BOOL ipc_read(HANDLE h, void *data, DWORD size, DWORD *count, OVERLAPPED *io)
{
    assert(h == &p_obj && size == 9 && count == NULL && io->hEvent == &read_obj);
    assert(w.writes == 1 && w.write_io != io);
    ++w.reads;
    w.read_io = io;
    memcpy(data, w.response, 9u);
    w.error = w.n == 10 ? ERROR_BROKEN_PIPE : ERROR_IO_PENDING;
    return w.n != 10 && w.n != 11 && w.n != 12;
}
BOOL ipc_result(HANDLE h, OVERLAPPED *io, DWORD *count, DWORD budget, BOOL alert)
{
    assert(h == &p_obj && !alert);
    ++w.results;
    if (io == w.write_io) {
        *count = w.n == 6 ? 167u : w.n == 24 ? 0u : 168u;
        if (w.n == 4) { assert(budget == 100); return FALSE; }
        if (w.n == 12 || w.n == 15) {
            assert(budget == 2000);
            w.now = w.n == 15 ? 3000 : 2500;
        } else {
            assert(budget == 0);
        }
    } else {
        assert(io == w.read_io);
        *count = w.n == 7 ? 7u : w.n == 8 ? 9u : w.n == 20 ? 0u : 8u;
        if (w.n == 11) { assert(budget == 2000); return FALSE; }
        if (w.n == 12) assert(budget == 500);
        else assert(budget == 0);
        if (w.n == 13) w.now = 3000;
    }
    return TRUE;
}
BOOL ipc_cancel(HANDLE h, OVERLAPPED *io)
{
    assert(h == &p_obj);
    assert((w.n == 4 && io == w.write_io) || (w.n == 11 && io == w.read_io));
    ++w.cancels;
    return TRUE;
}
DWORD ipc_error(void) { return w.error; }
BOOL ipc_close(HANDLE h)
{
    if (h == &write_obj) ++w.closed_write;
    else { assert(h == &read_obj); ++w.closed_read; }
    return w.n != 18;
}

static void init(unsigned int n)
{
    unsigned int i;
    memset(&w, 0, sizeof(w));
    memset(&reg, 0, sizeof(reg));
    memset(&id, 0, sizeof(id));
    df_nc05_ipc_witness_reset_r1();
    w.n = n;
    w.now = 1000;
    w.response = n == 9 ? "NC05HLD1" : n == 16 ? "NC05BAD1" : "NC05ACK1";
    id.process_id = 8;
    id.session_id = 1;
    id.process_birth.dwLowDateTime = 9;
    id.sid_size = 9;
    reg.abi = 1;
    reg.expected = id;
    memcpy(expected_wire, "NC05REQ1", 8);
    for (i = 0; i < 32; ++i) {
        expected_wire[8u + i] = reg.release[i] = (BYTE)(1u + i);
        expected_wire[40u + i] = reg.attempt[i] = (BYTE)(33u + i);
        expected_wire[72u + i] = reg.registration[i] = (BYTE)(65u + i);
        expected_wire[104u + i] = reg.prearmed_observer[i] = (BYTE)(97u + i);
        expected_wire[136u + i] = reg.protected_fixture[i] = (BYTE)(129u + i);
    }
    if (n == 17) id.process_id++;
}
int main(void)
{
    unsigned int n, lends, writes, reads;
    for (n = 0; n < 25; ++n) {
        const BOOL no_write = n == 1 || n == 2 || n == 3 || n == 14 || n == 17 ||
                              n == 19 || n == 21 || n == 22 || n == 23;
        const BOOL no_read = no_write || n == 4 || n == 5 || n == 6 || n == 15 || n == 24;
        enum df_nc05_ipc_client_local_observation_r1 expected = no_write ?
            DF_NC05_IPC_LOCAL_NO_SEND_HOLD_R1 : DF_NC05_IPC_LOCAL_DELIVERY_UNKNOWN_HOLD_R1;
        init(n);
        if (n == 9) expected = DF_NC05_IPC_LOCAL_PEER_HOLD_R1;
        if (n == 0 || n == 12) expected = DF_NC05_IPC_LOCAL_ACK_CLUE_ONLY_R1;
        ipc_attempt(&reg, &id);
        assert(ipc_observation() == expected);
        assert(w.writes == (no_write ? 0u : 1u));
        assert(w.reads == (no_read ? 0u : 1u));
        assert(w.cancels == (n == 4 || n == 11 ? 1u : 0u));
        if (n == 4) assert(w.closed_write == 0 && w.closed_read == 1);
        if (n == 11) assert(w.closed_write == 1 && w.closed_read == 0);
        if (n == 3) assert(w.closed_write == 1 && w.closed_read == 0);
        lends = w.lends; writes = w.writes; reads = w.reads;
        ipc_attempt(&reg, &id);
        assert(w.lends == lends && w.writes == writes && w.reads == reads);
    }
    puts("SYNTHETIC_BYTE_CLIENT_ONLY 25/25; no Windows IPC or controller");
    return 0;
}
