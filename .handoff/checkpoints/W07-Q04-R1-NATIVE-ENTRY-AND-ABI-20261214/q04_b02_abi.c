#if !defined(_M_X64) || defined(DF_NC05_IPC_LENDER_TEST_R1) || defined(DF_NC05_OFFLINE_SYNTHETIC_READ_PROVIDER_TEST_R1)
#error x64 production declarations required
#endif
#include <stddef.h>
#include "q04-nc05-ipc-byte-read-r2/nc05_controller_enrollment_byte_r2.h"
#include "q04-nc05-native-registration-provider-r1/nc05_trusted_registration_read_lease_r1.h"
#include "q04-nc05-held-registration-review-r1/nc05_held_registration_review_r1.c"
typedef struct df_nc05_controller_enrollment_byte_r2 B02E;
typedef struct df_nc05_native_identity_r1 B02I;
typedef struct df_nc05_registration_read_lease_r1 B02L;
#define B02_TYPE(s,t) _Static_assert(_Generic(&(s),t:1,default:0),#s)
B02_TYPE(df_nc05_trusted_borrow_controller_enrollment_byte_r2,BOOL (__cdecl *)(ULONGLONG,B02E*));
B02_TYPE(df_nc05_trusted_confirm_controller_enrollment_byte_r2,BOOL (__cdecl *)(const B02E*,ULONGLONG));
B02_TYPE(df_nc05_custody_acquire_authenticated_registration_read_lease_r1,BOOL (__cdecl *)(const B02I*,B02L*));
B02_TYPE(df_nc05_custody_confirm_current_registration_read_lease_r1,BOOL (__cdecl *)(const B02L*,const B02I*));
B02_TYPE(df_nc05_qualified_registrar_ed25519_root_r1,const BYTE (*)[32]);
_Static_assert(sizeof(B02I)==112 && sizeof(B02E)==544 && offsetof(B02E,controller_process)==488,"enrollment layout");
_Static_assert(sizeof(B02L)==472 && offsetof(B02L,pins)==16 && offsetof(B02L,current_custody_receipt_sha256)==440,"lease layout");
_Static_assert(sizeof(df_nc05_qualified_registrar_ed25519_root_r1)==32,"root width");
