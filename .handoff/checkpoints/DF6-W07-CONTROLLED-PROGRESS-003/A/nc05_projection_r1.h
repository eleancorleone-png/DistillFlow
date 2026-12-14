#ifndef DF_NC05_PROJECTION_R1_H
#define DF_NC05_PROJECTION_R1_H
#include "nc05_at_use_r1.h"
#include <string.h>

/* Eight fields shared by the native registration and #17 typed projection.
 * Compares data, never authenticates it. No identity, effective rights, clock,
 * ledger, grant or authority is inferred here. Never hash structure padding. */
static inline int nc05_prefix_equal_r1(
    const struct df_nc05_native_registration_r1 *r,
    uint32_t abi, const BYTE *const fields[8])
{
    if (!r || !fields || abi != DF_NC05_NATIVE_ABI_R1 || r->abi != abi) return 0;
    const BYTE *registered[] = { r->profile, r->schedule, r->release, r->host_epoch,
        r->attempt, r->registration, r->prearmed_observer, r->protected_fixture };
    _Static_assert(sizeof(registered)/sizeof(*registered) == 8, "registration");
    _Static_assert(DF_NC05_DIGEST_BYTES == 32, "digest");
    for (size_t i = 0; i < 8; ++i)
        if (!fields[i] || memcmp(registered[i], fields[i], 32)) return 0;
    return 1;
}

/* Agreement alone is insufficient: require both frozen #17 constants.
 * Other six registration pins must be present; their provenance remains
 * an external dependency. This is not a check of session.binding. */
static inline int nc05_prefix_valid_r1(
    const struct df_nc05_native_registration_r1 *r,
    const struct df_nc05_use_session_r1 *s)
{
    static const BYTE profile[32] = {0xd0,0x10,0x0c,0xed,0xfe,0x80,0x6f,0x81,0xc4,0xb5,0xf3,0xc9,0x83,0xdc,0x99,0x64,0x96,0x1f,0x65,0x5e,0x72,0x58,0x38,0x6e,0x39,0x7a,0x6b,0x05,0x2a,0xd1,0xb9,0x78};
    static const BYTE schedule[32] = {0x71,0x94,0xfb,0x95,0x1e,0x4f,0xf7,0x67,0x04,0xb9,0xf0,0x8d,0xa4,0x8e,0x6e,0x38,0x98,0x17,0xa7,0x3b,0xfd,0xd6,0x1d,0xba,0x22,0xbd,0x2a,0x5d,0x8e,0x88,0xfc,0x83};
    static const BYTE zero[32] = {0};
    return r && s && r->abi == DF_NC05_NATIVE_ABI_R1 &&
        !memcmp(r->profile, profile, 32) && !memcmp(r->schedule, schedule, 32) &&
        memcmp(r->release, zero, 32) && memcmp(r->host_epoch, zero, 32) &&
        memcmp(r->attempt, zero, 32) && memcmp(r->registration, zero, 32) &&
        memcmp(r->prearmed_observer, zero, 32) && memcmp(r->protected_fixture, zero, 32) &&
        s->generation > 0 && s->generation < INT64_MAX &&
        s->not_before > 0 && s->expires > s->not_before;
}
#endif
