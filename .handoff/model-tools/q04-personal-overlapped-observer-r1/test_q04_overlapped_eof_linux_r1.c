#if !defined(__linux__) || defined(_WIN32) || !defined(DF_ONLY_SYNTHETIC)
#error synthetic Linux tests only
#endif
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "q04_overlapped_eof_r1.h"

#define Reader ((HANDLE)(ULONG_PTR)1)
#define Event ((HANDLE)(ULONG_PTR)2)
static const BYTE expected[34]="E0123456789abcdef0123456789abcdef";
struct step { DWORD started,n,outcome; };
static struct {
    struct df_q04_ovl_context_r1 ctx;
    struct df_q04_ovl_pin_r1 pin;
    struct step step[2];
    BYTE *kernel_mem;
    OVERLAPPED *kernel_req;
    DWORD error,reap_error;
    unsigned calls,starts,waits,reaps,cancels,clock,late_at;
    BOOL provenance,cancel_effect,reap_success,inline_query_bad;
} g;
static unsigned cases;

static void complete(OVERLAPPED *req,DWORD result) {
    assert(req==&g.ctx.request);
    if(!result || result==ERROR_OPERATION_ABORTED || result==ERROR_BROKEN_PIPE) {
        if(g.kernel_req) assert(g.kernel_req==req);
        g.kernel_req=NULL;g.kernel_mem=NULL;
    }
}

ULONGLONG GetTickCount64(void) {
    ++g.clock;
    return g.late_at&&g.clock>=g.late_at?10:1;
}
DWORD GetLastError(void) { return g.error; }
void *SecureZeroMemory(void *v,size_t n) {
    volatile BYTE *p=v;
    while(n--) *p++=0;
    return v;
}
BOOL df_q04_ovl_claim_existing_transport_r1(const struct df_q04_ovl_pin_r1 *pin,
    const struct df_q04_ovl_context_r1 *ctx) {
    assert(pin==&g.pin && ctx==&g.ctx && ctx->state==DF_Q04_OVL_SPENT_R1);
    assert(!g.calls && !g.starts);
    ++g.calls;return g.provenance;
}
BOOL ReadFile(HANDLE h,void *raw,DWORD n,DWORD *got,OVERLAPPED *ctx) {
    unsigned part=g.starts++;
    struct step *s;
    BYTE *where;
    assert(g.calls==1 && part<2 && !g.kernel_req && !g.kernel_mem);
    assert(h==Reader && ctx==&g.ctx.request && ctx->hEvent==Event && !got);
    assert(g.ctx.state==DF_Q04_OVL_KERNEL_PENDING_R1);
    where=g.ctx.raw+(part?33:0);assert(raw==where && n==(part?1:34));
    s=&g.step[part];
    if(!s->started || s->started==ERROR_IO_PENDING)
        memcpy(raw,expected+(part?33:0),s->n<n?s->n:n);
    if(s->started==ERROR_IO_PENDING){g.kernel_req=ctx;g.kernel_mem=raw;}
    g.error=s->started;return s->started==0;
}
BOOL GetOverlappedResultEx(HANDLE h,OVERLAPPED *ctx,DWORD *out,DWORD budget,BOOL alert) {
    struct step *s;
    assert(h==Reader && ctx==g.kernel_req && out && budget>0 && budget<INFINITE && !alert);
    assert(g.kernel_mem && g.ctx.state==DF_Q04_OVL_KERNEL_PENDING_R1);
    ++g.waits;
    s=&g.step[g.starts-1];*out=s->n;g.error=s->outcome;
    complete(ctx,s->outcome);
    return s->outcome==0;
}
BOOL GetOverlappedResult(HANDLE h,OVERLAPPED *ctx,DWORD *out,BOOL wait) {
    struct step *s;
    assert(h==Reader && ctx==&g.ctx.request && out && !wait);
    if(!g.kernel_req) {
        assert(g.ctx.state==DF_Q04_OVL_SPENT_R1);
        s=&g.step[g.starts-1];assert(s->started==0);
        *out=s->n;g.error=g.inline_query_bad?ERROR_ACCESS_DENIED:0;
        return !g.inline_query_bad;
    }
    assert(g.ctx.state==DF_Q04_OVL_KERNEL_PENDING_R1 && ctx==g.kernel_req && g.kernel_mem);
    ++g.reaps;*out=0;g.error=g.reap_success?0:g.reap_error;
    complete(ctx,g.error);return g.reap_success;
}
BOOL CancelIoEx(HANDLE h,OVERLAPPED *ctx) {
    assert(g.ctx.state==DF_Q04_OVL_KERNEL_PENDING_R1 && g.ctx.cancel_requested);
    assert(h==Reader&&ctx==g.kernel_req&&g.kernel_mem&&!g.cancels);
    ++g.cancels;g.error=g.cancel_effect?0:ERROR_NOT_FOUND;return g.cancel_effect;
}

static void reset(void) {
    /* Every pending fixture is explicitly reaped before collapsing it. */
    assert(!g.kernel_req && !g.kernel_mem);
    memset(&g,0,sizeof(g));g.pin.reader=Reader;g.pin.event=Event;
    g.pin.exclusive_deadline=10;g.pin.scope_sha256[0]=7;g.provenance=1;
    g.step[0]=(struct step){0,33,0}; g.step[1]=(struct step){ERROR_BROKEN_PIPE,0,0};
    g.cancel_effect=TRUE;g.reap_error=ERROR_IO_INCOMPLETE;
}
static void one(enum df_q04_ovl_result_r1 verdict,unsigned starts,unsigned cancels,
    enum df_q04_ovl_state_r1 state) {
    struct df_q04_ovl_raw_r1 out;
    memset(&out,0xa5,sizeof(out));
    assert(df_q04_capture_overlapped_eof_once_r1(&g.ctx,&g.pin,&out)==verdict);
    assert(g.starts==starts && g.cancels==cancels && g.ctx.state==state);
    if(verdict==DF_Q04_OVL_FRAME_RAW_EOF_R1) assert(!memcmp(out.bytes,expected,33));
    else if(verdict!=DF_Q04_OVL_PENDING_HOLD_R1)
        for(unsigned i=0;i<sizeof(out.bytes);i++) assert(out.bytes[i]==0);
    ++cases;
}
int main(void) {
    reset();one(DF_Q04_OVL_FRAME_RAW_EOF_R1,2,0,DF_Q04_OVL_SPENT_R1);
    assert(df_q04_ovl_try_reap_r1(&g.ctx));
    one(DF_Q04_OVL_HOLD_R1,2,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[0].started=ERROR_IO_PENDING;
    g.step[1]=(struct step){ERROR_IO_PENDING,0,ERROR_BROKEN_PIPE};
    one(DF_Q04_OVL_FRAME_RAW_EOF_R1,2,0,DF_Q04_OVL_SPENT_R1);assert(g.waits==2);
    reset();g.provenance=0;one(DF_Q04_OVL_UNBOUND_R1,0,0,DF_Q04_OVL_SPENT_R1);
    reset();g.pin.scope_sha256[0]=0;one(DF_Q04_OVL_UNBOUND_R1,0,0,DF_Q04_OVL_SPENT_R1);assert(!g.calls);
    reset();g.pin.event=Reader;one(DF_Q04_OVL_UNBOUND_R1,0,0,DF_Q04_OVL_SPENT_R1);
    reset();g.pin.exclusive_deadline=1;one(DF_Q04_OVL_DEADLINE_R1,0,0,DF_Q04_OVL_SPENT_R1);
    reset();g.late_at=2;one(DF_Q04_OVL_DEADLINE_R1,0,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[0].started=ERROR_BROKEN_PIPE;one(DF_Q04_OVL_SHORT_R1,1,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[0].n=3;one(DF_Q04_OVL_SHORT_R1,1,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[0].n=34;one(DF_Q04_OVL_EXTRA_R1,1,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[0].n=35;one(DF_Q04_OVL_UNKNOWN_R1,1,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[1]=(struct step){0,1,0};one(DF_Q04_OVL_EXTRA_R1,2,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[1]=(struct step){0,0,0};one(DF_Q04_OVL_UNKNOWN_R1,2,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[1]=(struct step){ERROR_IO_PENDING,1,ERROR_BROKEN_PIPE};
    one(DF_Q04_OVL_UNKNOWN_R1,2,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[1].started=ERROR_PIPE_NOT_CONNECTED;one(DF_Q04_OVL_UNKNOWN_R1,2,0,DF_Q04_OVL_SPENT_R1);
    reset();g.inline_query_bad=TRUE;one(DF_Q04_OVL_UNKNOWN_R1,1,0,DF_Q04_OVL_SPENT_R1);
    reset();g.step[0]=(struct step){ERROR_IO_PENDING,0,WAIT_TIMEOUT};
    g.cancel_effect=0;
    one(DF_Q04_OVL_PENDING_HOLD_R1,1,1,DF_Q04_OVL_KERNEL_PENDING_R1);
    assert(g.kernel_req==&g.ctx.request && g.kernel_mem==g.ctx.raw && g.reaps==1);
    assert(!df_q04_ovl_try_reap_r1(&g.ctx));
    one(DF_Q04_OVL_PENDING_HOLD_R1,1,1,DF_Q04_OVL_KERNEL_PENDING_R1);
    g.reap_error=ERROR_OPERATION_ABORTED;
    assert(df_q04_ovl_try_reap_r1(&g.ctx) && g.ctx.state==DF_Q04_OVL_SPENT_R1);
    assert(g.reaps==3);
    reset();g.step[0]=(struct step){ERROR_IO_PENDING,0,WAIT_TIMEOUT};
    g.reap_success=TRUE;
    one(DF_Q04_OVL_DEADLINE_R1,1,1,DF_Q04_OVL_SPENT_R1);
    reset();g.step[0]=(struct step){ERROR_IO_PENDING,0,ERROR_ACCESS_DENIED};
    g.reap_error=ERROR_ACCESS_DENIED;
    one(DF_Q04_OVL_PENDING_HOLD_R1,1,1,DF_Q04_OVL_KERNEL_PENDING_R1);
    assert(g.kernel_req==&g.ctx.request);
    g.reap_error=ERROR_BROKEN_PIPE;
    assert(df_q04_ovl_try_reap_r1(&g.ctx));
    reset();g.step[1]=(struct step){ERROR_IO_PENDING,0,WAIT_TIMEOUT};
    one(DF_Q04_OVL_PENDING_HOLD_R1,2,1,DF_Q04_OVL_KERNEL_PENDING_R1);
    assert(g.kernel_mem==g.ctx.raw+33 && g.kernel_req==&g.ctx.request);
    g.reap_success=TRUE;
    assert(df_q04_ovl_try_reap_r1(&g.ctx));
    one(DF_Q04_OVL_HOLD_R1,2,1,DF_Q04_OVL_SPENT_R1);
    reset();g.step[0].started=ERROR_IO_PENDING;g.late_at=3;
    g.reap_error=ERROR_OPERATION_ABORTED;
    one(DF_Q04_OVL_DEADLINE_R1,1,1,DF_Q04_OVL_SPENT_R1);assert(g.waits==0);
    reset();g.step[0].started=ERROR_IO_PENDING;g.late_at=4;
    one(DF_Q04_OVL_DEADLINE_R1,1,0,DF_Q04_OVL_SPENT_R1);assert(g.waits==1);
    reset();g.late_at=5;one(DF_Q04_OVL_DEADLINE_R1,2,0,DF_Q04_OVL_SPENT_R1);
    /* Holder retirement: preserve borrows/one-shot and erase only own memory. */
    reset();one(DF_Q04_OVL_FRAME_RAW_EOF_R1,2,0,DF_Q04_OVL_SPENT_R1);
    assert(g.ctx.raw[0]=='E' && g.ctx.request.hEvent==Event);
    assert(df_q04_ovl_retire_private_r1(&g.ctx));
    assert(g.ctx.state==DF_Q04_OVL_SPENT_R1 && g.ctx.reader==Reader &&
           g.ctx.event==Event && g.ctx.deadline==g.pin.exclusive_deadline &&
           g.starts==2 && g.cancels==0 && g.reaps==0);
    for(size_t i=0;i<sizeof(g.ctx.raw);i++) assert(g.ctx.raw[i]==0);
    for(size_t i=0;i<sizeof(g.ctx.request);i++) assert(((const BYTE *)&g.ctx.request)[i]==0);
    one(DF_Q04_OVL_HOLD_R1,2,0,DF_Q04_OVL_SPENT_R1);

    /* Pending refusal: inspect only from synthetic test harness. */
    reset();g.step[0]=(struct step){ERROR_IO_PENDING,0,WAIT_TIMEOUT};
    {
        struct df_q04_ovl_raw_r1 out;
        BYTE data[sizeof(g.ctx.raw)],request[sizeof(g.ctx.request)];
        memset(&out,0xa5,sizeof(out));
        assert(df_q04_capture_overlapped_eof_once_r1(&g.ctx,&g.pin,&out)==
            DF_Q04_OVL_PENDING_HOLD_R1);
        memcpy(data,g.ctx.raw,sizeof(data));
        memcpy(request,&g.ctx.request,sizeof(request));
        assert(!df_q04_ovl_retire_private_r1(&g.ctx));
        assert(!memcmp(data,g.ctx.raw,sizeof(data)) &&
               !memcmp(request,&g.ctx.request,sizeof(request)));
        assert(g.ctx.state==DF_Q04_OVL_KERNEL_PENDING_R1 && g.kernel_mem==g.ctx.raw &&
               g.kernel_req==&g.ctx.request && g.ctx.cancel_requested &&
               g.starts==1 && g.cancels==1 && g.reaps==1);
        memset(&out,0xa5,sizeof(out));
        assert(df_q04_capture_overlapped_eof_once_r1(&g.ctx,&g.pin,&out)==
            DF_Q04_OVL_PENDING_HOLD_R1);
        for(size_t i=0;i<sizeof(out.bytes);i++) assert(out.bytes[i]==0xa5);
        /* The same held request must retire before private erasure is legal. */
        g.reap_error=ERROR_OPERATION_ABORTED;
        assert(df_q04_ovl_try_reap_r1(&g.ctx));
        assert(df_q04_ovl_retire_private_r1(&g.ctx));
        assert(g.ctx.state==DF_Q04_OVL_SPENT_R1 && g.ctx.cancel_requested &&
               g.starts==1 && g.cancels==1 && g.reaps==2);
        ++cases;
    }
    assert(cases==29);
    printf("scoped overlapped EOF lifecycle and holder retirement: %u/29 mock cases\n",cases);
    return 0;
}
