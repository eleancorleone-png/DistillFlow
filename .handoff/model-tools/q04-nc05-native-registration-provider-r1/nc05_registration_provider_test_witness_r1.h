#ifndef DF_NC05_REGISTRATION_PROVIDER_TEST_WITNESS_R1_H
#define DF_NC05_REGISTRATION_PROVIDER_TEST_WITNESS_R1_H
#ifndef DF_NC05_OFFLINE_SYNTHETIC_READ_PROVIDER_TEST_R1
#error Synthetic test has no production provider.
#endif
#include "nc05_trusted_registration_read_lease_r1.h"

BOOL df_nc05_synthetic_acquire_registration_lease_r1(
    const struct df_nc05_native_identity_r1 *,
    struct df_nc05_registration_read_lease_r1 *);
BOOL df_nc05_synthetic_confirm_registration_lease_r1(
    const struct df_nc05_registration_read_lease_r1 *,
    const struct df_nc05_native_identity_r1 *);
enum df_nc05_reg_review df_nc05_synthetic_review_held_registration_r1(
    HANDLE, const struct df_nc05_reg_original_pins_r1 *,
    const struct df_nc05_native_identity_r1 *);
BOOL df_nc05_test_read_registration_once_r1(
    volatile LONG *, const struct df_nc05_native_identity_r1 *,
    struct df_nc05_native_registration_r1 *);

#endif
