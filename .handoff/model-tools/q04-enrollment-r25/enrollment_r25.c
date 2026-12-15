/* R25 private executor-side bindings for R2. No object discovery, token
 * opening, wire handles, dynamic trust selector, signing or operational
 * effect. R2 remains responsible for independent local process/token,
 * registered-cut and endpoint checks before sending anything. */
#include "enrollment_r25.h"
#include <bcrypt.h>
#include <sodium.h>
#include <string.h>

typedef struct df_nc05_native_identity_r1 identity;
typedef struct df_nc05_controller_enrollment_byte_r2 loan_t;
typedef struct q04_current_enrollment_r25 reply_t;
enum { CUT=60 };
_Static_assert(sizeof(DWORD)==4 && sizeof(ULONGLONG)==8 && sizeof(HANDLE)==8 &&
               SECURITY_MAX_SID_SIZE==68 && crypto_sign_BYTES==64 &&
               crypto_sign_PUBLICKEYBYTES==32, "R25 Windows x64");
_Static_assert(Q04_MESSAGE_R25==CUT+8+4+2*112+11*32,"canonical bytes");
static volatile LONG once;
static DWORD owner;
static reply_t saved;
static ULONGLONG started;
static BOOL present(const BYTE *p) {return p && !sodium_is_zero(p,32);}
static void put32(BYTE *p,DWORD x) {
    p[0]=(BYTE)x;p[1]=(BYTE)(x>>8);p[2]=(BYTE)(x>>16);p[3]=(BYTE)(x>>24);
}
static void put64(BYTE *p,ULONGLONG x) {put32(p,(DWORD)x);put32(p+4,(DWORD)(x>>32));}
static BOOL encode_identity(BYTE *p,const identity *id) {
    if(!id->process_id || !id->session_id ||
       !(id->process_birth.dwLowDateTime || id->process_birth.dwHighDateTime) ||
       id->sid_size<8 || id->sid_size>sizeof id->sid || id->sid[0]!=SID_REVISION ||
       id->sid[1]>SID_MAX_SUB_AUTHORITIES || id->sid_size!=8u+4u*id->sid[1])return FALSE;
    put32(p,id->process_id);put32(p+4,id->session_id);put32(p+8,id->sid_size);
    put32(p+12,id->token_id.LowPart);put32(p+16,(DWORD)id->token_id.HighPart);
    put32(p+20,id->authentication_id.LowPart);put32(p+24,(DWORD)id->authentication_id.HighPart);
    put32(p+28,id->modified_id.LowPart);put32(p+32,(DWORD)id->modified_id.HighPart);
    put32(p+36,id->process_birth.dwLowDateTime);put32(p+40,id->process_birth.dwHighDateTime);
    memcpy(p+44,id->sid,id->sid_size);
    return TRUE;
}
/* Explicit little endian, no implicit layout, padding, addresses or local
 * capability numbers. The immutable cut starts after the challenge frame. */
BOOL df_q04_enrollment_message_r25(DWORD phase,const BYTE nonce[32],ULONGLONG deadline,
    const reply_t *r,BYTE out[Q04_MESSAGE_R25]) {
    const loan_t *l;
    const struct df_nc05_native_registration_r1 *b;
    if(!r || !out || !deadline || !present(nonce) ||
       (phase!=Q04_BORROW_R25 && phase!=Q04_CONFIRM_R25))return FALSE;
    l=&r->loan;b=&l->binding;
    if(b->abi!=DF_NC05_NATIVE_ABI_R1 || !l->deadline_tick_ms || l->deadline_tick_ms>deadline ||
       b->expected.process_id==l->controller_identity.process_id ||
       (b->expected.sid_size==l->controller_identity.sid_size &&
        b->expected.sid_size<=sizeof b->expected.sid &&
        !memcmp(b->expected.sid,l->controller_identity.sid,b->expected.sid_size)))return FALSE;
    memset(out,0,Q04_MESSAGE_R25);
    memcpy(out,"Q04ENROLL25BOUND",16);
    put32(out+16,phase);memcpy(out+20,nonce,32);put64(out+52,deadline);
    put64(out+CUT,l->deadline_tick_ms);put32(out+68,b->abi);
    if(!encode_identity(out+72,&b->expected) || !encode_identity(out+184,&l->controller_identity))return FALSE;
#define PIN(n,x) do{if(!present(x))return FALSE;memcpy(out+296+32*(n),(x),32);}while(0)
    PIN(0,b->profile);PIN(1,b->schedule);PIN(2,b->release);PIN(3,b->host_epoch);
    PIN(4,b->attempt);PIN(5,b->registration);PIN(6,b->prearmed_observer);PIN(7,b->protected_fixture);
    PIN(8,l->enrollment_original_sha256);PIN(9,r->protected_scope);PIN(10,df_q04_release_policy_r24.approved_wire);
#undef PIN
    return TRUE;
}
/* Same local veto as custody R24; unavailable query is never a permit.
 * A mask is not positive evidence of role, object kind or independence. */
static BOOL narrow(HANDLE h,DWORD expected) {
    typedef LONG (NTAPI *query_t)(HANDLE,ULONG,PVOID,ULONG,PULONG);
    struct basic { ULONG attributes,access,handles,pointers,reserved[10]; } b={0};
    HMODULE mod=GetModuleHandleW(L"ntdll.dll");
    FARPROC raw=mod?GetProcAddress(mod,"NtQueryObject"):NULL;
    query_t query=NULL;
    DWORD flags=0;
    ULONG n=0;
    _Static_assert(sizeof(query)==sizeof(raw),"query");
    if(!h || h==INVALID_HANDLE_VALUE || !raw || !GetHandleInformation(h,&flags) ||
       (flags&HANDLE_FLAG_INHERIT))return FALSE;
    memcpy(&query,&raw,sizeof query);
    return query(h,0,&b,sizeof b,&n)==0 && n==sizeof b && b.access==expected;
}
static BOOL rights(const loan_t *l) {
    return l->controller_process!=l->controller_primary_query_token &&
           narrow(l->controller_process,SYNCHRONIZE|PROCESS_QUERY_LIMITED_INFORMATION) &&
           narrow(l->controller_primary_query_token,TOKEN_QUERY);
}
static BOOL policy_ok(void) {
    const BYTE *key=df_q04_controller_enrollment_public_key_r25,*root=df_nc05_qualified_registrar_ed25519_root_r1;
    const struct q04_policy_r24 *p=&df_q04_release_policy_r24;
    return p->max_age_ms && present(p->release) && present(p->approved_wire) &&
           crypto_core_ed25519_is_valid_point(key)==1 &&
           crypto_core_ed25519_is_valid_point(p->custody_public_key)==1 &&
           crypto_core_ed25519_is_valid_point(root)==1 && memcmp(key,root,32) &&
           memcmp(key,p->custody_public_key,32) && memcmp(root,p->custody_public_key,32);
}
static BOOL timely(ULONGLONG limit) {
    ULONGLONG now=GetTickCount64();
    return now>=started && now<limit && limit-now<=DF_NC05_IPC_LOCAL_BUDGET_MS_R1 &&
           now-started<df_q04_release_policy_r24.max_age_ms;
}
static BOOL authenticate(DWORD phase,ULONGLONG deadline,reply_t *r) {
    BYTE nonce[32],request[32],msg[Q04_MESSAGE_R25];
    if(!timely(deadline) || BCryptGenRandom(NULL,nonce,sizeof nonce,BCRYPT_USE_SYSTEM_PREFERRED_RNG)!=0 ||
       !present(nonce))return FALSE;
    memcpy(request,nonce,32);
    return df_q04_broker_current_enrollment_r25(phase,request,deadline,r) &&
           timely(r->loan.deadline_tick_ms) &&
           !memcmp(r->loan.binding.release,df_q04_release_policy_r24.release,32) &&
           df_q04_enrollment_message_r25(phase,nonce,deadline,r,msg) &&
           crypto_sign_verify_detached(r->signature,msg,sizeof msg,df_q04_controller_enrollment_public_key_r25)==0 &&
           rights(&r->loan) && timely(r->loan.deadline_tick_ms);
}
static BOOL same_cut(const loan_t *l,const BYTE scope[32]) {
    BYTE a[Q04_MESSAGE_R25],b[Q04_MESSAGE_R25],nonce[32]={1};
    reply_t actual={0};
    if(!l || l->controller_process!=saved.loan.controller_process ||
       l->controller_primary_query_token!=saved.loan.controller_primary_query_token)return FALSE;
    actual.loan=*l;memcpy(actual.protected_scope,scope,32);
    return df_q04_enrollment_message_r25(Q04_CONFIRM_R25,nonce,saved.loan.deadline_tick_ms,&actual,a) &&
           df_q04_enrollment_message_r25(Q04_CONFIRM_R25,nonce,saved.loan.deadline_tick_ms,&saved,b) &&
           !memcmp(a+CUT,b+CUT,sizeof a-CUT);
}
BOOL df_nc05_trusted_borrow_controller_enrollment_byte_r2(ULONGLONG deadline,loan_t *out) {
    reply_t r={0};
    if(!out)return FALSE;
    memset(out,0,sizeof *out);
    if(InterlockedCompareExchange(&once,1,0)!=0)return FALSE;
    started=GetTickCount64();owner=GetCurrentThreadId();
    if(deadline<=started || deadline-started>DF_NC05_IPC_LOCAL_BUDGET_MS_R1 ||
       sodium_init()<0 || !policy_ok() || !authenticate(Q04_BORROW_R25,deadline,&r))return FALSE;
    saved=r;
    *out=saved.loan;
    InterlockedExchange(&once,2);
    return TRUE;
}
BOOL df_nc05_trusted_confirm_controller_enrollment_byte_r2(const loan_t *held,ULONGLONG deadline) {
    reply_t current={0};
    if(InterlockedCompareExchange(&once,3,2)!=2)return FALSE;
    return owner==GetCurrentThreadId() && deadline==saved.loan.deadline_tick_ms && timely(deadline) &&
           same_cut(held,saved.protected_scope) && rights(held) &&
           authenticate(Q04_CONFIRM_R25,deadline,&current) &&
           same_cut(&current.loan,current.protected_scope) && same_cut(held,saved.protected_scope) &&
           rights(held) && timely(deadline);
}
