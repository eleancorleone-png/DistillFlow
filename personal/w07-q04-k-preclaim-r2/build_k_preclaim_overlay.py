"""Generate frozen K/adapter join with a holder-local pre-claim check."""
import hashlib
from pathlib import Path
import sys

BASE = "1234ccd76c5fedf774da27c6460ad84122a88b74"
ADAPTER = "9d2e5610b1f43089ad52db0cfa5e333f49c3a29d"
K = "87a5d0fb27641495713fffb0e64bb210f2ad36b9"

LOCAL = r'''
static BOOL preclaim_retained(HANDLE h) {
    DWORD flags=0;
    return held(h) && GetHandleInformation(h,&flags) &&
           (flags & HANDLE_FLAG_INHERIT)==0;
}

static BOOL preclaim_zero(const void *p,size_t n) {
    const BYTE *b=(const BYTE *)p;
    size_t i;
    BYTE any=0;
    for(i=0;i<n;++i) any=(BYTE)(any | b[i]);
    return any==0;
}

static BOOL preclaim_local_locked(const struct df_q04_k_preclaim_r2 *r,
    struct df_q04_k_pr44_holder_r1 *h,
    const struct df_q04_k_capture_pin_r1 *p) {
    const struct df_q04_ovl_pin_r1 *q=h->exact_overlapped_pin;
    DWORD pipe_flags=0;
    ULONGLONG now=GetTickCount64(),deadline=p->exclusive_deadline;
    if(!now || now>=deadline || deadline-now>=INFINITE ||
       h->spent!=0 || h->context.state!=DF_Q04_OVL_UNUSED_R1 ||
       !preclaim_zero(&h->context,sizeof(h->context)) ||
       !preclaim_zero(&h->private_sample,sizeof(h->private_sample)) ||
       r->k.reader!=h || r->k.exact_pin!=p || h->exact_k_pin!=p ||
       !q || q->reader!=p->borrowed_stdout_read || q->event==q->reader ||
       q->exclusive_deadline!=deadline || !exact_scope(p->scope_sha256,q->scope_sha256) ||
       q->reader==p->process.borrowed_process || q->event==p->process.borrowed_process ||
       q->reader==r->registered_reader || q->event==r->registered_event ||
       !preclaim_retained(q->reader) || !preclaim_retained(q->event) ||
       !preclaim_retained(r->registered_reader) || !preclaim_retained(r->registered_event) ||
       !CompareObjectHandles(q->reader,r->registered_reader) ||
       !CompareObjectHandles(q->event,r->registered_event) ||
       CompareObjectHandles(q->reader,q->event) ||
       GetFileType(q->reader)!=FILE_TYPE_PIPE ||
       GetNamedPipeInfo(q->reader,&pipe_flags,NULL,NULL,NULL)!=TRUE ||
       (pipe_flags & PIPE_TYPE_MESSAGE)!=0)
        return FALSE;
    /* Do not infer overlapped access, event mode/ownership, writer closure,
     * durable authorization or kernel availability from this. */
    now=GetTickCount64();
    return now && now<deadline && deadline-now<INFINITE;
}
'''

def pinned(data, sha):
    head=f"blob {len(data)}\0".encode("ascii")
    if hashlib.sha1(head+data).hexdigest()!=sha:
        raise ValueError("pinned source Git blob mismatch")


def generate(base, frozen, adapter):
    pinned(base,BASE)
    pinned(frozen,K)
    pinned(adapter,ADAPTER)
    ns={"__name__": "frozen_overlay"}
    exec(compile(base,"frozen_build_k_context_overlay.py","exec"),ns)
    once=ns["once"]
    src=ns["generate"](frozen).decode("ascii")
    src=once(src,'#include "q04_k_context_capture_r1.h"',
                 '#include "q04_k_preclaim_r2.h"')
    src=once(src,"static BOOL held(HANDLE h) {",
                 "static BOOL k_held(HANDLE h) {")
    src=once(src,"!held(pin->process.borrowed_process) || !held(pin->borrowed_stdout_read)",
                 "!k_held(pin->process.borrowed_process) || !k_held(pin->borrowed_stdout_read)")
    src=once(src,"enum df_q04_k_result_r1 df_q04_k_capture_context_once_r1(\n"
        "    struct df_q04_k_context_r1 *ctx,const struct df_q04_k_capture_pin_r1 *pin,\n"
        "    struct df_q04_k_private_sample_r1 *out) {",
        LOCAL+'''
enum df_q04_k_result_r1 df_q04_k_capture_context_preclaim_once_r2(
    struct df_q04_k_preclaim_r2 *r,const struct df_q04_k_capture_pin_r1 *pin,
    struct df_q04_k_private_sample_r1 *out) {
    struct df_q04_k_context_r1 *ctx=r?&r->k:NULL;
    BOOL reserved=FALSE;''')
    src=once(src,"    if(!out || (pin && !context_disjoint(out,sizeof(*out),pin,sizeof(*pin))) ||",
        '''    if(r && (!context_disjoint(out,sizeof(*out),r,sizeof(*r)) ||
       (pin && !context_disjoint(pin,sizeof(*pin),r,sizeof(*r))))) return status;
    if(!out || (pin && !context_disjoint(out,sizeof(*out),pin,sizeof(*pin))) ||''')
    src=once(src,"        reader=ctx->reader;\n",
        '''        reader=ctx->reader;
        if(reader && !context_disjoint(reader,sizeof(*reader),r,sizeof(*r))) return status;
''')
    src=once(src,"        if(reader) transport=reader->exact_overlapped_pin;\n",
        '''        if(reader) transport=reader->exact_overlapped_pin;
        if(transport && !context_disjoint(transport,sizeof(*transport),r,sizeof(*r))) return status;
''')
    src=once(src,"    permits=df_q04_k_claim_capture_once_context_r1(ctx,pin,&before);",
        '''    if(!enter(reader)) { status=DF_Q04_K_HOLD_R1; goto done; }
    reserved=TRUE;
    if(!preclaim_local_locked(r,reader,pin)) {
        status=DF_Q04_K_BOUND_UNAVAILABLE_R1; goto done;
    }
    permits=df_q04_k_claim_capture_once_context_r1(ctx,pin,&before);''')
    src=once(src,"    observed=df_q04_k_pr44_read_once_r1(reader,pin,raw,DF_Q04_K_LIMIT_R1,&n);",
        '''    if(!preclaim_local_locked(r,reader,pin)) {
        status=DF_Q04_K_BOUND_UNAVAILABLE_R1; goto done;
    }
    observed=read_locked(reader,pin,raw,DF_Q04_K_LIMIT_R1,&n);''')
    src=once(src,"done:\n    SecureZeroMemory(raw,sizeof(raw));",
                 "done:\n    if(reserved) leave(reader);\n    SecureZeroMemory(raw,sizeof(raw));")
    return adapter+b"\n"+src.encode("ascii")


def main(argv):
    if len(argv)!=5:
        raise SystemExit("usage: build_k_preclaim_overlay.py <frozen-base-generator.py> "
            "<frozen-K.c> <frozen-R2-adapter.c> <new-generated.c>")
    data=generate(*(Path(arg).read_bytes() for arg in argv[1:4]))
    with Path(argv[4]).open("xb") as f:
        f.write(data)
    print("Q04_K_PRECLAIM_OVERLAY sha256="+hashlib.sha256(data).hexdigest())


if __name__=="__main__":
    main(sys.argv)

