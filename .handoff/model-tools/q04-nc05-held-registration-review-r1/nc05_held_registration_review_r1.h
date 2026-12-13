#ifndef DF_NC05_HELD_REGISTRATION_REVIEW_R1_H
#define DF_NC05_HELD_REGISTRATION_REVIEW_R1_H

#include "../q04-nc05-native-fixed-entry-r1/nc05_native_fixed_port_r1.h"

/* Prospective personal NC05 wire only; NOT the unresolved historical
   signing contract. No extension fields and no algorithm negotiation. */
enum { DF_NC05_REG_SIGNED = 416, DF_NC05_REG_SIGNATURE = 64,
       DF_NC05_REG_BYTES = DF_NC05_REG_SIGNED + DF_NC05_REG_SIGNATURE };

struct df_nc05_reg_original_pins_r1 {
    FILE_ID_INFO object;
    struct df_nc05_native_identity_r1 executor;
    BYTE exact_signed_original[32];
    BYTE release[32], host_epoch[32], attempt[32], registration_generation[32];
    BYTE prearmed_observer[32], protected_fixture[32], effective_rights[32];
};

enum df_nc05_reg_review {
    DF_NC05_REG_HOLD_ARGUMENT,
    DF_NC05_REG_HOLD_ORIGINAL,
    DF_NC05_REG_HOLD_CONTEXT,
    DF_NC05_REG_HOLD_DIGEST,
    DF_NC05_REG_HOLD_SIGNATURE,
    DF_NC05_REG_HOLD_MATCHED_CANDIDATE_ONLY
};

/* Caller is a separately qualified in-process custody bridge. It must
   supply its one existing, non-inheritable, exclusive synchronous read
   handle positioned at byte zero, and independent original pins. No user
   pointers, serialized handles, aliases or path fallback. Read advances
   this handle's position once; never retry or reuse it here. CNG verifies
   the independent digest, then the statically qualified Ed25519 provider
   verifies the full signed body; no public key is accepted as input.
   The new format, current authority, temporal proof and enabling policy
   are deliberately not accepted here, even on byte match. */
enum df_nc05_reg_review df_nc05_review_held_registration_candidate_r1(
    HANDLE borrowed_original,
    const struct df_nc05_reg_original_pins_r1 *pins,
    const struct df_nc05_native_identity_r1 *observed);

#endif
