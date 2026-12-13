#include "q04_k_pr44_adapter_r1.h"
#include <stdint.h>
#include <string.h>

static BOOL held(HANDLE h) {
    const ULONG_PTR x=(ULONG_PTR)h;
    return x && x<(ULONG_PTR)-16;
}
static BOOL disjoint(const void *a,size_t an,const void *b,size_t bn) {
    const uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
    return x && y && x<=UINTPTR_MAX-an && y<=UINTPTR_MAX-bn &&
        (x+an<=y || y+bn<=x);
}
static BOOL exact_scope(const BYTE *a,const BYTE *b) {
    unsigned i; BYTE nonzero=0,diff=0;
    for(i=0;i<32;i++) { nonzero|=a[i]; diff|=(BYTE)(a[i]^b[i]); }
    return nonzero!=0 && diff==0;
}

static enum df_q04_k_read_r1 read_locked(
    struct df_q04_k_pr44_holder_r1 *h,const struct df_q04_k_capture_pin_r1 *p,
    BYTE *raw,DWORD cap,DWORD *got) {
    enum df_q04_ovl_result_r1 observed;
    const struct df_q04_ovl_pin_r1 *q;
    ULONGLONG now,deadline;
    if(!h) return DF_Q04_K_IO_UNKNOWN_R1;
    if(InterlockedCompareExchange(&h->spent,1,0)!=0)
        return DF_Q04_K_IO_UNKNOWN_R1;
    q=h->exact_overlapped_pin;
    if(!p || !q || cap!=DF_Q04_K_LIMIT_R1 ||
       !disjoint(raw,cap,got,sizeof(*got)) ||
       !disjoint(raw,cap,h,sizeof(*h)) || !disjoint(got,sizeof(*got),h,sizeof(*h)) ||
       !disjoint(raw,cap,p,sizeof(*p)) || !disjoint(got,sizeof(*got),p,sizeof(*p)) ||
       !disjoint(raw,cap,q,sizeof(*q)) || !disjoint(got,sizeof(*got),q,sizeof(*q)))
        return DF_Q04_K_IO_UNKNOWN_R1;
    *got=0;
    if(p!=h->exact_k_pin || h->context.state!=DF_Q04_OVL_UNUSED_R1 ||
       !held(p->process.borrowed_process) || !p->process.expected_pid ||
       !p->process.expected_creation_filetime || !held(q->reader) || !held(q->event) ||
       p->borrowed_stdout_read!=q->reader || q->reader==q->event ||
       p->process.borrowed_process==q->reader || p->process.borrowed_process==q->event ||
       p->exclusive_deadline!=q->exclusive_deadline ||
       !exact_scope(p->scope_sha256,q->scope_sha256))
        return DF_Q04_K_IO_NOT_BOUNDED_R1;
    deadline=q->exclusive_deadline;
    now=GetTickCount64();
    if(!now || now>=deadline || deadline-now>=INFINITE)
        return DF_Q04_K_IO_NOT_BOUNDED_R1;

    /* The frozen path still requires its unresolved transport claim. */
    observed=df_q04_capture_overlapped_eof_once_r1(&h->context,q,&h->private_sample);
    if(h->context.state!=DF_Q04_OVL_SPENT_R1)
        return DF_Q04_K_IO_UNKNOWN_R1; /* retain holder while pending */
    if(observed==DF_Q04_OVL_FRAME_RAW_EOF_R1) {
        now=GetTickCount64();
        if(!now || now>=deadline || q->exclusive_deadline!=deadline ||
           p->exclusive_deadline!=deadline || h->context.deadline!=deadline ||
           h->context.reader!=q->reader || h->context.event!=q->event ||
           !exact_scope(p->scope_sha256,q->scope_sha256))
            return DF_Q04_K_IO_UNKNOWN_R1;
        memcpy(raw,h->private_sample.bytes,DF_Q04_K_FRAME_R1);
        *got=DF_Q04_K_FRAME_R1;
        return DF_Q04_K_IO_RAW_EOF_R1; /* K still checks SHA and canonical frame */
    }
    if(observed==DF_Q04_OVL_SHORT_R1) return DF_Q04_K_IO_SHORT_R1;
    if(observed==DF_Q04_OVL_EXTRA_R1) return DF_Q04_K_IO_EXTRA_R1;
    if(observed==DF_Q04_OVL_UNBOUND_R1) return DF_Q04_K_IO_NOT_BOUNDED_R1;
    return DF_Q04_K_IO_UNKNOWN_R1;
}

static BOOL enter(struct df_q04_k_pr44_holder_r1 *h) {
    return h && InterlockedCompareExchange(&h->operation_busy,1,0)==0;
}
static void leave(struct df_q04_k_pr44_holder_r1 *h) {
    (void)InterlockedExchange(&h->operation_busy,0);
}

enum df_q04_k_read_r1 df_q04_k_pr44_read_once_r1(
    struct df_q04_k_pr44_holder_r1 *h,const struct df_q04_k_capture_pin_r1 *p,
    BYTE *raw,DWORD cap,DWORD *got) {
    enum df_q04_k_read_r1 result;
    if(!enter(h)) return DF_Q04_K_IO_UNKNOWN_R1;
    result=read_locked(h,p,raw,cap,got);
    leave(h);
    return result;
}
BOOL df_q04_k_pr44_try_reap_once_cut_r1(struct df_q04_k_pr44_holder_r1 *h) {
    BOOL result=FALSE;
    if(!enter(h)) return FALSE;
    if(h->spent==1 && h->context.state!=DF_Q04_OVL_UNUSED_R1)
        result=df_q04_ovl_try_reap_r1(&h->context);
    leave(h);
    return result;
}
BOOL df_q04_k_pr44_retire_after_private_disposition_r1(struct df_q04_k_pr44_holder_r1 *h) {
    BOOL result=FALSE;
    if(!enter(h)) return FALSE;
    if(h->spent==1 && h->context.state==DF_Q04_OVL_SPENT_R1 &&
       df_q04_ovl_retire_private_r1(&h->context)) {
        SecureZeroMemory(&h->private_sample,sizeof(h->private_sample));
        result=TRUE;
    }
    leave(h);
    return result;
}
