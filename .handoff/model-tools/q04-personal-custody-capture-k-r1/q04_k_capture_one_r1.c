#include "q04_k_capture_one_r1.h"
#include <bcrypt.h>

static BOOL held(HANDLE h) {
    const ULONG_PTR n=(ULONG_PTR)h;
    return n!=0 && n<(ULONG_PTR)-16;
}
static BOOL nonzero32(const BYTE *p) {
    unsigned i; BYTE any=0;
    for(i=0;i<32;i++) any|=p[i];
    return any!=0;
}
static BOOL exact32(const BYTE *a,const BYTE *b) {
    unsigned i; BYTE diff=0;
    for(i=0;i<32;i++) diff|=(BYTE)(a[i]^b[i]);
    return diff==0;
}
static BOOL terminal_sample(const struct df_q04_obs_process_pin *p,
    struct df_q04_obs_process_sample *row) {
    FILETIME creation,exit,kernel,user;
    HANDLE h=p->borrowed_process;
    /* Same-held, signaled exit pattern from nc05_terminal_observer_r1.h.
     * This one-role custody diagnostic does not require a synthetic job. */
    row->pid=GetProcessId(h);
    if(row->pid!=p->expected_pid || WaitForSingleObject(h,0)!=WAIT_OBJECT_0 ||
       !GetProcessTimes(h,&creation,&exit,&kernel,&user)) return FALSE;
    row->creation_filetime=df_q04_obs_filetime(creation);
    row->exit_filetime=df_q04_obs_filetime(exit);
    if(row->creation_filetime!=p->expected_creation_filetime ||
       row->exit_filetime<row->creation_filetime ||
       !GetExitCodeProcess(h,&row->exit_code)) return FALSE;
    row->signaled=TRUE;
    return TRUE;
}
static BOOL same_terminal(const struct df_q04_obs_process_sample *a,
    const struct df_q04_obs_process_sample *b) {
    return a->signaled && b->signaled && a->pid==b->pid &&
        a->creation_filetime==b->creation_filetime &&
        a->exit_filetime==b->exit_filetime && a->exit_code==b->exit_code;
}
static BOOL canonical(const BYTE *p) {
    unsigned i;
    if(p[0]!=0x45) return FALSE;
    for(i=1;i<DF_Q04_K_FRAME_R1;i++)
        if(!((p[i]>=0x30&&p[i]<=0x39)||(p[i]>=0x61&&p[i]<=0x66))) return FALSE;
    return TRUE;
}
/* Fixed-size CNG hashing pattern from held-registration R1. */
static BOOL original_sha(BYTE raw[DF_Q04_K_LIMIT_R1],BYTE digest[32]) {
    BCRYPT_ALG_HANDLE sha=NULL;
    BOOL ok;
    if(!BCRYPT_SUCCESS(BCryptOpenAlgorithmProvider(&sha,BCRYPT_SHA256_ALGORITHM,NULL,0)) ||
       !sha) return FALSE;
    ok=BCRYPT_SUCCESS(BCryptHash(sha,NULL,0,raw,DF_Q04_K_FRAME_R1,digest,32));
    return BCRYPT_SUCCESS(BCryptCloseAlgorithmProvider(sha,0)) && ok;
}

enum df_q04_k_result_r1 df_q04_k_capture_one_receipt_r1(
    const struct df_q04_k_capture_pin_r1 *pin,struct df_q04_k_private_sample_r1 *out) {
    struct df_q04_obs_process_sample before={0},after={0};
    BYTE raw[DF_Q04_K_LIMIT_R1]={0},digest[32]={0};
    DWORD n=0;
    enum df_q04_k_result_r1 status=DF_Q04_K_BAD_INPUT_R1;
    enum df_q04_k_once_r1 permits;
    enum df_q04_k_read_r1 observed;

    if(!out) return status;
    SecureZeroMemory(out,sizeof(*out));
    if(!pin || !held(pin->process.borrowed_process) || !held(pin->borrowed_stdout_read) ||
       pin->process.borrowed_process==pin->borrowed_stdout_read || !pin->process.expected_pid ||
       !pin->process.expected_creation_filetime || !pin->exclusive_deadline ||
       !nonzero32(pin->scope_sha256) || !nonzero32(pin->expected_sha256)) goto done;
    if(GetTickCount64()>=pin->exclusive_deadline) {
        status=DF_Q04_K_DEADLINE_R1; goto done;
    }
    if(df_q04_k_verify_capture_origin_r1(pin,DF_Q04_K_ENTRY_R1)!=TRUE) {
        status=DF_Q04_K_SOURCE_UNBOUND_R1; goto done;
    }
    if(!terminal_sample(&pin->process,&before)) {
        status=DF_Q04_K_TERMINAL_UNKNOWN_R1; goto done;
    }
    if(before.exit_code!=0) {
        status=DF_Q04_K_EXIT_NOT_ZERO_R1; goto done;
    }
    if(GetTickCount64()>=pin->exclusive_deadline) {
        status=DF_Q04_K_DEADLINE_R1; goto done;
    }
    permits=df_q04_k_claim_capture_once_r1(pin,&before);
    if(permits!=DF_Q04_K_ONCE_BOUNDED_SPENT_R1) {
        status=permits==DF_Q04_K_ONCE_NO_BOUND_R1 ? DF_Q04_K_BOUND_UNAVAILABLE_R1 :
            DF_Q04_K_ONCE_NOT_AUTHORIZED_R1;
        goto done;
    }
    if(GetTickCount64()>=pin->exclusive_deadline) {
        status=DF_Q04_K_DEADLINE_R1; goto done;
    }
    observed=df_q04_k_read_raw_eof_once_r1(pin,raw,DF_Q04_K_LIMIT_R1,&n);
    if(GetTickCount64()>=pin->exclusive_deadline) {
        status=DF_Q04_K_DEADLINE_R1; goto done;
    }
    if(observed==DF_Q04_K_IO_NOT_BOUNDED_R1) {
        status=DF_Q04_K_BOUND_UNAVAILABLE_R1; goto done;
    }
    if(n>DF_Q04_K_LIMIT_R1) {
        status=DF_Q04_K_READ_UNKNOWN_R1; goto done;
    }
    if(observed==DF_Q04_K_IO_EXTRA_R1 ||
       (observed==DF_Q04_K_IO_RAW_EOF_R1 && n>DF_Q04_K_FRAME_R1)) {
        status=DF_Q04_K_EXTRA_R1; goto done;
    }
    if(observed==DF_Q04_K_IO_SHORT_R1 ||
       (observed==DF_Q04_K_IO_RAW_EOF_R1 && n<DF_Q04_K_FRAME_R1)) {
        status=DF_Q04_K_SHORT_R1; goto done;
    }
    if(observed!=DF_Q04_K_IO_RAW_EOF_R1 || n!=DF_Q04_K_FRAME_R1) {
        status=DF_Q04_K_READ_UNKNOWN_R1; goto done;
    }
    if(!canonical(raw)) {
        status=DF_Q04_K_FRAME_INVALID_R1; goto done;
    }
    if(!original_sha(raw,digest) || !exact32(digest,pin->expected_sha256)) {
        status=DF_Q04_K_DIGEST_UNVERIFIED_R1; goto done;
    }
    if(!terminal_sample(&pin->process,&after) || !same_terminal(&before,&after)) {
        status=DF_Q04_K_TERMINAL_UNKNOWN_R1; goto done;
    }
    if(df_q04_k_verify_capture_origin_r1(pin,DF_Q04_K_AFTER_R1)!=TRUE) {
        status=DF_Q04_K_SOURCE_UNBOUND_R1; goto done;
    }
    if(GetTickCount64()>=pin->exclusive_deadline) {
        status=DF_Q04_K_DEADLINE_R1; goto done;
    }
    memcpy(out->original,raw,sizeof(out->original));
    memcpy(out->sha256,digest,sizeof(out->sha256));
    out->terminal=after;
    status=DF_Q04_K_MEMORY_SAMPLE_ONLY_R1;
done:
    SecureZeroMemory(raw,sizeof(raw));
    SecureZeroMemory(digest,sizeof(digest));
    return status;
}
