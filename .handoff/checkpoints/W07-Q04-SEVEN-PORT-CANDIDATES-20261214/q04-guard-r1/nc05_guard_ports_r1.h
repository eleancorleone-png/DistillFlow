#ifndef DF_NC05_GUARD_PORTS_R1_H
#define DF_NC05_GUARD_PORTS_R1_H
#include "nc05_at_use_r1.h"

/* Unresolved private static link, never supplied by executor or packet.
   Dedicated one-call process. Independent outer owner keeps an exclusive
   nontransferable process/thread incarnation, authenticated generation and
   durable lineage reservation, bound to THIS invocation through retirement.
   No redelivery on uncertain commits. No ABI pointer crosses a wire.
   All callbacks synchronous, non-reentrant, no borrowed input mutation.

   Acquire only from pre-existing durable protected admission, never from
   ACK. Independently authenticate originals, roles and effective identity,
   fixed release/observer/fixture, live host scope, confinement, current
   revocation, signed grant and clock; fill canonical #17 binding, exclusive
   existing no-hook connection, independently verified expected registration
   and opaque slot ID. No provisioning. FALSE: NO lease, even on uncertainty.
   TRUE: owner tracks the exact slot until rejected or retired. */
struct df_nc05_guard_proof_r1 {
    struct df_nc05_native_registration_r1 original;
    struct df_nc05_use_session_r1 session;
    BYTE ticket[32];
};
BOOL df_nc05_protected_acquire_slot_r1(struct df_nc05_guard_proof_r1 *out);
/* On bad output after acquire TRUE: owner must detach the whole outstanding
   allocation including any connection. Uncertain => quarantine externally,
   never restore eligibility. This does not trust the rejected ticket. */
void df_nc05_protected_reject_slot_r1(void);
/* Independently recheck the entire pinned state above against current live
   originals under the same guard, including thread ownership, complete
   history, lease and expiry. Return exclusive-domain tick or 0. May NOT
   alter session or transact on its ledger. */
int64_t df_nc05_protected_recheck_slot_r1(const BYTE ticket[32],
    const struct df_nc05_native_registration_r1 *reg,
    const struct df_nc05_use_session_r1 *session);
#endif
