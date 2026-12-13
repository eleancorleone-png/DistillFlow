#ifndef DF_NC05_AT_USE_R1_H
#define DF_NC05_AT_USE_R1_H
#include "nc05_native_fixed_port_r1.h"
#include <stdint.h>
#include <stddef.h>
#include <sqlite3.h>

/* Static, private controller linkage only. No test fallback. A controller
 * must own the entire call, including revocation and effect serialization;
 * never give the executor direct access to the issuer database or keys.
 * All real ports below remain uncommissioned. No pointers cross a wire. */
struct df_nc05_use_session_r1 {
    sqlite3 *ledger; /* existing #17 store, exclusive connection, no hooks */
    BYTE binding[32]; /* exact nc05_consume._binding of independently verified Pins */
    int64_t generation, not_before, expires;
};

/* Enter only from a durable outer admission that forbids ambiguous redelivery.
 * Independently authenticate the held signed originals, current registration
 * (including real roles, actual identity and all R1 fields), profile/schedule,
 * OS confinement, prearming, lease and protected #17 ledger identity.
 * Do not issue anything or initialize a database. A failed enter has no lease. */
BOOL df_nc05_control_enter_r1(const struct df_nc05_native_registration_r1 *,
    const struct df_nc05_native_identity_r1 *, struct df_nc05_use_session_r1 *);
/* Recheck live controller-owned state and all of the above under guard.
 * Return a fresh tick in the session clock domain; zero means unavailable. */
int64_t df_nc05_control_current_r1(const struct df_nc05_use_session_r1 *);
/* The only allowed effect. Must revalidate at the actual effect point,
 * including clock, one-shot state, revocation, trusted controller ownership,
 * and exact frozen fixture scope. No deferred dispatch, parameterized target,
 * retries or callbacks. Independent custody records the outcome separately. */
void df_nc05_control_fixed_fixture_only_r1(void);
/* Never restore authority. Quarantine uncertain sessions and close connection. */
void df_nc05_control_leave_r1(void);
/* Static qualified SHA-256 over exactly the supplied #17 receipt preimage. */
BOOL df_nc05_control_hash_r1(const BYTE *, size_t, BYTE out[32]);
#endif
