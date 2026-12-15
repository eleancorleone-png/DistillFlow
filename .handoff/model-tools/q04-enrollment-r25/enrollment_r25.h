#ifndef DF_Q04_ENROLLMENT_R25_H
#define DF_Q04_ENROLLMENT_R25_H
#include "nc05_controller_enrollment_byte_r2.h"
#include "custody_r24.h"

/* Private x64 static link ONLY. Nothing here goes over the #25 pipe.
 * The broker must be independently qualified and hold both objects for
 * the process lifetime, authenticating the current primary-token relationship,
 * exact original, controller image, fixed endpoint and rights, verified
 * release, attempt and prearmed observation; recheck grant and revocation
 * independently on both calls. No lookup by PID, label or caller data.
 * The signature confirms that whole assertion for this challenge only.
 * Its scope hash names the same protected loan including the endpoint,
 * image, rights and continuity authority, not numbers naming OS handles.
 * A change of authenticated cut, ownership, ambiguity or rollback must deny.
 * Missing broker/qualified public key is a deliberate link failure.
 */
enum { Q04_BORROW_R25=1, Q04_CONFIRM_R25=2, Q04_MESSAGE_R25=648 };
extern const BYTE df_q04_controller_enrollment_public_key_r25[32];
struct q04_current_enrollment_r25 {
    struct df_nc05_controller_enrollment_byte_r2 loan;
    BYTE protected_scope[32];
    BYTE signature[64];
};
BOOL df_q04_broker_current_enrollment_r25(DWORD phase,const BYTE nonce[32],
    ULONGLONG deadline,struct q04_current_enrollment_r25 *reply);
BOOL df_q04_enrollment_message_r25(DWORD phase,const BYTE nonce[32],ULONGLONG deadline,
    const struct q04_current_enrollment_r25 *reply,BYTE message[Q04_MESSAGE_R25]);
#endif
