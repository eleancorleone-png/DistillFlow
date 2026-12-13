#if !defined(__linux__) || defined(_WIN32) || !defined(DF_ONLY_SYNTHETIC)
#error synthetic Linux tests only
#endif
#include <assert.h>
#include <stdio.h>
#include <wchar.h>
#include <bcrypt.h>
#include "q04_k_capture_one_r1.h"

#define PROC ((HANDLE)(ULONG_PTR)1)
#define PIPE ((HANDLE)(ULONG_PTR)2)
#define SHA ((BCRYPT_ALG_HANDLE)(ULONG_PTR)3)
static const BYTE canonical[34]="E0123456789abcdef0123456789abcdef";
static const BYTE golden[32]={
 0xc6,0x99,0x47,0x30,0x3d,0xd3,0x65,0xee,0x98,0x8c,0xe4,0x39,0xd4,0x90,0xbd,0xc8,
 0xf2,0x16,0x80,0xbe,0xc2,0x47,0x50,0x88,0x43,0xf5,0x40,0x41,0x13,0xe1,0x85,0x69
};
static struct {
    struct df_q04_k_capture_pin_r1 pin;
    enum df_q04_k_once_r1 permit;
    enum df_q04_k_read_r1 ios;
    DWORD pid,wait,exit_code,exit_time,n;
    unsigned begin,end,claim,read,hash,hash_close,cuts,clock;
    unsigned cases;
    int verified, after_verified, spent, times_ok, exit_ok, late_at, change_terminal;
    int corrupt,bcrypt_open,bcrypt_hash,bcrypt_close;
} g;
static unsigned count;
ULONGLONG GetTickCount64(void) {
    ++g.clock;
    return (g.late_at>0 && g.clock>=(unsigned)g.late_at)?10:1;
}
DWORD GetProcessId(HANDLE h) { assert(h==PROC); return g.pid; }
DWORD WaitForSingleObject(HANDLE h,DWORD ms) { assert(h==PROC&&ms==0); return g.wait; }
BOOL GetProcessTimes(HANDLE h,FILETIME *c,FILETIME *e,FILETIME *k,FILETIME *u) {
    assert(h==PROC && c && e && k && u);
    ++g.cuts;
    *c=(FILETIME){120,0}; *e=(FILETIME){g.exit_time,0}; *k=*u=(FILETIME){0,0};
    if(g.change_terminal&&g.cuts==2) ++e->dwLowDateTime;
    return g.times_ok;
}
BOOL GetExitCodeProcess(HANDLE h,DWORD *e) { assert(h==PROC && e); *e=g.exit_code; return g.exit_ok; }
BOOL QueryInformationJobObject(HANDLE h,int c,void *b,DWORD n,DWORD *read) {
    (void)h;(void)c;(void)b;(void)n;(void)read;
    assert(!"one-role sample must not query a Job");return FALSE;
}
void *SecureZeroMemory(void *out,size_t n) {
    volatile BYTE *p=out;
    while(n--) *p++=0;
    return out;
}
BOOL df_q04_k_verify_capture_origin_r1(const struct df_q04_k_capture_pin_r1 *p,
    enum df_q04_k_source_cut_r1 cut) {
    assert(p==&g.pin && p->process.borrowed_process==PROC && p->borrowed_stdout_read==PIPE);
    if(cut==DF_Q04_K_ENTRY_R1){++g.begin;return g.verified;}
    assert(cut==DF_Q04_K_AFTER_R1 && g.spent && g.read==1 && g.cuts==2);
    ++g.end;return g.after_verified;
}
enum df_q04_k_once_r1 df_q04_k_claim_capture_once_r1(
    const struct df_q04_k_capture_pin_r1 *p,const struct df_q04_obs_process_sample *term) {
    assert(p==&g.pin && g.begin && g.verified && term->signaled && term->exit_code==0);
    ++g.claim;
    if(g.spent) return DF_Q04_K_ONCE_HOLD_R1;
    if(g.permit==DF_Q04_K_ONCE_BOUNDED_SPENT_R1) g.spent=1;
    return g.permit;
}
enum df_q04_k_read_r1 df_q04_k_read_raw_eof_once_r1(
    const struct df_q04_k_capture_pin_r1 *p,BYTE *out,DWORD capacity,DWORD *n) {
    assert(p==&g.pin && capacity==34 && g.spent && g.read==0);
    ++g.read;
    memcpy(out,canonical,g.n<capacity?g.n:capacity);
    if (g.corrupt==1) out[0]=0x57;
    if (g.corrupt==2) out[9]=0x46;
    *n=g.n;
    return g.ios;
}
NTSTATUS BCryptOpenAlgorithmProvider(BCRYPT_ALG_HANDLE *h,const wchar_t *algo,
    const wchar_t *implementation,DWORD flags) {
    assert(h && !wcscmp(algo,BCRYPT_SHA256_ALGORITHM) && !implementation && flags==0);
    *h=g.bcrypt_open?SHA:NULL;return g.bcrypt_open?0:-1;
}
NTSTATUS BCryptHash(BCRYPT_ALG_HANDLE h,BYTE *key,DWORD keyn,BYTE *data,DWORD n,
    BYTE *digest,DWORD outn) {
    assert(h==SHA && !key && !keyn && n==33 && outn==32);
    assert(!memcmp(data,canonical,33));
    ++g.hash;memcpy(digest,golden,32);
    return g.bcrypt_hash?0:-1;
}
NTSTATUS BCryptCloseAlgorithmProvider(BCRYPT_ALG_HANDLE h,DWORD f) {
    assert(h==SHA && !f);++g.hash_close;return g.bcrypt_close?0:-1;
}

static void reset(void) {
    memset(&g,0,sizeof(g));
    g.pin.process.borrowed_process=PROC;g.pin.process.expected_pid=7;
    g.pin.process.expected_creation_filetime=120;
    g.pin.borrowed_stdout_read=PIPE;
    g.pin.scope_sha256[0]=1;memcpy(g.pin.expected_sha256,golden,32);
    g.pin.exclusive_deadline=10;
    g.permit=DF_Q04_K_ONCE_BOUNDED_SPENT_R1;g.ios=DF_Q04_K_IO_RAW_EOF_R1;
    g.pid=7;g.exit_time=125;g.n=33;g.verified=g.after_verified=g.times_ok=g.exit_ok=1;
    g.bcrypt_open=g.bcrypt_hash=g.bcrypt_close=1;
}
static void must(enum df_q04_k_result_r1 result,unsigned c,unsigned r,unsigned h,unsigned e) {
    struct df_q04_k_private_sample_r1 result_out;
    size_t i;
    memset(&result_out,0xa5,sizeof(result_out));
    assert(df_q04_k_capture_one_receipt_r1(&g.pin,&result_out)==result);
    assert(g.claim==c && g.read==r && g.hash==h && g.end==e);
    if(result==DF_Q04_K_MEMORY_SAMPLE_ONLY_R1) {
        assert(!memcmp(result_out.original,canonical,33) && !memcmp(result_out.sha256,golden,32));
        assert(result_out.terminal.pid==7 && result_out.terminal.signaled &&
            result_out.terminal.creation_filetime==120 && result_out.terminal.exit_filetime==125 &&
            result_out.terminal.exit_code==0 && g.hash_close==1);
    } else {
        for(i=0;i<sizeof(result_out);i++) assert(((BYTE *)&result_out)[i]==0);
    }
    ++count;
}

int main(void) {
    reset();must(DF_Q04_K_MEMORY_SAMPLE_ONLY_R1,1,1,1,1);
    reset();g.pin.borrowed_stdout_read=INVALID_HANDLE_VALUE;must(DF_Q04_K_BAD_INPUT_R1,0,0,0,0);
    reset();g.pin.borrowed_stdout_read=PROC;must(DF_Q04_K_BAD_INPUT_R1,0,0,0,0);
    reset();g.pin.scope_sha256[0]=0;must(DF_Q04_K_BAD_INPUT_R1,0,0,0,0);
    reset();g.pin.exclusive_deadline=1;must(DF_Q04_K_DEADLINE_R1,0,0,0,0);
    reset();g.verified=0;must(DF_Q04_K_SOURCE_UNBOUND_R1,0,0,0,0);
    reset();g.wait=WAIT_TIMEOUT;must(DF_Q04_K_TERMINAL_UNKNOWN_R1,0,0,0,0);
    reset();g.wait=WAIT_FAILED;must(DF_Q04_K_TERMINAL_UNKNOWN_R1,0,0,0,0);
    reset();g.pid=9;must(DF_Q04_K_TERMINAL_UNKNOWN_R1,0,0,0,0);
    reset();g.pin.process.expected_creation_filetime=121;must(DF_Q04_K_TERMINAL_UNKNOWN_R1,0,0,0,0);
    reset();g.exit_time=0;must(DF_Q04_K_TERMINAL_UNKNOWN_R1,0,0,0,0);
    reset();g.exit_ok=0;must(DF_Q04_K_TERMINAL_UNKNOWN_R1,0,0,0,0);
    reset();g.exit_code=259;must(DF_Q04_K_EXIT_NOT_ZERO_R1,0,0,0,0);
    reset();g.late_at=2;must(DF_Q04_K_DEADLINE_R1,0,0,0,0);
    reset();g.permit=DF_Q04_K_ONCE_NO_BOUND_R1;must(DF_Q04_K_BOUND_UNAVAILABLE_R1,1,0,0,0);
    reset();g.permit=DF_Q04_K_ONCE_HOLD_R1;must(DF_Q04_K_ONCE_NOT_AUTHORIZED_R1,1,0,0,0);
    reset();g.late_at=3;must(DF_Q04_K_DEADLINE_R1,1,0,0,0);
    reset();g.ios=DF_Q04_K_IO_NOT_BOUNDED_R1;must(DF_Q04_K_BOUND_UNAVAILABLE_R1,1,1,0,0);
    reset();g.n=32;must(DF_Q04_K_SHORT_R1,1,1,0,0);
    reset();g.n=34;must(DF_Q04_K_EXTRA_R1,1,1,0,0);
    reset();g.n=35;must(DF_Q04_K_READ_UNKNOWN_R1,1,1,0,0);
    reset();g.ios=DF_Q04_K_IO_UNKNOWN_R1;must(DF_Q04_K_READ_UNKNOWN_R1,1,1,0,0);
    reset();g.ios=DF_Q04_K_IO_EXTRA_R1;must(DF_Q04_K_EXTRA_R1,1,1,0,0);
    reset();g.late_at=4;must(DF_Q04_K_DEADLINE_R1,1,1,0,0);
    reset();g.corrupt=1;must(DF_Q04_K_FRAME_INVALID_R1,1,1,0,0);
    reset();g.corrupt=2;must(DF_Q04_K_FRAME_INVALID_R1,1,1,0,0);
    reset();g.pin.expected_sha256[0]^=1;must(DF_Q04_K_DIGEST_UNVERIFIED_R1,1,1,1,0);
    reset();g.bcrypt_open=0;must(DF_Q04_K_DIGEST_UNVERIFIED_R1,1,1,0,0);
    reset();g.bcrypt_hash=0;must(DF_Q04_K_DIGEST_UNVERIFIED_R1,1,1,1,0);assert(g.hash_close==1);
    reset();g.bcrypt_close=0;must(DF_Q04_K_DIGEST_UNVERIFIED_R1,1,1,1,0);
    reset();g.change_terminal=1;must(DF_Q04_K_TERMINAL_UNKNOWN_R1,1,1,1,0);
    reset();g.after_verified=0;must(DF_Q04_K_SOURCE_UNBOUND_R1,1,1,1,1);
    reset();g.late_at=5;must(DF_Q04_K_DEADLINE_R1,1,1,1,1);
    reset();must(DF_Q04_K_MEMORY_SAMPLE_ONLY_R1,1,1,1,1);
    must(DF_Q04_K_ONCE_NOT_AUTHORIZED_R1,2,1,1,1);
    reset();assert(df_q04_k_capture_one_receipt_r1(&g.pin,NULL)==DF_Q04_K_BAD_INPUT_R1);
    assert(!g.begin&&!g.claim&&!g.read);++count;
    assert(count==36);
    printf("K custody capture: %u/36 isolated Linux mock cases\n",count);
    return 0;
}
