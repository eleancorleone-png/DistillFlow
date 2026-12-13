/* Concrete PR #16 read-registration ABI adapter, source-only until the
   exact custody bridge and qualified release-bound Ed25519 root are linked.
   PR #18 remains a candidate matcher, not authority: success also needs
   authenticated lease admission and a separate current confirmation.
   No process creation, native authorization consumption, opening by path,
   key input, SCM, file write, inherited-stdio trust or alternate provider. */
#include "nc05_trusted_registration_read_lease_r1.h"
#include <stddef.h>
#include <string.h>

#if defined(DF_NC05_OFFLINE_SYNTHETIC_READ_PROVIDER_TEST_R1)
#include "nc05_registration_provider_test_witness_r1.h"
#define ACQUIRE df_nc05_synthetic_acquire_registration_lease_r1
#define CONFIRM df_nc05_synthetic_confirm_registration_lease_r1
#define READ_HELD df_nc05_synthetic_review_held_registration_r1
#else
#define ACQUIRE df_nc05_custody_acquire_authenticated_registration_read_lease_r1
#define CONFIRM df_nc05_custody_confirm_current_registration_read_lease_r1
#define READ_HELD df_nc05_review_held_registration_candidate_r1
#endif

static const BYTE fixed_profile[32] = {
    0xd0,0x10,0x0c,0xed,0xfe,0x80,0x6f,0x81,0xc4,0xb5,0xf3,0xc9,0x83,0xdc,0x99,0x64,
    0x96,0x1f,0x65,0x5e,0x72,0x58,0x38,0x6e,0x39,0x7a,0x6b,0x05,0x2a,0xd1,0xb9,0x78
};
static const BYTE fixed_schedule[32] = {
    0x71,0x94,0xfb,0x95,0x1e,0x4f,0xf7,0x67,0x04,0xb9,0xf0,0x8d,0xa4,0x8e,0x6e,0x38,
    0x98,0x17,0xa7,0x3b,0xfd,0xd6,0x1d,0xba,0x22,0xbd,0x2a,0x5d,0x8e,0x88,0xfc,0x83
};

static BOOL any_byte(const BYTE *p, size_t bytes)
{
    size_t i;
    for (i = 0; i < bytes; ++i) {
        if (p[i] != 0) return TRUE;
    }
    return FALSE;
}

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

static BOOL coherent(const struct df_nc05_registration_read_lease_r1 *f,
                     const struct df_nc05_native_identity_r1 *observed)
{
    const struct df_nc05_reg_original_pins_r1 *p = &f->pins;
    return f->abi == DF_NC05_NATIVE_ABI_R1 &&
           f->borrowed_original != NULL && f->borrowed_original != INVALID_HANDLE_VALUE &&
           identity_match(observed, &p->executor) &&
           p->object.VolumeSerialNumber != 0 &&
           any_byte(p->object.FileId.Identifier, sizeof(p->object.FileId.Identifier)) &&
           any_byte(f->approved_wire_contract_sha256, 32u) &&
           any_byte(f->current_custody_receipt_sha256, 32u) &&
           any_byte(p->exact_signed_original, 32u) &&
           any_byte(p->release, 32u) && any_byte(p->host_epoch, 32u) &&
           any_byte(p->attempt, 32u) && any_byte(p->registration_generation, 32u) &&
           any_byte(p->prearmed_observer, 32u) && any_byte(p->protected_fixture, 32u) &&
           any_byte(p->effective_rights, 32u);
}

static BOOL read_once(volatile LONG *started,
                      const struct df_nc05_native_identity_r1 *observed,
                      struct df_nc05_native_registration_r1 *out)
{
    struct df_nc05_registration_read_lease_r1 lease;
    struct df_nc05_native_registration_r1 prepared;

    if (out == NULL) return FALSE;
    memset(out, 0, sizeof(*out));
    if (observed == NULL || InterlockedCompareExchange(started, 1, 0) != 0)
        return FALSE;
    memset(&lease, 0, sizeof(lease));

    /* Nonzero context pins add shape checks, not a source of trust.
       The exact independent bridge is mandatory before the held read. */
    if (!ACQUIRE(observed, &lease) || !coherent(&lease, observed))
        return FALSE;
    if (READ_HELD(lease.borrowed_original, &lease.pins, observed) !=
        DF_NC05_REG_HOLD_MATCHED_CANDIDATE_ONLY)
        return FALSE;
    if (!CONFIRM(&lease, observed))
        return FALSE;

    memset(&prepared, 0, sizeof(prepared));
    prepared.abi = DF_NC05_NATIVE_ABI_R1;
    prepared.expected = lease.pins.executor;
    memcpy(prepared.profile, fixed_profile, sizeof(prepared.profile));
    memcpy(prepared.schedule, fixed_schedule, sizeof(prepared.schedule));
    memcpy(prepared.release, lease.pins.release, sizeof(prepared.release));
    memcpy(prepared.host_epoch, lease.pins.host_epoch, sizeof(prepared.host_epoch));
    memcpy(prepared.attempt, lease.pins.attempt, sizeof(prepared.attempt));
    memcpy(prepared.registration, lease.pins.exact_signed_original, sizeof(prepared.registration));
    memcpy(prepared.prearmed_observer, lease.pins.prearmed_observer, sizeof(prepared.prearmed_observer));
    memcpy(prepared.protected_fixture, lease.pins.protected_fixture, sizeof(prepared.protected_fixture));
    *out = prepared;
    return TRUE; /* Registration readback only, not an actuation permit. */
}

#if defined(DF_NC05_OFFLINE_SYNTHETIC_READ_PROVIDER_TEST_R1)
BOOL df_nc05_test_read_registration_once_r1(
    volatile LONG *synthetic_latch, const struct df_nc05_native_identity_r1 *observed,
    struct df_nc05_native_registration_r1 *registered)
{
    return read_once(synthetic_latch, observed, registered);
}
#else
BOOL df_nc05_native_read_registration_r1(
    const struct df_nc05_native_identity_r1 *observed,
    struct df_nc05_native_registration_r1 *registered)
{
    static volatile LONG started = 0;
    return read_once(&started, observed, registered);
}
#endif
