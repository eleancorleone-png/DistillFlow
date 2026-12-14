#define ABI(n,r,...) _Static_assert(_Generic(&df_nc05_protected_##n##_r1,r (*)(__VA_ARGS__):1,default:0),#n)
#if defined(B01_GUARD) == defined(B01_SERVER)
#error Select one B01 unit
#elif defined(B01_GUARD)
#include "q04-guard-r1/nc05_guard_r1.c"
ABI(acquire_slot,BOOL,struct df_nc05_guard_proof_r1*);
ABI(reject_slot,void,void);
ABI(recheck_slot,int64_t,const BYTE*,const struct df_nc05_native_registration_r1*,const struct df_nc05_use_session_r1*);
ABI(nc05_only_at_use,BOOL,void);
ABI(retire_controller,BOOL,const BYTE*,BOOL,BOOL);
#else
#include "q04-life-ef6-r2/server_lifecycle.c"
ABI(server_snapshot,BOOL,HANDLE,ULONGLONG,struct df_nc05_server_pin_r1*);
ABI(server_retire,void,BOOL);
#endif
#undef ABI
