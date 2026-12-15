/* Separate executable, no real channel/roles or runnable protected entry. */
#if !defined(DF_R15_SYNTHETIC_ONLY) || defined(NDEBUG)
#error dedicated synthetic test only
#endif
#include "slot_r15.h"
#include "nc05_server_channel_r1.h"
#include "constants.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifndef _WIN32
#include <openssl/sha.h>
#define PIPE_SERVER_END 1
#define PIPE_TYPE_MESSAGE 4
#define PIPE_READMODE_MESSAGE 2
#define PIPE_NOWAIT 1
#define ERROR_IO_PENDING 997
DWORD tid=1;
ULONGLONG nowtick=100;
BOOL df_nc05_control_hash_r1(const BYTE *p,size_t n,BYTE out[32])
{
    return SHA256(p,n,out)!=NULL;
}
#endif
static struct r15_cut sample;
static struct df_nc05_server_pin_r1 original;
static struct {
    struct df_nc05_server_pin_r1 pin;
    struct df_nc05_rx_r1 rx;
    ULONGLONG limit;
    DWORD owner;
    BOOL ready, loan, quarantine;
} channel;
static int mode, cuts, marks, rejected, retired, closed, q, returned, reads;
static int server_retired, server_quarantine;
static int ep,proc,rd,wr;
static BOOL current(HANDLE h, ULONGLONG limit)
{
    if (returned && mode==4) return FALSE;
    return df_nc05_server_still_current_r1(&channel.pin,h,limit);
}
static BOOL private_handle(HANDLE h) { return h==&ep; }
BOOL df_nc05_protected_server_snapshot_r1(HANDLE h,ULONGLONG limit,struct df_nc05_server_pin_r1 *p)
{
    assert((!h || h==&ep) && limit>=original.deadline);
    memcpy(p,&original,sizeof original);
    return TRUE;
}
void df_nc05_protected_server_retire_r1(BOOL quarantine)
{
    ++server_retired;
    server_quarantine=quarantine;
}
struct df_nc05_rx_r1 *df_nc05_rx_claim_connected_r1(ULONGLONG limit)
{
    assert(channel.ready && !channel.loan);
    if (limit<channel.limit) channel.limit=limit;
    channel.ready=FALSE;
    assert(current(&ep,channel.limit));
    channel.loan=TRUE;
    channel.rx.deadline=channel.limit;
    return &channel.rx;
}
BOOL df_nc05_rx_read_current_r1(HANDLE h,ULONGLONG limit,
    struct df_nc05_native_registration_r1 *out)
{
    assert(h==&ep && channel.loan && current(h,limit));
    *out=original.original;
    if (++reads==2 && mode==2) out->attempt[1]^=1;
    return TRUE;
}
void df_nc05_rx_retire_r1(struct df_nc05_rx_r1 *r,enum df_nc05_rx_disposition_r1 end)
{
    assert(channel.loan && r==&channel.rx && !returned);
    channel.loan=FALSE;
    channel.quarantine=end!=DF_RX_RETIRE;
    ++returned;
}
/* Use the candidate matcher/transfer/handback and the same channel join
 * source; emulate the Win32 I/O primitives locally, never open a pipe. */
static BOOL read_wire(BYTE *p)
{
    memcpy(p,"NC05REQ1",8);
    for (int i=0;i<5;++i) memset(p+8+i*32,i+3+(i!=0),32);
    if (mode==1) p[167]^=1;
    return TRUE;
}
static BOOL finish_io(OVERLAPPED *op,DWORD *got,DWORD budget)
{
    assert(budget>0);
    *got=op==&channel.rx.rd?168u:(mode==3?7u:8u);
    return !(op==&channel.rx.wr && mode==16);
}
#define GetNamedPipeInfo(h,fl,a,b,c) ((void)(h),*(fl)=PIPE_SERVER_END|PIPE_TYPE_MESSAGE,TRUE)
#define GetNamedPipeHandleStateW(h,s,a,b,c,d,e) (*(s)=PIPE_READMODE_MESSAGE,TRUE)
#define ReadFile(h,p,n,x,op) read_wire(p)
#define WriteFile(h,p,n,x,op) TRUE
#define GetLastError() ERROR_IO_PENDING
#define GetOverlappedResultEx(h,op,n,b,f) finish_io(op,n,b)
#define CancelIoEx(h,op) FALSE
#include "rx_r15.c"
#include "channel_join_r15.inc"

BOOL df_nc05_authenticated_held_cut_r15(struct r15_cut *out)
{
    assert(returned==1 && !channel.loan && !channel.quarantine);
    ++cuts;
    if (mode==5 || (mode==10 && cuts==4)) return FALSE;
    *out=sample;
    out->tick=10+cuts;
    if (mode==6) out->identity[0]^=1;
    if (mode==7) out->proof.original.expected.process_id++;
    if (mode==8) out->endpoint=&wr;
    if (mode==9 && cuts==5) out->proof.ticket[0]^=1;
    if (mode==11 && cuts==6) out->tick=10;
    if (mode==12 && cuts==6) out->tick=30;
    if (mode==17 && cuts==2) out->issuer[0]^=1;
    return TRUE;
}
void df_nc05_protected_reject_slot_r1(void)
{
    ++rejected;
    assert(sqlite3_close(sample.proof.session.ledger)==SQLITE_OK);
}
BOOL df_nc05_protected_nc05_only_at_use_r1(void)
{
    assert(cuts==6 && ++marks==1);
    assert(sqlite3_txn_state(sample.proof.session.ledger,"main")==SQLITE_TXN_WRITE);
    return mode!=13;
}
BOOL df_nc05_protected_retire_controller_r1(const BYTE ticket[32],BOOL quarantine,BOOL done)
{
    assert(!memcmp(ticket,sample.proof.ticket,32));
    ++retired; closed=done; q=quarantine;
    return mode!=18; /* Known local effect callback, unknown retirement. */
}
int main(int argc,char **argv)
{
    struct df_nc05_native_registration_r1 *r=&original.original;
    BYTE *fields[]={r->profile,r->schedule,r->release,r->host_epoch,r->attempt,
        r->registration,r->prearmed_observer,r->protected_fixture,sample.identity,
        sample.issuer,sample.executor,sample.custodian,sample.observer,sample.grant_hash};
    struct df_nc05_use_session_r1 *s=&sample.proof.session;
    assert(argc==2);
    mode=atoi(argv[1]);
    r->abi=1;
    r->expected.process_id=31; r->expected.session_id=1;
    r->expected.process_birth.dwLowDateTime=11;
    r->expected.sid_size=12; r->expected.sid[0]=r->expected.sid[1]=1;
    r->expected.sid[7]=5; r->expected.sid[8]=21;
    original.controller_sid_size=12;
    original.controller_sid[0]=original.controller_sid[1]=1;
    original.controller_sid[7]=5; original.controller_sid[8]=22;
    memcpy(r->profile,profile,32); memcpy(r->schedule,schedule,32);
    for (int i=2;i<14;++i) memset(fields[i],i+1,32);
    sample.proof.original=*r;
    sample.proof.ticket[0]=9;
    sample.endpoint=&ep;
    s->generation=7;s->not_before=10;s->expires=30;
    memcpy(s->binding,binding,32);
    assert(sqlite3_open_v2("fixture.db",&s->ledger,SQLITE_OPEN_READWRITE,NULL)==SQLITE_OK);
    channel.rx.pipe=&ep; channel.rx.rd.hEvent=&rd;channel.rx.wr.hEvent=&wr;
    channel.owner=GetCurrentThreadId();
    channel.limit=GetTickCount64()+2000;
    original.executor=&proc;original.deadline=channel.limit;
    assert(df_nc05_server_begin_r1(channel.limit,&channel.pin)==TRUE);
    assert(current(NULL,channel.limit) && current(&ep,channel.limit));
    channel.ready=TRUE;
    receive_then_join_r15();
    df_nc05_server_end_r1(channel.quarantine);
    assert(returned==1 && !channel.loan && channel.quarantine==(mode>=4));
    assert(server_retired==1 && server_quarantine==(mode>=4));
    if (!rejected && !retired) assert(sqlite3_close(s->ledger)==SQLITE_OK);
    if (retired) assert(closed==TRUE);
    assert(marks==(mode==0 || mode==13 || mode==18));
    assert(rejected==((mode>=6 && mode<=8) || mode==17));
    assert(retired==(mode==0 || (mode>=9 && mode<=15) || mode==18));
    assert(q==(retired && mode!=0 && mode!=18));
    assert((cuts==0)==((mode>=1 && mode<=4) || mode==16));
    { int saved=cuts; assert(df_nc05_join_r15()==FALSE && cuts==saved); }
    puts("R15_SYNTHETIC_HOLD");
    return 0;
}
