#ifndef DF_Q04_CUSTODY_R24_H
#define DF_Q04_CUSTODY_R24_H
#include "nc05_trusted_registration_read_lease_r1.h"

/* Static private consumer ABI. The broker retains one exclusive synchronous
   file description through rejection/retirement; no opening by name or
   import of numeric wire handles. Sign only after current, independently
   authorized custody, prearming and revocation checks, with live ownership,
   no rollback, and at-use rights for this exact executor. NO approval of an
   operation, enrollment, historical disposition or application outcome. */
struct q04_policy_r24 {
    BYTE custody_public_key[32], release[32], approved_wire[32];
    DWORD max_age_ms; /* independently fixed for both phases in this build */
};
extern const struct q04_policy_r24 df_q04_release_policy_r24;
extern const BYTE df_nc05_qualified_registrar_ed25519_root_r1[32];
struct q04_response_r24 {
    struct df_nc05_registration_read_lease_r1 lease;
    BYTE signature[64];
};
/* Private qualified bridge provides original with independent signed live
   assertion. No signer implementation, key lookup, effect or on-disk
   authority is implied. The two release inputs intentionally remain
   unresolved unless supplied by the independently qualified build. */
BOOL df_q04_broker_current_custody_r24(
    DWORD phase, const BYTE nonce[32], const struct df_nc05_native_identity_r1 *observed,
    struct q04_response_r24 *out);
enum { Q04_ACQUIRE_R24 = 1, Q04_CONFIRM_R24 = 2, Q04_ASSERTION_R24 = 512 };
/* Canonical little-endian assertion. Never serialize native structures. */
BOOL df_q04_assertion_r24(DWORD phase, const BYTE nonce[32],
    const struct df_nc05_registration_read_lease_r1 *lease, BYTE out[Q04_ASSERTION_R24]);
#endif
