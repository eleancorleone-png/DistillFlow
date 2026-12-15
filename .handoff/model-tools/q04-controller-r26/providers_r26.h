/* R26 private provider integration surface. Force-include in x64 C11 TUs.
 * This header deliberately has NO definitions, keys, or runtime indirection.
 * Every contract in the included headers still applies. No shared TUs across
 * roles. Include the pinned nc05_guard_ports_r1.h + nc05_tail_r1.inc and
 * server_lifecycle.c contract text in the independent authority review.
 */
#ifndef DF_Q04_PROVIDERS_R26
#define DF_Q04_PROVIDERS_R26
#if !defined(_M_X64) || defined(__cplusplus) || \
    (defined(Q04_CONTROLLER_R26)+defined(Q04_EXECUTOR_R26)+defined(Q04_OBSERVER_R26))!=1
#error Require exactly one Q04 role and the pinned MSVC x64 C data model
#endif
#if defined(Q04_CONTROLLER_R26)
#include "protected_r16.h"
#include "nc05_server_channel_r1.h"
/* Reject and read-lease are declared in the pinned guard/protected headers.
 * Reject must detach the entire loan, retaining uncertainty externally.
 * Final at-use is atomic with the protected no-compiler fence; no retry.
 * Retirement consumes ownership, quarantining uncertainty, without replay.
 * Snapshot reauthenticates originals and held roles on each bounded call;
 * retire preserves loans to process exit and independently records doubt.
 * This is static private linkage only, never client-supplied capabilities.
 */
extern BOOL df_nc05_protected_nc05_only_at_use_r1(void);
extern BOOL df_nc05_protected_retire_controller_r1(
    const BYTE ticket[32], BOOL quarantine, BOOL ledger_closed);
extern BOOL df_nc05_protected_server_snapshot_r1(
    HANDLE endpoint, ULONGLONG limit, struct df_nc05_server_pin_r1 *out);
extern void df_nc05_protected_server_retire_r1(BOOL quarantine);
#elif defined(Q04_EXECUTOR_R26)
#include "enrollment_r25.h"
#else
#include "observer_r16.h"
#endif
_Static_assert(sizeof(HANDLE)==8 && sizeof(BOOL)==4, "x64 ABI");
#endif
