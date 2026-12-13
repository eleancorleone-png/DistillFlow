#ifndef DF_NC05_CONTROLLER_ENROLLMENT_R1_H
#define DF_NC05_CONTROLLER_ENROLLMENT_R1_H
#include "nc05_ipc_client_r1.h"

/* Verified, currently effective, protected PERSONAL-ONLY enrollment input.
 * Trusted source must independently authenticate its origin/role, protected
 * originals, the frozen controller image at this already-held process, host
 * epoch, the exact local endpoint contract, clean dedicated arm for this
 * attempt, and verified client rights excluding pipe-instance creation.
 * No caller data, process lookup by supplied PID, handle discovery, default
 * root, registry/env or advisory digest can provide this qualification.
 *
 * Lender does not own or close controller_process. Trusted input retains an
 * exclusive, noninheritable SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION
 * process reference for the entire candidate process life (no close/reuse).
 * Context has no bytes destined for pipe: only the #25 wire can transmit.
 * Enrollment is security-critical: static link intentionally fails unless
 * an independently qualified reality-backed provider is bound.
 */
struct df_nc05_controller_enrollment_r1 {
    struct df_nc05_native_registration_r1 binding;
    struct df_nc05_native_identity_r1 controller_identity;
    HANDLE controller_process;
    ULONGLONG deadline_tick_ms;
    BYTE enrollment_original_sha256[DF_NC05_DIGEST_BYTES];
};
BOOL df_nc05_trusted_borrow_controller_enrollment_r1(
    ULONGLONG deadline_tick_ms, struct df_nc05_controller_enrollment_r1 *out);
BOOL df_nc05_trusted_confirm_controller_enrollment_r1(
    const struct df_nc05_controller_enrollment_r1 *held,
    ULONGLONG deadline_tick_ms);
#endif
