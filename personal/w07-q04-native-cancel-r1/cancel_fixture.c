/* One hosted synthetic read; never ship this fixture-only claim. */
#define main q04_archived_runner_not_used
#define df_q04_ovl_claim_existing_transport_r1 archived_local_fixture_claim
#include "test_overlapped_win.c"
#undef df_q04_ovl_claim_existing_transport_r1
#undef main
#include "q04_k_pr44_adapter_r1.h"

/* Fixed addresses persist on failures; no frees or closes on an unresolved
 * retention cut. An inconclusive disposable process exit is NOT evidence
 * of normal holder retirement. */
static struct df_q04_k_pr44_holder_r1 owner;
static struct df_q04_k_capture_pin_r1 kpin;
static struct fixture *bound;
static volatile LONG claim_calls;

BOOL df_q04_ovl_claim_existing_transport_r1(const struct df_q04_ovl_pin_r1 *pin,
    const struct df_q04_ovl_context_r1 *ctx) {
    const LONG n=InterlockedIncrement(&claim_calls);
    return n==1 && bound && pin==&bound->pin && ctx==&owner.context &&
        bound->writer && bound->allow_open_writer_for_timeout &&
        archived_local_fixture_claim(pin,ctx);
}

static int run_once(void) {
    struct fixture *f=NULL;
    FILETIME born,exit_time,kernel,user;
    HANDLE process=NULL;
    BYTE raw[DF_Q04_K_LIMIT_R1];
    DWORD got=99,complete_bytes=99,terminal_error;
    enum df_q04_k_read_r1 result;
    ULONGLONG started,elapsed;
    BOOL was_pending;
    CHECK(setup(&f));
    CHECK(f->ctx->state==DF_Q04_OVL_UNUSED_R1 && HeapFree(GetProcessHeap(),0,f->ctx));
    f->ctx=&owner.context;
    bound=active=f;
    f->enabled=TRUE;
    f->allow_open_writer_for_timeout=TRUE; /* fixture cancellation only */
    memset(f->pin.scope_sha256,0x61,sizeof(f->pin.scope_sha256));
    CHECK(DuplicateHandle(GetCurrentProcess(),GetCurrentProcess(),GetCurrentProcess(),&process,
              PROCESS_QUERY_LIMITED_INFORMATION|SYNCHRONIZE,FALSE,0));
    CHECK(GetProcessTimes(process,&born,&exit_time,&kernel,&user));
    kpin.process.borrowed_process=process;
    kpin.process.expected_pid=GetCurrentProcessId();
    kpin.process.expected_creation_filetime=df_q04_obs_filetime(born);
    kpin.borrowed_stdout_read=f->pin.reader;
    memcpy(kpin.scope_sha256,f->pin.scope_sha256,sizeof(kpin.scope_sha256));
    owner.exact_k_pin=&kpin;
    owner.exact_overlapped_pin=&f->pin;
    memset(raw,0xA5,sizeof(raw));
    started=GetTickCount64();
    kpin.exclusive_deadline=f->pin.exclusive_deadline=started+700;
    /* Empty local pipe; one read attempt, no completion injection or retry. */
    result=df_q04_k_pr44_read_once_r1(&owner,&kpin,raw,(DWORD)sizeof(raw),&got);
    elapsed=GetTickCount64()-started;
    CHECK(result==DF_Q04_K_IO_UNKNOWN_R1 && got==0 && bytes_are(raw,sizeof(raw),0xA5));
    CHECK(owner.spent==1 && owner.operation_busy==0 && claim_calls==1 && f->consumed &&
          owner.context.cancel_requested && elapsed>=650);
    CHECK(owner.context.reader==f->pin.reader && owner.context.event==f->pin.event);
    was_pending=owner.context.state==DF_Q04_OVL_KERNEL_PENDING_R1;
    CHECK(was_pending || owner.context.state==DF_Q04_OVL_SPENT_R1);
    printf("Q04_R2_CANCEL_CUT returned=%s cancel_call=1\n",was_pending?"KERNEL_PENDING":"SPENT");
    fflush(stdout);
    if(was_pending) {
        CHECK(!df_q04_k_pr44_retire_after_private_disposition_r1(&owner));
        CHECK(WaitForSingleObject(f->pin.event,2000)==WAIT_OBJECT_0);
    }
    SetLastError(ERROR_SUCCESS);
    CHECK(!GetOverlappedResultEx(f->pin.reader,&owner.context.request,&complete_bytes,0,FALSE));
    terminal_error=GetLastError();
    CHECK(terminal_error==ERROR_OPERATION_ABORTED);
    CHECK(df_q04_k_pr44_try_reap_once_cut_r1(&owner));
    CHECK(owner.context.state==DF_Q04_OVL_SPENT_R1 && owner.operation_busy==0 &&
          owner.context.request.hEvent==f->pin.event);
    CHECK(df_q04_k_pr44_retire_after_private_disposition_r1(&owner));
    CHECK(bytes_are(owner.context.raw,sizeof(owner.context.raw),0) &&
          bytes_are((const BYTE *)&owner.context.request,sizeof(owner.context.request),0) &&
          bytes_are(owner.private_sample.bytes,sizeof(owner.private_sample.bytes),0));
    CHECK(close_writer(f,NULL,0) && CloseHandle(f->pin.reader) && CloseHandle(f->pin.event) && CloseHandle(process));
    bound=active=NULL;
    CHECK(HeapFree(GetProcessHeap(),0,f));
    printf("Q04_R2_CANCEL_RESULT initially_pending=%u terminal_error=%lu cleanup=verified native_attempts=1 production_ports_bound=0\n",
         (unsigned)was_pending,(unsigned long)terminal_error);
    return 1;
}
int main(void) { return run_once()?0:1; }
