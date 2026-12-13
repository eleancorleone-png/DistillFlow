#ifndef DF_NC05_IPC_CLIENT_BYTE_R2_H
#define DF_NC05_IPC_CLIENT_BYTE_R2_H
#include "nc05_native_fixed_port_r1.h"
#include "nc05_ipc_wire_r1.h"

/*
 * Static trusted transport port, intentionally not defined by this client.
 * Return TRUE only for one exclusive, already connected, authenticated local
 * controller channel bound to this exact current registration/identity,
 * protected release and expected controller process instance (PID + birth/
 * role/epoch from original sources). Report the corroborating kernel PID.
 * Never derive authority from PID, presence of a handle or matching pins.
 * Locality, authentication, immutable endpoint identity, overlapped creation,
 * initial BYTE READ mode, empty/undelivered one-request state and current provenance
 * require real trusted setup; caller handles, env/stdin/path are NOT sources.
 * Must honor the exclusive GetTickCount64 deadline or fail without sending.
 * Return a deadline in that same clock no later than the existing admission;
 * client additionally enforces the 2 s cap. Not a controller authorization.
 * Lender may neither use/reassign/close this loan during the client lifetime
 * nor reopen it after ambiguity. This client never closes the borrowed handle.
 * One candidate process / dedicated channel only, no DLL unload or pool reuse.
 * Production cannot link without this real implementation; no test fallback.
 */
struct df_nc05_ipc_channel_loan_r1 {
    HANDLE pipe;
    ULONG expected_server_pid;
    ULONGLONG deadline_tick_ms;
};
BOOL df_nc05_ipc_borrow_verified_controller_channel_r1(
    const struct df_nc05_native_registration_r1 *registered,
    const struct df_nc05_native_identity_r1 *observed,
    ULONGLONG latest_tick_ms,
    struct df_nc05_ipc_channel_loan_r1 *loan);

enum df_nc05_ipc_client_local_observation_r1 {
    DF_NC05_IPC_LOCAL_NO_SEND_HOLD_R1 = 0,
    DF_NC05_IPC_LOCAL_DELIVERY_UNKNOWN_HOLD_R1,
    DF_NC05_IPC_LOCAL_PEER_HOLD_R1,
    DF_NC05_IPC_LOCAL_ACK_CLUE_ONLY_R1
};
/* Ordinary-process diagnostic only; not protected, an authorization,
 * successful execution, a complete/unique response, terminal observation, or independence evidence. */
enum df_nc05_ipc_client_local_observation_r1 df_nc05_ipc_client_observation_r1(void);
#endif
