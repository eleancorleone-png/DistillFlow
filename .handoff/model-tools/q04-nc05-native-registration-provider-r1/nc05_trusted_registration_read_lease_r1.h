#ifndef DF_NC05_TRUSTED_REGISTRATION_READ_LEASE_R1_H
#define DF_NC05_TRUSTED_REGISTRATION_READ_LEASE_R1_H

#include "../q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.h"

/* Private static-link contract between the fixed entry and a separately
   qualified in-process custody bridge. No runtime selectors, file names,
   public-key parameters or externally callable handle-binding IPC. */
struct df_nc05_registration_read_lease_r1 {
    DWORD abi;
    HANDLE borrowed_original;
    struct df_nc05_reg_original_pins_r1 pins;
    BYTE approved_wire_contract_sha256[32];
    BYTE current_custody_receipt_sha256[32];
};

/* Must authenticate original current role, enrollment/observed native
   identity, protected source, release/attempt/generation, frozen wire
   approval and prearming from authoritative evidence. Supply exact pinned
   read-only file object and separate independent pins. Maintain exclusive
   synchronous read and stable private lease through confirmation. This
   symbol is deliberately not implemented by the candidate. */
BOOL df_nc05_custody_acquire_authenticated_registration_read_lease_r1(
    const struct df_nc05_native_identity_r1 *observed,
    struct df_nc05_registration_read_lease_r1 *lease);

/* Independently recheck that the exact lease and all bound authorities
   remain current (protected original, epoch, roles and observer) after
   the read, using authenticated freshness, not a boolean taken from the
   input bytes. Does not consume, enable, launch, clean, open or retry. */
BOOL df_nc05_custody_confirm_current_registration_read_lease_r1(
    const struct df_nc05_registration_read_lease_r1 *lease,
    const struct df_nc05_native_identity_r1 *observed);

#endif
