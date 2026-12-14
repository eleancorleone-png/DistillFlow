#ifndef DF_Q04_OFFLINE_JOIN_R1_H
#define DF_Q04_OFFLINE_JOIN_R1_H
#if defined(_WIN32) || !defined(__linux__) || !defined(NC05_OFFLINE_TEST)
#error Offline Linux fixture only
#endif
#include "nc05_at_use_r1.h"

/* Named projection of nc05_consume.Pins; never hash the C structure. */
struct q04_pins_offline {
    uint32_t abi;
    BYTE profile[32], schedule[32], release[32], host_epoch[32];
    BYTE attempt[32], registration[32], prearmed_observer[32], protected_fixture[32];
    BYTE identity[32], issuer[32], executor[32], custodian[32], observer[32], grant_hash[32];
    int64_t generation, not_before, expires;
};
enum q04_comparison {
    Q04_NO_INPUT, Q04_REGISTRATION_DRIFT, Q04_TIMELINE_DRIFT,
    Q04_BAD_ENCODING, Q04_HASH_ERROR, Q04_BINDING_DRIFT, Q04_PROJECTED_BYTES_EQUAL
};
/* Only compares offline values. Does NOT inspect ledger, authenticate identity
 * or originals, determine time validity, validate roles, enroll or grant. */
enum q04_comparison q04_compare_offline(
    const struct q04_pins_offline *,
    const struct df_nc05_native_registration_r1 *,
    const struct df_nc05_use_session_r1 *);
#endif
