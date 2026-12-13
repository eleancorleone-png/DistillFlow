#ifndef DF_NC05_CONTROLLER_RX_R1_H
#define DF_NC05_CONTROLLER_RX_R1_H
#include "nc05_native_fixed_port_r1.h"

/* Private controller process only; build for Windows 8+ (GetOverlappedResultEx).
 * No open/connect/listen, ledger, command, handle transfer or fixture call.
 * One initial comparison, not part of the NC05 execution or its 30 s budget.
 * Returning from this entry says nothing about delivery, action or terminal. */
void df_nc05_controller_receive_once_r1(void);

struct df_nc05_rx_r1 {
    HANDLE pipe;
    OVERLAPPED rd, wr;
    BYTE request[168], reply[8];
    ULONGLONG deadline; /* absolute GetTickCount64, existing grant, never extended */
};
enum df_nc05_rx_disposition_r1 {
    DF_RX_RETIRE, DF_RX_QUARANTINE_READ, DF_RX_QUARANTINE_WRITE
};

/* Required link-only controller ports. No implementation by default.
 * Acquisition is nonblocking, consumes NO authority, returns NULL unless
 * already legally connected and independently peer-validated. Claim a
 * unique never-reusable exclusive session. It must be a controller-owned
 * LOCAL ONLY (PIPE_REJECT_REMOTE_CLIENTS), duplex, FILE_FLAG_OVERLAPPED
 * server, no IOCP or competing operations, fresh zeroed OVERLAPPEDs with
 * separate unsignaled manual-reset events. Owner pins handles, buffers and
 * peer continuously including disconnect/reconnect exclusion. */
struct df_nc05_rx_r1 *df_nc05_rx_claim_connected_r1(ULONGLONG limit);

/* Bounded by limit. Validate ACTUAL peer and session against independently
 * authenticated, current held registration, release/role, epoch, scope,
 * observer and fixture originals. Consult no request bytes. Fail on missing
 * data or stale identity. Return one exact immutable registered snapshot,
 * with canonical SID and token fields. No signing or effects. */
BOOL df_nc05_rx_read_current_r1(HANDLE pipe, ULONGLONG limit,
                                struct df_nc05_native_registration_r1 *out);

/* Nonblocking handback, never reissue or reconnect. For QUARANTINE keep
 * session, pipe, events, OVERLAPPEDs and payloads live until the OWNER has
 * positively observed completion. CancelIoEx does NOT prove completion.
 * Owner alone disposes resources; never log or forward wire contents. */
void df_nc05_rx_retire_r1(struct df_nc05_rx_r1 *, enum df_nc05_rx_disposition_r1);
#endif
