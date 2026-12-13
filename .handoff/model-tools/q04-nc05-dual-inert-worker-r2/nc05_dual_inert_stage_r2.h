#ifndef DF_NC05_DUAL_INERT_STAGE_R2_H
#define DF_NC05_DUAL_INERT_STAGE_R2_H
#include "nc05_dual_witness_r1.h"

#define DF_INERT_BOOT_MAX_MS_R2 45000u
/* Private x64 native layout: a supervisor must zero-initialize before copy.
 * No capability, credential, encryption key or production registration.
 * PID and raw handle values are private/test-local and never external logs. */
struct df_dual_inert_seed_r2 {
    BYTE challenge[32],tag[8]; /* tag = ASCII NC05INR2 */
    BYTE attempt[32],release[32],host_epoch[32],generation[32];
    DWORD role,role_pid,supervisor_pid,session,sid_size;
    FILETIME role_birth,supervisor_birth;
    BYTE role_sid[SECURITY_MAX_SID_SIZE],peer_sid[SECURITY_MAX_SID_SIZE];
    DWORD peer_sid_size;
    HANDLE supervisor_ref; /* exact query+sync handle value held in this role */
    ULONGLONG expires;
};
struct df_dual_inert_offer_r2 {
    BYTE challenge[32],attempt[32],release[32],host_epoch[32],generation[32];
    DWORD role;
    struct df_nc05_native_identity_r1 identity;
    HANDLE self_query; /* real self-opened TOKEN_QUERY, valid in worker only */
};

/* Compiled into each fixed no-argument role. Only self-token and local protected
 * object operations. One inert wait, one contribution, one Owner Go, no
 * production provider or transport while pending. Worker keeps its query
 * handle untouched through exit; supervisor can duplicate query-only via the
 * directly returned owned process handle under the approved test workflow. */
BOOL df_dual_inert_stage_wait_r2(enum df_nc05_dual_role_r1 role);
BOOL df_dual_inert_stage_matches_plan_r2(enum df_nc05_dual_role_r1 role,
    const struct df_nc05_dual_witness_plan_r1 *plan);
#endif
