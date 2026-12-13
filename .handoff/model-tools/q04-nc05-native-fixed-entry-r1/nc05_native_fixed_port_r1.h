#ifndef DF_NC05_NATIVE_FIXED_PORT_R1_H
#define DF_NC05_NATIVE_FIXED_PORT_R1_H

#include <windows.h>

/*
 * NC05-only private build contract. No provider implementation, optional
 * weak symbol, runtime lookup or fallback exists in this revision.
 * The release must link exact independently qualified implementations and
 * pin the resulting image/dependency closure before any real use.
 */
enum { DF_NC05_NATIVE_ABI_R1 = 1, DF_NC05_DIGEST_BYTES = 32 };

struct df_nc05_native_identity_r1 {
    DWORD process_id, session_id, sid_size;
    LUID token_id, authentication_id, modified_id;
    FILETIME process_birth;
    BYTE sid[SECURITY_MAX_SID_SIZE];
};

struct df_nc05_native_registration_r1 {
    DWORD abi;
    struct df_nc05_native_identity_r1 expected;
    BYTE profile[DF_NC05_DIGEST_BYTES], schedule[DF_NC05_DIGEST_BYTES];
    BYTE release[DF_NC05_DIGEST_BYTES], host_epoch[DF_NC05_DIGEST_BYTES];
    BYTE attempt[DF_NC05_DIGEST_BYTES], registration[DF_NC05_DIGEST_BYTES];
    BYTE prearmed_observer[DF_NC05_DIGEST_BYTES], protected_fixture[DF_NC05_DIGEST_BYTES];
};

/* Read only. Authenticate protected originals for this live process:
 * local enrollment, source/release, boot/attempt, protected fixture,
 * independent prearmed observer, and actual token / scoped rights.
 * No account provisioning, consumption, start, cleanup, or re-enrollment.
 */
BOOL df_nc05_native_read_registration_r1(
    const struct df_nc05_native_identity_r1 *observed,
    struct df_nc05_native_registration_r1 *registered);

/*
 * No arbitrary operation, argv, path, external handle or callback parameter.
 * Implement only the frozen no-compiler NC05 fixture. At actual use,
 * independently recheck effective current authorization, exact identity,
 * revocation, deadline, fixture, and observer. Atomically fence one attempt
 * before any effect and record uncertain results without retry. Do not
 * split validation from the effect across an unprotected caller path.
 * Lifecycle / terminal / cleanup evidence is a separate original readback.
 * Call return and program exit are never evidence of this.
 */
void df_nc05_native_attempt_frozen_fixture_once_r1(
    const struct df_nc05_native_registration_r1 *registered,
    const struct df_nc05_native_identity_r1 *observed);

#endif
