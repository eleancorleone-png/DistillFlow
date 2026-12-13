#include "q04_overlapped_eof_r1.h"
#include <string.h>

enum part_result { PART_UNKNOWN,PART_DATA,PART_EOF,PART_EXPIRED,PART_PENDING };

static BOOL held(HANDLE h) {
    const ULONG_PTR n=(ULONG_PTR)h;
    return n && n<(ULONG_PTR)-16;
}
static BOOL nonzero(const BYTE *p) {
    unsigned i; BYTE v=0;
    for(i=0;i<32;i++) v|=p[i];
    return v!=0;
}
static DWORD remaining(ULONGLONG end) {
    const ULONGLONG now=GetTickCount64();
    return now<end && end-now<INFINITE ? (DWORD)(end-now) : 0;
}

BOOL df_q04_ovl_try_reap_r1(struct df_q04_ovl_context_r1 *ctx) {
    DWORD n=0,error;
    if(!ctx) return FALSE;
    if(ctx->state==DF_Q04_OVL_UNUSED_R1 || ctx->state==DF_Q04_OVL_SPENT_R1)
        return TRUE;
    if(ctx->state!=DF_Q04_OVL_KERNEL_PENDING_R1) return FALSE;
    if(!GetOverlappedResult(ctx->reader,&ctx->request,&n,FALSE)) {
        error=GetLastError();
        /* Unexpected failure, ERROR_IO_INCOMPLETE, invalid handle, etc. do
         * not by themselves prove that the kernel released the buffer. */
        if(error!=ERROR_OPERATION_ABORTED && error!=ERROR_BROKEN_PIPE)
            return FALSE;
    }
    ctx->state=DF_Q04_OVL_SPENT_R1;
    return TRUE;
}

static enum part_result abandon(struct df_q04_ovl_context_r1 *ctx,
    enum part_result terminal_failure) {
    if(!ctx->cancel_requested) {
        ctx->cancel_requested=TRUE;
        /* CancelIoEx success, failure, or ERROR_NOT_FOUND do not prove
         * completion. Only the same request's confirmed result can retire. */
        (void)CancelIoEx(ctx->reader,&ctx->request);
    }
    return df_q04_ovl_try_reap_r1(ctx)?terminal_failure:PART_PENDING;
}

static enum part_result read_part(struct df_q04_ovl_context_r1 *ctx,
    DWORD offset,DWORD capacity,DWORD *got) {
    DWORD error,budget;
    if(ctx->state!=DF_Q04_OVL_SPENT_R1) return PART_PENDING;
    if(!remaining(ctx->deadline)) return PART_EXPIRED;
    memset(&ctx->request,0,sizeof(ctx->request));
    ctx->request.hEvent=ctx->event;
    *got=0;
    /* ctx and its buffer stay live for the entire request, even across
     * failed waits. Never use a K stack span as the kernel buffer. */
    ctx->state=DF_Q04_OVL_KERNEL_PENDING_R1;
    if(ReadFile(ctx->reader,ctx->raw+offset,capacity,NULL,&ctx->request)) {
        ctx->state=DF_Q04_OVL_SPENT_R1; /* documented immediate completion */
        if(!GetOverlappedResult(ctx->reader,&ctx->request,got,FALSE)) return PART_UNKNOWN;
        return remaining(ctx->deadline)?PART_DATA:PART_EXPIRED;
    }
    error=GetLastError();
    if(error!=ERROR_IO_PENDING) {
        ctx->state=DF_Q04_OVL_SPENT_R1; /* no request was left pending */
        if(!remaining(ctx->deadline)) return PART_EXPIRED;
        return error==ERROR_BROKEN_PIPE?PART_EOF:PART_UNKNOWN;
    }
    budget=remaining(ctx->deadline);
    if(!budget) return abandon(ctx,PART_EXPIRED);
    if(GetOverlappedResultEx(ctx->reader,&ctx->request,got,budget,FALSE)) {
        ctx->state=DF_Q04_OVL_SPENT_R1;
        return remaining(ctx->deadline)?PART_DATA:PART_EXPIRED;
    }
    error=GetLastError();
    if(error==ERROR_BROKEN_PIPE || error==ERROR_OPERATION_ABORTED) {
        ctx->state=DF_Q04_OVL_SPENT_R1;
        if(!remaining(ctx->deadline)) return PART_EXPIRED;
        return error==ERROR_BROKEN_PIPE&&!*got?PART_EOF:PART_UNKNOWN;
    }
    if(error==WAIT_TIMEOUT || !remaining(ctx->deadline)) return abandon(ctx,PART_EXPIRED);
    return abandon(ctx,PART_UNKNOWN);
}

static enum df_q04_ovl_result_r1 hold_for(enum part_result p) {
    if(p==PART_EXPIRED) return DF_Q04_OVL_DEADLINE_R1;
    if(p==PART_PENDING) return DF_Q04_OVL_PENDING_HOLD_R1;
    return DF_Q04_OVL_UNKNOWN_R1;
}

enum df_q04_ovl_result_r1 df_q04_capture_overlapped_eof_once_r1(
    struct df_q04_ovl_context_r1 *ctx,const struct df_q04_ovl_pin_r1 *pin,
    struct df_q04_ovl_raw_r1 *out) {
    enum part_result p;
    DWORD n;
    if(!ctx || !out) return DF_Q04_OVL_HOLD_R1;
    if(ctx->state==DF_Q04_OVL_KERNEL_PENDING_R1) return DF_Q04_OVL_PENDING_HOLD_R1;
    /* Caller-owned distinct private memory, not ctx nor an active request. */
    SecureZeroMemory(out,sizeof(*out));
    if(ctx->state!=DF_Q04_OVL_UNUSED_R1) return DF_Q04_OVL_HOLD_R1;
    ctx->state=DF_Q04_OVL_SPENT_R1;
    if(!pin || !held(pin->reader) || !held(pin->event) || pin->reader==pin->event ||
       !nonzero(pin->scope_sha256)) return DF_Q04_OVL_UNBOUND_R1;
    if(!remaining(pin->exclusive_deadline)) return DF_Q04_OVL_DEADLINE_R1;
    if(df_q04_ovl_claim_existing_transport_r1(pin,ctx)!=TRUE) return DF_Q04_OVL_UNBOUND_R1;
    ctx->reader=pin->reader;ctx->event=pin->event;ctx->deadline=pin->exclusive_deadline;

    p=read_part(ctx,0,DF_Q04_OVL_CAP_R1,&n);
    if(p==PART_EOF) return DF_Q04_OVL_SHORT_R1;
    if(p!=PART_DATA) return hold_for(p);
    if(n>DF_Q04_OVL_CAP_R1) return DF_Q04_OVL_UNKNOWN_R1;
    if(n>DF_Q04_OVL_FRAME_R1) return DF_Q04_OVL_EXTRA_R1;
    if(n<DF_Q04_OVL_FRAME_R1) return DF_Q04_OVL_SHORT_R1;

    /* One disjoint-byte trailer probe. Across both physical reads the
     * completed byte total never exceeds 34; any trailer is rejected.
     * Success with 0 bytes is not EOF, and no short read is retried. */
    p=read_part(ctx,DF_Q04_OVL_FRAME_R1,1,&n);
    if(p==PART_DATA) return n==1?DF_Q04_OVL_EXTRA_R1:DF_Q04_OVL_UNKNOWN_R1;
    if(p!=PART_EOF) return hold_for(p);
    if(!remaining(ctx->deadline)) return DF_Q04_OVL_DEADLINE_R1;
    memcpy(out->bytes,ctx->raw,sizeof(out->bytes));
    return DF_Q04_OVL_FRAME_RAW_EOF_R1;
}

BOOL df_q04_ovl_retire_private_r1(struct df_q04_ovl_context_r1 *ctx) {
    if(!ctx || ctx->state!=DF_Q04_OVL_SPENT_R1) return FALSE;
    SecureZeroMemory(ctx->raw,sizeof(ctx->raw));
    SecureZeroMemory(&ctx->request,sizeof(ctx->request));
    return TRUE;
}
