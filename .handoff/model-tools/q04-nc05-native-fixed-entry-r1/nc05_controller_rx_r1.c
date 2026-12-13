#include "nc05_controller_rx_r1.h"
#include <string.h>

typedef struct df_nc05_native_registration_r1 Registration;
typedef struct df_nc05_native_identity_r1 Identity;
typedef struct df_nc05_rx_r1 Session;

static DWORD remaining(ULONGLONG limit) {
    ULONGLONG now = GetTickCount64();
    return now < limit && limit - now <= 2000 ? (DWORD)(limit - now) : 0;
}

static BOOL valid_handle(HANDLE h) {
    return h != NULL && h != INVALID_HANDLE_VALUE;
}

static BOOL valid_server(const Session *s) {
    DWORD flags = 0, state = 0;
    return valid_handle(s->pipe) && valid_handle(s->rd.hEvent) &&
        valid_handle(s->wr.hEvent) && s->rd.hEvent != s->wr.hEvent &&
        s->rd.hEvent != s->pipe && s->wr.hEvent != s->pipe &&
        GetNamedPipeInfo(s->pipe, &flags, NULL, NULL, NULL) &&
        (flags & (PIPE_SERVER_END | PIPE_TYPE_MESSAGE)) ==
            (PIPE_SERVER_END | PIPE_TYPE_MESSAGE) &&
        GetNamedPipeHandleStateW(s->pipe, &state, NULL, NULL, NULL, NULL, 0) &&
        (state & (PIPE_READMODE_MESSAGE | PIPE_NOWAIT)) == PIPE_READMODE_MESSAGE;
}

static BOOL bound(const Registration *r) {
    static const BYTE zero[32] = {0};
    return r->abi == DF_NC05_NATIVE_ABI_R1 && r->expected.process_id &&
        r->expected.sid_size && r->expected.sid_size <= SECURITY_MAX_SID_SIZE &&
        memcmp(r->release, zero, 32) && memcmp(r->attempt, zero, 32) &&
        memcmp(r->registration, zero, 32) && memcmp(r->prearmed_observer, zero, 32) &&
        memcmp(r->protected_fixture, zero, 32) && memcmp(r->profile, zero, 32) &&
        memcmp(r->schedule, zero, 32) && memcmp(r->host_epoch, zero, 32);
}

static BOOL same(const Registration *a, const Registration *b) {
    const Identity *x = &a->expected, *y = &b->expected;
    return x->process_id == y->process_id && x->session_id == y->session_id &&
        x->sid_size == y->sid_size && !memcmp(x->sid, y->sid, x->sid_size) &&
        !memcmp(&x->token_id, &y->token_id, sizeof x->token_id) &&
        !memcmp(&x->authentication_id, &y->authentication_id, sizeof x->authentication_id) &&
        !memcmp(&x->modified_id, &y->modified_id, sizeof x->modified_id) &&
        !memcmp(&x->process_birth, &y->process_birth, sizeof x->process_birth) &&
        !memcmp(a->profile, b->profile, 32) && !memcmp(a->schedule, b->schedule, 32) &&
        !memcmp(a->host_epoch, b->host_epoch, 32) && !memcmp(a->release, b->release, 32) &&
        !memcmp(a->attempt, b->attempt, 32) && !memcmp(a->registration, b->registration, 32) &&
        !memcmp(a->prearmed_observer, b->prearmed_observer, 32) &&
        !memcmp(a->protected_fixture, b->protected_fixture, 32);
}

static BOOL matches(const BYTE *p, const Registration *r) {
    return !memcmp(p, "NC05REQ1", 8) && !memcmp(p+8, r->release, 32) &&
        !memcmp(p+40, r->attempt, 32) && !memcmp(p+72, r->registration, 32) &&
        !memcmp(p+104, r->prearmed_observer, 32) && !memcmp(p+136, r->protected_fixture, 32);
}

/* Message boundaries are mandatory. No loops, continuation reads, partial
 * writes, flushes, inferred completion or retries. Both inline and pending
 * operations take their final length from the same OVERLAPPED. */
static BOOL transfer(Session *s, BOOL writing, ULONGLONG limit,
                     enum df_nc05_rx_disposition_r1 *end) {
    OVERLAPPED *op = writing ? &s->wr : &s->rd;
    DWORD want = writing ? 8u : 168u, got = 0, budget;
    BOOL ok;
    if (!remaining(limit)) return FALSE;
    ok = writing ? WriteFile(s->pipe, s->reply, want, NULL, op)
                 : ReadFile(s->pipe, s->request, want, NULL, op);
    if (!ok && GetLastError() != ERROR_IO_PENDING) return FALSE;
    budget = remaining(limit);
    if (!GetOverlappedResultEx(s->pipe, op, &got, budget, FALSE)) {
        *end = writing ? DF_RX_QUARANTINE_WRITE : DF_RX_QUARANTINE_READ;
        (void)CancelIoEx(s->pipe, op);
        return FALSE;
    }
    return got == want && remaining(limit) != 0;
}

void df_nc05_controller_receive_once_r1(void) {
    ULONGLONG start = GetTickCount64(), limit = start + 2000u;
    enum df_nc05_rx_disposition_r1 end = DF_RX_RETIRE;
    Registration pre = {0}, post = {0};
    Session *s;
    if (limit <= start) return;
    s = df_nc05_rx_claim_connected_r1(limit);
    if (!s) return;
    if (s->deadline < limit) limit = s->deadline;
    if (remaining(limit) && valid_server(s) && remaining(limit) &&
        df_nc05_rx_read_current_r1(s->pipe, limit, &pre) == TRUE && bound(&pre) &&
        transfer(s, FALSE, limit, &end) &&
        df_nc05_rx_read_current_r1(s->pipe, limit, &post) == TRUE &&
        bound(&post) && same(&pre, &post)) {
        memcpy(s->reply, matches(s->request, &post) ? "NC05ACK1" : "NC05HLD1", 8);
        /* ACK is a transport hint only. Ignore even a successful write. */
        (void)transfer(s, TRUE, limit, &end);
    }
    df_nc05_rx_retire_r1(s, end);
}
