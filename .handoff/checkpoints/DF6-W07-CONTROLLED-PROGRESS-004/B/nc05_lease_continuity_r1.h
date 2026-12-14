#ifndef DF_NC05_LEASE_CONTINUITY_R1_H
#define DF_NC05_LEASE_CONTINUITY_R1_H
#include "nc05_trusted_registration_read_lease_r1.h"
#include <string.h>

static BOOL same_luid(const LUID *a, const LUID *b)
{
    return a->LowPart == b->LowPart && a->HighPart == b->HighPart;
}

static BOOL identity_match(const struct df_nc05_native_identity_r1 *a,
                           const struct df_nc05_native_identity_r1 *b)
{
    return a->process_id != 0 && a->process_id == b->process_id &&
           a->session_id != 0 && a->session_id == b->session_id &&
           a->sid_size >= 8u && a->sid_size <= (DWORD)sizeof(a->sid) &&
           a->sid_size == b->sid_size && memcmp(a->sid, b->sid, (size_t)a->sid_size) == 0 &&
           (a->process_birth.dwLowDateTime != 0 || a->process_birth.dwHighDateTime != 0) &&
           a->process_birth.dwLowDateTime == b->process_birth.dwLowDateTime &&
           a->process_birth.dwHighDateTime == b->process_birth.dwHighDateTime &&
           same_luid(&a->token_id, &b->token_id) &&
           same_luid(&a->authentication_id, &b->authentication_id) &&
           same_luid(&a->modified_id, &b->modified_id);
}

/* Borrowed, non-mutating values, after coherent admission only.
 * This does not check object liveness, endpoint ownership or freshness,
 * establish trust, detect an intervening change restored before comparison,
 * or permit concurrent writers. No structure padding enters the comparison. */
static inline BOOL nc05_same_lease_cut_r1(
    const struct df_nc05_registration_read_lease_r1 *a,
    const struct df_nc05_registration_read_lease_r1 *b,
    const struct df_nc05_native_identity_r1 *observed)
{
    if (!a || !b || !observed) return FALSE;
    const struct df_nc05_reg_original_pins_r1 *x = &a->pins, *y = &b->pins;
#define CUT_PIN(field) (!memcmp(x->field, y->field, sizeof x->field))
    return a->abi == DF_NC05_NATIVE_ABI_R1 && a->abi == b->abi &&
        a->borrowed_original == b->borrowed_original &&
        x->object.VolumeSerialNumber == y->object.VolumeSerialNumber &&
        !memcmp(x->object.FileId.Identifier, y->object.FileId.Identifier,
                sizeof x->object.FileId.Identifier) &&
        identity_match(&x->executor, &y->executor) && identity_match(&x->executor, observed) &&
        CUT_PIN(exact_signed_original) && CUT_PIN(release) && CUT_PIN(host_epoch) &&
        CUT_PIN(attempt) && CUT_PIN(registration_generation) && CUT_PIN(prearmed_observer) &&
        CUT_PIN(protected_fixture) && CUT_PIN(effective_rights) &&
        !memcmp(a->approved_wire_contract_sha256, b->approved_wire_contract_sha256, 32) &&
        !memcmp(a->current_custody_receipt_sha256, b->current_custody_receipt_sha256, 32);
#undef CUT_PIN
}
#endif
