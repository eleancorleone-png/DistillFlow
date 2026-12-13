/* The synthetic witness contradicts nothing about the genuine registrar.
   No Windows file, process, credentials, root, registration, IO or effect.
   The harness only links to explicit test-named provider symbols. */
#include "nc05_registration_provider_test_witness_r1.h"
#include <assert.h>
#include <stddef.h>
#include <string.h>

enum mode { EXACT, NO_SOURCE, WRONG_IDENTITY, NO_CONTRACT,
            WRONG_ATTEMPT, BAD_HELD_READ, NO_CURRENT_CONFIRMATION };
static enum mode condition;
static BYTE object_label;
static unsigned step;

BOOL df_nc05_synthetic_acquire_registration_lease_r1(
    const struct df_nc05_native_identity_r1 *actual,
    struct df_nc05_registration_read_lease_r1 *lease)
{
    assert(step == 0u);
    step = 1u;
    if (condition == NO_SOURCE) return FALSE;
    lease->abi = DF_NC05_NATIVE_ABI_R1;
    lease->borrowed_original = (HANDLE)&object_label;
    lease->pins.object.VolumeSerialNumber = 1;
    lease->pins.object.FileId.Identifier[0] = (BYTE)1u;
    lease->pins.executor = *actual;
    if (condition == WRONG_IDENTITY) lease->pins.executor.token_id.LowPart++;
    lease->approved_wire_contract_sha256[0] = condition == NO_CONTRACT ? (BYTE)0u : (BYTE)1u;
    lease->current_custody_receipt_sha256[0] = (BYTE)2u;
    lease->pins.exact_signed_original[0] = (BYTE)3u;
    lease->pins.release[0] = (BYTE)4u;
    lease->pins.host_epoch[0] = (BYTE)5u;
    lease->pins.attempt[0] = condition == WRONG_ATTEMPT ? (BYTE)9u : (BYTE)6u;
    lease->pins.registration_generation[0] = (BYTE)7u;
    lease->pins.prearmed_observer[0] = (BYTE)8u;
    lease->pins.protected_fixture[0] = (BYTE)9u;
    lease->pins.effective_rights[0] = (BYTE)10u;
    return TRUE;
}

enum df_nc05_reg_review df_nc05_synthetic_review_held_registration_r1(
    HANDLE object, const struct df_nc05_reg_original_pins_r1 *pins,
    const struct df_nc05_native_identity_r1 *actual)
{
    assert(step == 1u && object == (HANDLE)&object_label);
    assert(actual->process_id == pins->executor.process_id);
    step = 2u;
    if (condition == BAD_HELD_READ) return DF_NC05_REG_HOLD_SIGNATURE;
    if (pins->attempt[0] != (BYTE)6u) return DF_NC05_REG_HOLD_CONTEXT;
    return DF_NC05_REG_HOLD_MATCHED_CANDIDATE_ONLY;
}

BOOL df_nc05_synthetic_confirm_registration_lease_r1(
    const struct df_nc05_registration_read_lease_r1 *lease,
    const struct df_nc05_native_identity_r1 *actual)
{
    assert(step == 2u && lease->borrowed_original == (HANDLE)&object_label);
    assert(actual->process_birth.dwLowDateTime == lease->pins.executor.process_birth.dwLowDateTime);
    step = 3u;
    return condition != NO_CURRENT_CONFIRMATION;
}

static BOOL is_zero(const void *p, size_t bytes)
{
    const BYTE *start = (const BYTE *)p;
    size_t i;
    for (i = 0; i < bytes; ++i) if (start[i] != 0) return FALSE;
    return TRUE;
}

int main(void)
{
    static const enum mode scenarios[] = {
        EXACT, NO_SOURCE, WRONG_IDENTITY, NO_CONTRACT, WRONG_ATTEMPT,
        BAD_HELD_READ, NO_CURRENT_CONFIRMATION
    };
    static const unsigned reached[] = { 3u, 1u, 1u, 1u, 2u, 2u, 3u };
    struct df_nc05_native_identity_r1 actual;
    struct df_nc05_native_registration_r1 out;
    size_t i;

    memset(&actual, 0, sizeof(actual));
    actual.process_id = 1u;
    actual.session_id = 2u;
    actual.sid_size = 8u; /* Opaque label, not a real SID; no OS tests. */
    actual.sid[0] = (BYTE)1u;
    actual.token_id.LowPart = 3u;
    actual.process_birth.dwLowDateTime = 4u;
    for (i = 0; i < sizeof(scenarios) / sizeof(scenarios[0]); ++i) {
        volatile LONG fixture_latch = 0;
        condition = scenarios[i];
        step = 0u;
        memset(&out, 0xFF, sizeof(out));
        assert((df_nc05_test_read_registration_once_r1(&fixture_latch, &actual, &out) != 0)
               == (condition == EXACT));
        assert(step == reached[i]);
        if (condition == EXACT) {
            assert(out.abi == DF_NC05_NATIVE_ABI_R1);
            assert(out.expected.token_id.LowPart == actual.token_id.LowPart);
            assert(out.profile[0] == 0xd0u && out.schedule[0] == 0x71u);
            assert(out.registration[0] == 3u && out.release[0] == 4u && out.host_epoch[0] == 5u);
            assert(out.attempt[0] == 6u && out.prearmed_observer[0] == 8u &&
                   out.protected_fixture[0] == 9u);
        } else {
            assert(is_zero(&out, sizeof(out)));
        }
        assert(!df_nc05_test_read_registration_once_r1(&fixture_latch, &actual, &out));
        assert(step == reached[i] && is_zero(&out, sizeof(out)));
    }
    return 0;
}
