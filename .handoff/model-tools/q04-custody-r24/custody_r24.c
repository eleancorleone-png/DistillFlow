/* R24 executor custody: real consumer for the two frozen read-lease ports.
   This source never registers, opens a path, signs, closes a borrowed handle,
   retries a request or launches NC05. No authorization defaults. */
#include "custody_r24.h"
#include "nc05_lease_continuity_r1.h"
#include <sodium.h>
#include <bcrypt.h>
#include <string.h>
_Static_assert(SECURITY_MAX_SID_SIZE==68 && sizeof(DWORD)==4 && sizeof(ULONGLONG)==8, "Win64 layout");
_Static_assert(crypto_sign_PUBLICKEYBYTES==32 && crypto_sign_BYTES==64, "Ed25519");
_Static_assert(Q04_ASSERTION_R24==16+4+32+4+112+24+10*32, "assertion size");
static volatile LONG state;
static struct df_nc05_registration_read_lease_r1 saved;
static ULONGLONG started;
static DWORD owner;
static BOOL present(const BYTE *p,size_t n) {return p && !sodium_is_zero(p,n);}
static BOOL policy_ok(void) {
    const struct q04_policy_r24 *p=&df_q04_release_policy_r24;
    return p->max_age_ms && present(p->release,32) && present(p->approved_wire,32) &&
        crypto_core_ed25519_is_valid_point(p->custody_public_key)==1 &&
        crypto_core_ed25519_is_valid_point(df_nc05_qualified_registrar_ed25519_root_r1)==1 &&
        memcmp(p->custody_public_key,df_nc05_qualified_registrar_ed25519_root_r1,32)!=0;
}
static BOOL timely(void) {
    const ULONGLONG now=GetTickCount64();
    return now>=started && now-started<df_q04_release_policy_r24.max_age_ms;
}
static void write32(BYTE *p,DWORD x) {
    p[0]=(BYTE)x;p[1]=(BYTE)(x>>8);p[2]=(BYTE)(x>>16);p[3]=(BYTE)(x>>24);
}
BOOL df_q04_assertion_r24(DWORD phase,const BYTE nonce[32],
    const struct df_nc05_registration_read_lease_r1 *lease,BYTE out[Q04_ASSERTION_R24]) {
    const struct df_nc05_reg_original_pins_r1 *p;
    const struct df_nc05_native_identity_r1 *id;
    if(sodium_init()<0 || !lease || !out || !present(nonce,32) || (phase!=Q04_ACQUIRE_R24 && phase!=Q04_CONFIRM_R24) ||
        lease->abi!=DF_NC05_NATIVE_ABI_R1) return FALSE;
    p=&lease->pins; id=&p->executor;
    if(!id->process_id || !id->session_id || id->sid_size<8 || id->sid_size>sizeof id->sid ||
       id->sid[0]!=SID_REVISION || id->sid[1]>SID_MAX_SUB_AUTHORITIES ||
       id->sid_size!=8u+4u*id->sid[1] || !p->object.VolumeSerialNumber ||
       !present(p->object.FileId.Identifier,16)) return FALSE;
    memset(out,0,Q04_ASSERTION_R24);
    memcpy(out,"Q04CUST24CURRENT",16);
    write32(out+16,phase); memcpy(out+20,nonce,32); write32(out+52,lease->abi);
    write32(out+56,id->process_id);write32(out+60,id->session_id);write32(out+64,id->sid_size);
    write32(out+68,id->token_id.LowPart);write32(out+72,(DWORD)id->token_id.HighPart);
    write32(out+76,id->authentication_id.LowPart);write32(out+80,(DWORD)id->authentication_id.HighPart);
    write32(out+84,id->modified_id.LowPart);write32(out+88,(DWORD)id->modified_id.HighPart);
    write32(out+92,id->process_birth.dwLowDateTime);write32(out+96,id->process_birth.dwHighDateTime);
    memcpy(out+100,id->sid,id->sid_size);
    write32(out+168,(DWORD)p->object.VolumeSerialNumber);
    write32(out+172,(DWORD)(p->object.VolumeSerialNumber>>32));
    memcpy(out+176,p->object.FileId.Identifier,16);
#define BIND(i,x) do { if(!present((x),32))return FALSE; memcpy(out+192+(i)*32,(x),32); } while(0)
    BIND(0,p->exact_signed_original); BIND(1,p->release); BIND(2,p->host_epoch);
    BIND(3,p->attempt); BIND(4,p->registration_generation); BIND(5,p->prearmed_observer);
    BIND(6,p->protected_fixture); BIND(7,p->effective_rights);
    BIND(8,lease->approved_wire_contract_sha256); BIND(9,lease->current_custody_receipt_sha256);
#undef BIND
    return TRUE;
}
/* R22 granted-mask exclusion reused here. Unavailable native query = veto.
   FileId and rights are local vetoes, NOT proof of the broker's protection. */
static BOOL original_ok(const struct df_nc05_registration_read_lease_r1 *l,LONGLONG pos) {
    typedef LONG (NTAPI *query_t)(HANDLE,ULONG,PVOID,ULONG,PULONG);
    struct basic { ULONG attributes,access,handles,pointers,reserved[10]; } b={0};
    HMODULE mod=GetModuleHandleW(L"ntdll.dll");
    FARPROC raw=mod?GetProcAddress(mod,"NtQueryObject"):NULL;
    query_t query=NULL;
    HANDLE h=l->borrowed_original;
    FILE_ID_INFO id;
    FILE_ATTRIBUTE_TAG_INFO attrs;
    FILE_STANDARD_INFO st;
    LARGE_INTEGER zero={0},cur;
    DWORD flags;
    ULONG n=0;
    if(!raw || !h || h==INVALID_HANDLE_VALUE)return FALSE;
    _Static_assert(sizeof(query)==sizeof(raw),"function pointer");
    memcpy(&query,&raw,sizeof query);
    return query(h,0,&b,sizeof b,&n)==0 && n==sizeof b &&
       !(b.access & ~0x00120089u) && (b.access&0x00100081u)==0x00100081u &&
       GetHandleInformation(h,&flags) && !(flags&HANDLE_FLAG_INHERIT) &&
       GetFileType(h)==FILE_TYPE_DISK &&
       GetFileInformationByHandleEx(h,FileAttributeTagInfo,&attrs,sizeof attrs) &&
       !(attrs.FileAttributes&(FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT)) &&
       GetFileInformationByHandleEx(h,FileStandardInfo,&st,sizeof st) && !st.DeletePending &&
       !st.Directory && st.NumberOfLinks==1 && st.EndOfFile.QuadPart==DF_NC05_REG_BYTES &&
       GetFileInformationByHandleEx(h,FileIdInfo,&id,sizeof id) &&
       id.VolumeSerialNumber==l->pins.object.VolumeSerialNumber &&
       !memcmp(id.FileId.Identifier,l->pins.object.FileId.Identifier,16) &&
       SetFilePointerEx(h,zero,&cur,FILE_CURRENT) && cur.QuadPart==pos;
}
static BOOL check_current(DWORD phase,const struct df_nc05_native_identity_r1 *observed,
                          struct df_nc05_registration_read_lease_r1 *out) {
    BYTE nonce[32],challenge[32],message[Q04_ASSERTION_R24];
    struct df_nc05_native_identity_r1 request=*observed;
    struct q04_response_r24 reply={0};
    const struct q04_policy_r24 *policy=&df_q04_release_policy_r24;
    if(!timely() || !identity_match(observed,&request) ||
       BCryptGenRandom(NULL,nonce,sizeof nonce,BCRYPT_USE_SYSTEM_PREFERRED_RNG)!=0 || !present(nonce,32))return FALSE;
    memcpy(challenge,nonce,sizeof nonce);
    if(!df_q04_broker_current_custody_r24(phase,challenge,&request,&reply) ||
       !identity_match(observed,&request) || !identity_match(observed,&reply.lease.pins.executor) ||
       memcmp(reply.lease.pins.release,policy->release,32) ||
       memcmp(reply.lease.approved_wire_contract_sha256,policy->approved_wire,32) ||
       !df_q04_assertion_r24(phase,nonce,&reply.lease,message) ||
       crypto_sign_verify_detached(reply.signature,message,sizeof message,policy->custody_public_key)!=0 ||
       !original_ok(&reply.lease,phase==Q04_ACQUIRE_R24?0:DF_NC05_REG_BYTES) || !timely())return FALSE;
    *out=reply.lease;
    return TRUE;
}
BOOL df_nc05_custody_acquire_authenticated_registration_read_lease_r1(
    const struct df_nc05_native_identity_r1 *observed,struct df_nc05_registration_read_lease_r1 *out) {
    if(!out)return FALSE;
    memset(out,0,sizeof *out);
    if(InterlockedCompareExchange(&state,1,0)!=0)return FALSE;
    started=GetTickCount64();owner=GetCurrentThreadId();
    if(!observed || sodium_init()<0 || !policy_ok() || !check_current(Q04_ACQUIRE_R24,observed,&saved))return FALSE;
    *out=saved;
    InterlockedExchange(&state,2);
    return TRUE;
}
BOOL df_nc05_custody_confirm_current_registration_read_lease_r1(
    const struct df_nc05_registration_read_lease_r1 *lease,const struct df_nc05_native_identity_r1 *observed) {
    struct df_nc05_registration_read_lease_r1 current;
    if(InterlockedCompareExchange(&state,3,2)!=2)return FALSE;
    return GetCurrentThreadId()==owner && nc05_same_lease_cut_r1(&saved,lease,observed) &&
        original_ok(&saved,DF_NC05_REG_BYTES) && check_current(Q04_CONFIRM_R24,observed,&current) &&
        nc05_same_lease_cut_r1(&saved,&current,observed) && nc05_same_lease_cut_r1(&saved,lease,observed) &&
        original_ok(&saved,DF_NC05_REG_BYTES) && timely();
}
