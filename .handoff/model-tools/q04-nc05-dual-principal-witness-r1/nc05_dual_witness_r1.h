#ifndef DF_NC05_DUAL_WITNESS_R1_H
#define DF_NC05_DUAL_WITNESS_R1_H
#include "nc05_native_fixed_port_r1.h"
#include "nc05_ipc_wire_r1.h"

/* Isolated test-only role. A protected start source MUST verifiably bind both
 * roles, same current lifecycle/freshness, distinct enrolled local non-admin
 * principals, release closure, proposed single-use attempt and pre-held
 * peer PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE / TOKEN_QUERY custody.
 * It provides an ordinary initial shared deadline. Before accepting true
 * readiness, it must verify the exact fixed new test endpoint for this
 * process pair and reject replays. No startup fixture, no fallback authority.
 * Role process may not pass command/handle/path arguments or prompt for creds.
 */
enum df_nc05_dual_role_r1 { DF_DUAL_SERVER = 1, DF_DUAL_CLIENT = 2 };
struct df_nc05_dual_witness_plan_r1 {
    struct df_nc05_native_identity_r1 controller, executor;
    BYTE release[32], attempt[32]; /* protected OOB pins, never transmitted */
    HANDLE held_peer_process, held_peer_primary_query;
    ULONGLONG deadline;
};
BOOL df_nc05_protected_dual_witness_begin_r1(enum df_nc05_dual_role_r1, ULONGLONG,
    struct df_nc05_dual_witness_plan_r1 *);
BOOL df_nc05_protected_dual_witness_confirm_r1(enum df_nc05_dual_role_r1,
    const struct df_nc05_dual_witness_plan_r1 *, HANDLE channel_or_null,
    BOOL listening_checkpoint);

/* Confirm validates that the held peer token is still this specific peer's
 * current primary token. Server with listening_checkpoint=TRUE records the
 * independently corroborated new listener; client with it first verifies
 * actual readiness for the same attempt before performing its sole open.
 * Confirmation is read-only with respect to authority; no Candidate/ledger.
 * Caller receives no credentials, only already-scoped evidence/handles.
 */
#endif
