/* Fixed NC05 native IPC client. No open/connect by name, server, database,
 * crypto, OS effect or retry. Candidate source, NOT commissioned. */
#include "nc05_ipc_client_r1.h"
#include <string.h>

#ifdef DF_NC05_IPC_SYNTHETIC_TEST_R1
#include "nc05_ipc_client_test_witness_r1.h"
#else
#define ipc_borrow df_nc05_ipc_borrow_verified_controller_channel_r1
#define ipc_attempt df_nc05_native_attempt_frozen_fixture_once_r1
#define ipc_observation df_nc05_ipc_client_observation_r1
#define ipc_tick GetTickCount64
#define ipc_handle_flags GetHandleInformation
#define ipc_pipe_info GetNamedPipeInfo
#define ipc_pipe_state GetNamedPipeHandleStateW
#define ipc_server_pid GetNamedPipeServerProcessId
#define ipc_create_event CreateEventW
#define ipc_transact TransactNamedPipe
#define ipc_result GetOverlappedResultEx
#define ipc_cancel CancelIoEx
#define ipc_error GetLastError
#define ipc_close CloseHandle
#endif

_Static_assert(DF_NC05_DIGEST_BYTES == 32u, "ABI digest size");
_Static_assert(DF_NC05_IPC_PIN_SIZE_R1 == 32u, "wire pin size");
_Static_assert(DF_NC05_IPC_FIXTURE_OFF_R1 + DF_NC05_IPC_PIN_SIZE_R1 ==
               DF_NC05_IPC_REQUEST_SIZE_R1, "request size");

static volatile LONG attempted = 0, local_observation = 0;
/*
 * Exclusive single-request process lifetime storage. On unresolved I/O
 * keep event, OVERLAPPED and buffers intact until process exit.
 * Cancel is advisory, NOT proof of non-delivery or useful for a retry.
 */
static struct {
    OVERLAPPED io;
    DWORD transferred;
    BYTE request[DF_NC05_IPC_REQUEST_SIZE_R1];
    BYTE response[DF_NC05_IPC_RESPONSE_SIZE_R1];
} exchange;

static BOOL nonzero(const BYTE *pin)
{
    BYTE sum = 0;
    unsigned int i;
    for (i = 0; i < (unsigned int)DF_NC05_IPC_PIN_SIZE_R1; ++i)
        sum = (BYTE)(sum | pin[i]);
    return sum != 0;
}

static BOOL same_luid(LUID a, LUID b)
{
    return a.LowPart == b.LowPart && a.HighPart == b.HighPart;
}

static BOOL same_current_identity(const struct df_nc05_native_identity_r1 *a,
                                  const struct df_nc05_native_identity_r1 *b)
{
    return a->process_id != 0 && a->process_id == b->process_id &&
           a->session_id != 0 && a->session_id == b->session_id &&
           a->sid_size != 0 && a->sid_size == b->sid_size &&
           (size_t)a->sid_size <= sizeof(a->sid) &&
           (a->process_birth.dwLowDateTime != 0 || a->process_birth.dwHighDateTime != 0) &&
           a->process_birth.dwLowDateTime == b->process_birth.dwLowDateTime &&
           a->process_birth.dwHighDateTime == b->process_birth.dwHighDateTime &&
           same_luid(a->token_id, b->token_id) &&
           same_luid(a->authentication_id, b->authentication_id) &&
           same_luid(a->modified_id, b->modified_id) &&
           memcmp(a->sid, b->sid, (size_t)a->sid_size) == 0;
}

static BOOL encode(const struct df_nc05_native_registration_r1 *r)
{
    if (!nonzero(r->release) || !nonzero(r->attempt) || !nonzero(r->registration) ||
        !nonzero(r->prearmed_observer) || !nonzero(r->protected_fixture))
        return FALSE;
    memcpy(exchange.request, DF_NC05_IPC_REQUEST_MARK_R1,
           DF_NC05_IPC_MAGIC_SIZE_R1);
    memcpy(exchange.request + DF_NC05_IPC_RELEASE_OFF_R1, r->release,
           DF_NC05_IPC_PIN_SIZE_R1);
    memcpy(exchange.request + DF_NC05_IPC_ATTEMPT_OFF_R1, r->attempt,
           DF_NC05_IPC_PIN_SIZE_R1);
    memcpy(exchange.request + DF_NC05_IPC_REGISTRATION_OFF_R1, r->registration,
           DF_NC05_IPC_PIN_SIZE_R1);
    memcpy(exchange.request + DF_NC05_IPC_OBSERVER_OFF_R1, r->prearmed_observer,
           DF_NC05_IPC_PIN_SIZE_R1);
    memcpy(exchange.request + DF_NC05_IPC_FIXTURE_OFF_R1, r->protected_fixture,
           DF_NC05_IPC_PIN_SIZE_R1);
    return TRUE;
}

/* Corroboration only. The trusted lending port must prove locality, genuine
 * live peer (not merely PID), and the creation/overlapped/ownership facts. */
static BOOL corroborate(const struct df_nc05_ipc_channel_loan_r1 *loan)
{
    DWORD mode = 0, handle_flags = 0, pipe_flags = 0;
    ULONG observed_pid = 0;
    return loan->pipe != NULL && loan->pipe != INVALID_HANDLE_VALUE &&
           loan->expected_server_pid != 0 &&
           ipc_handle_flags(loan->pipe, &handle_flags) &&
           (handle_flags & HANDLE_FLAG_INHERIT) == 0 &&
           ipc_pipe_info(loan->pipe, &pipe_flags, NULL, NULL, NULL) &&
           (pipe_flags & PIPE_TYPE_MESSAGE) != 0 &&
           (pipe_flags & PIPE_SERVER_END) == 0 &&
           ipc_pipe_state(loan->pipe, &mode, NULL, NULL, NULL, NULL, 0) &&
           (mode & PIPE_READMODE_MESSAGE) != 0 &&
           (mode & PIPE_NOWAIT) == 0 &&
           ipc_server_pid(loan->pipe, &observed_pid) &&
           observed_pid == loan->expected_server_pid;
}

static void note(enum df_nc05_ipc_client_local_observation_r1 status)
{
    (void)InterlockedExchange(&local_observation, (LONG)status);
}

enum df_nc05_ipc_client_local_observation_r1 ipc_observation(void)
{
    return (enum df_nc05_ipc_client_local_observation_r1)
        InterlockedCompareExchange(&local_observation, 0, 0);
}

void ipc_attempt(const struct df_nc05_native_registration_r1 *registered,
                 const struct df_nc05_native_identity_r1 *observed)
{
    struct df_nc05_ipc_channel_loan_r1 loan = {0};
    ULONGLONG started, deadline, now;
    BOOL completed;
    if (InterlockedCompareExchange(&attempted, 1, 0) != 0) return;
    started = ipc_tick();
    if (started > (ULONGLONG)-1 - (ULONGLONG)DF_NC05_IPC_LOCAL_BUDGET_MS_R1 ||
        registered == NULL || observed == NULL ||
        registered->abi != DF_NC05_NATIVE_ABI_R1 ||
        !same_current_identity(&registered->expected, observed) || !encode(registered)) return;
    deadline = started + (ULONGLONG)DF_NC05_IPC_LOCAL_BUDGET_MS_R1;
    if (!ipc_borrow(registered, observed, deadline, &loan) ||
        loan.deadline_tick_ms <= started || !corroborate(&loan)) return;
    if (loan.deadline_tick_ms < deadline) deadline = loan.deadline_tick_ms;
    exchange.io.hEvent = ipc_create_event(NULL, TRUE, FALSE, NULL);
    if (exchange.io.hEvent == NULL) return;
    now = ipc_tick();
    if (now < started || now >= deadline) {
        (void)ipc_close(exchange.io.hEvent);
        return;
    }

    note(DF_NC05_IPC_LOCAL_DELIVERY_UNKNOWN_HOLD_R1);
    completed = ipc_transact(loan.pipe, exchange.request,
                             (DWORD)sizeof(exchange.request), exchange.response,
                             (DWORD)sizeof(exchange.response), NULL, &exchange.io);
    if (!completed && ipc_error() != ERROR_IO_PENDING) {
        /* Includes ERROR_MORE_DATA. No draining or follow-up receive. */
        (void)ipc_close(exchange.io.hEvent);
        return;
    }
    now = ipc_tick();
    if (now < started || now >= deadline ||
        !ipc_result(loan.pipe, &exchange.io, &exchange.transferred,
                    completed ? 0 : (DWORD)(deadline - now), FALSE)) {
        if (!completed) {
            (void)ipc_cancel(loan.pipe, &exchange.io);
        } else {
            (void)ipc_close(exchange.io.hEvent); /* I/O itself already complete. */
        }
        return;
    }

    now = ipc_tick();
    if (!ipc_close(exchange.io.hEvent) || now < started || now >= deadline ||
        exchange.transferred != (DWORD)sizeof(exchange.response)) return;
    if (memcmp(exchange.response, DF_NC05_IPC_HOLD_MARK_R1,
               DF_NC05_IPC_RESPONSE_SIZE_R1) == 0) {
        note(DF_NC05_IPC_LOCAL_PEER_HOLD_R1);
    } else if (memcmp(exchange.response, DF_NC05_IPC_ACK_MARK_R1,
                      DF_NC05_IPC_RESPONSE_SIZE_R1) == 0) {
        note(DF_NC05_IPC_LOCAL_ACK_CLUE_ONLY_R1);
    }
}

#ifdef DF_NC05_IPC_SYNTHETIC_TEST_R1
/* Fixtures are process-local; reset only AFTER stub I/O is known finished.
 * Neither this symbol nor synthetic counterpart names exist in release mode. */
void df_nc05_ipc_witness_reset_r1(void)
{
    attempted = 0;
    local_observation = 0;
    memset(&exchange, 0, sizeof(exchange));
}
#endif
