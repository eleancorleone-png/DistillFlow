#ifndef DF_NC05_DUAL_SUPERVISOR_R2_H
#define DF_NC05_DUAL_SUPERVISOR_R2_H
#include "nc05_dual_inert_stage_r2.h"

/* Private single-use Owner test process. No launch, credentials or authority
 * in this component. Call prepare BEFORE the already approved normal-login
 * launcher starts the two exact inert role images. Then pair once. Even GO
 * is not evidence of delivery, acceptance, effect, exit or cleanup. */
enum df_dual_stage_result_r2 {
    DF_DUAL_HOLD=0, DF_DUAL_PREPARED, DF_DUAL_GO_UNKNOWN, DF_DUAL_GO_SIGNALED
};
enum df_dual_stage_result_r2 df_dual_prepare_r2(void);
enum df_dual_stage_result_r2 df_dual_pair_once_r2(void);
/* After independent terminal checks only. No replay on failure. */
BOOL df_dual_retire_once_r2(void);

struct df_dual_roster_r2 {
    BYTE attempt[32], release[32], host_epoch[32], generation[32];
    BYTE challenge[2][32], sid[2][SECURITY_MAX_SID_SIZE];
    DWORD sid_size[2], session;
    ULONGLONG expires; /* exclusive admission end for both phases, GetTickCount64 */
};
struct df_dual_owned_r2 {
    HANDLE process; /* direct held process in supervisor, NOT a PID */
    HANDLE supervisor_ref; /* reduced query+sync value inside this worker */
    DWORD pid;
    FILETIME birth;
};
struct df_dual_loans_r2 {
    HANDLE primary_query; /* held authenticated token query in supervisor */
    HANDLE peer_process, peer_query; /* reduced peer values inside this worker */
};

/* Required protected static ports, no defaults. Scope: isolated test only,
 * server [0] / client [1]. Respect the deadlines; never start or retry.
 * 1: Verify current private Owner admission, fresh distinct challenges, host,
 * immutable exact role images, enrolled distinct ordinary local users. */
BOOL df_dual_roster_current_r2(ULONGLONG, struct df_dual_roster_r2 *);
/* 2: Verify only the exact two approved, directly held, inert process objects
 * and their role-local read-only references to this actual supervisor. */
BOOL df_dual_owned_pair_r2(const struct df_dual_roster_r2 *, ULONGLONG,
    struct df_dual_owned_r2 pair[2]);
/* 3: Resolve BOTH cooperative observations only under the existing launcher
 * custody. Verify actual primary-token association, rights, isolation and
 * role-specific immutable-handle lifetimes (including self_query) against
 * authoritative sources; never trust a client-supplied handle value itself.
 * Return only approved held query loans: process query-limited + SYNCHRONIZE,
 * primary TOKEN_QUERY. No PID opening, fallback or expanded access. */
BOOL df_dual_bind_held_pair_r2(const struct df_dual_roster_r2 *,
    const struct df_dual_owned_r2 pair[2], const struct df_dual_inert_offer_r2 offers[2],
    ULONGLONG, struct df_dual_loans_r2 loans[2]);
/* 4: Revalidate immutable enrollment, custody, current primary association
 * and freshness of all the above. Neither role may reassign borrowed handles.
 * Never allow duplicate delivery, stale generations or partial state. */
BOOL df_dual_custody_current_r2(const struct df_dual_roster_r2 *,
    const struct df_dual_owned_r2 pair[2], const struct df_dual_inert_offer_r2 offers[2],
    const struct df_dual_loans_r2 loans[2], ULONGLONG);
/* Required even after a partial launch. Confirm both exits or exact absence
 * and protected outcome custody. Launcher owns its loans through retirement. */
BOOL df_dual_exits_preserved_r2(const struct df_dual_roster_r2 *);
#endif
