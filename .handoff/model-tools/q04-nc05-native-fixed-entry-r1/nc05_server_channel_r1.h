#ifndef DF_NC05_SERVER_CHANNEL_R1_H
#define DF_NC05_SERVER_CHANNEL_R1_H
#include "nc05_controller_rx_r1.h"

/* Private static link in ONE dedicated controller process; no DLL unload,
 * pooling, callbacks, command line, environment input or second request.
 * Return is not evidence of connection, receipt, execution or cleanup. */
void df_nc05_server_handshake_once_r1(void);

/* Protected enrollment provider; no definition or fallback here. At begin,
 * independently verify the held signed registration, distinct controller
 * and dedicated non-admin executor account, approved exact binary closure,
 * host/epoch/attempt, observer and protected fixture. Bind the existing
 * controller and executor processes, token rights, no impersonation or
 * handle delegation, admission deadline and this fixed local channel.
 * Reject missing/ambiguous inputs. Lend ONLY an already held live executor
 * process (query-limited + synchronize; no token, ledger or key transfer).
 * No lookup by supplied PID. No side effects or authorization consumption.
 * Inputs/output immutable for duration. Honor the limit, shorten if needed. */
struct df_nc05_server_pin_r1 {
    struct df_nc05_native_registration_r1 original;
    DWORD controller_sid_size;
    BYTE controller_sid[SECURITY_MAX_SID_SIZE];
    HANDLE executor;
    ULONGLONG deadline;
};
BOOL df_nc05_server_begin_r1(ULONGLONG limit, struct df_nc05_server_pin_r1 *pin);
/* Reauthenticate held inputs and roles against the same live process pair.
 * When connected != NULL require independently verified client endpoint and
 * continued exclusive connection/handle custody (not inferred from PID).
 * Never inspect inbound payload, consume authority or use client claims. */
BOOL df_nc05_server_still_current_r1(
    const struct df_nc05_server_pin_r1 *pin, HANDLE connected, ULONGLONG limit);
/* End borrow after success at begin. Quarantine means retain all resources
 * (including held process) through dedicated process lifetime; no reuse or
 * module unload. Provider must independently record any cleanup uncertainty. */
void df_nc05_server_end_r1(BOOL quarantine);
#endif
