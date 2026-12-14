/* Personal NC05 lifecycle only. Private single-thread controller. No effects.
 * No callbacks supplied at runtime. Never run a test source in a release. */
#include "nc05_server_channel_r1.h"
#include <string.h>

typedef struct df_nc05_server_pin_r1 Pin;
/* Mandatory static dependencies, intentionally not defined here.
 * Source owns immutable loans through dedicated process exit, including
 * failed/partial reads. Reauthenticate independently on EVERY call per
 * nc05_server_channel_r1.h, including actual endpoint and uninterrupted
 * custody when endpoint is non-null. No admission, grant or consumption.
 * On first call and all refreshes return the same zero-initialized snapshot
 * including the original shortened expiry. limit bounds this call only.
 * Retire records uncertainty independently; never recycle loans or actions.
 * No provider reentry. No end callback if first snapshot never succeeded. */
extern BOOL df_nc05_protected_server_snapshot_r1(HANDLE endpoint, ULONGLONG limit, Pin *out);
extern void df_nc05_protected_server_retire_r1(BOOL quarantine);

enum { FRESH=0, BUSY, HELD, SPENT };
static volatile LONG phase, poison;
static DWORD owner;
/* A thread id alone may be recycled after thread exit. The owner has a
 * non-transferable per-thread marker; a replacement thread begins clear.
 * No DLL unload, fiber transfer, thread-pool lease or teardown callback.
 * If the owner dies, the provider retains everything through process exit. */
#if defined(_MSC_VER)
static __declspec(thread) BOOL holds_lease;
#else
static _Thread_local BOOL holds_lease;
#endif
static Pin original;
static Pin *address;
static HANDLE endpoint;
static ULONGLONG cutoff;
static BOOL preflight;
static BOOL stopped(void) { return InterlockedCompareExchange(&poison,0,0)!=0; }
static BOOL usable(ULONGLONG limit) {
    ULONGLONG now=GetTickCount64();
    return now<limit && limit-now<=2000u;
}
static BOOL shaped(const Pin *p) {
    const struct df_nc05_native_registration_r1 *r=&p->original;
    const struct df_nc05_native_identity_r1 *a=&r->expected;
    static const BYTE zero[32]={0};
    const BYTE *pins[]={r->profile,r->schedule,r->release,r->host_epoch,
        r->attempt,r->registration,r->prearmed_observer,r->protected_fixture};
    size_t i;
    for(i=0;i<sizeof(pins)/sizeof(*pins);i++) if(!memcmp(pins[i],zero,32)) return FALSE;
    return r->abi==DF_NC05_NATIVE_ABI_R1 && a->process_id && a->session_id &&
        (a->process_birth.dwLowDateTime || a->process_birth.dwHighDateTime) &&
        p->executor && p->executor!=INVALID_HANDLE_VALUE &&
        a->sid_size>=8 && a->sid_size<=sizeof a->sid &&
        a->sid_size==8u+4u*a->sid[1] && a->sid[0]==1 &&
        p->controller_sid_size>=8 && p->controller_sid_size<=sizeof p->controller_sid &&
        p->controller_sid_size==8u+4u*p->controller_sid[1] && p->controller_sid[0]==1 &&
        (a->sid_size!=p->controller_sid_size ||
         memcmp(a->sid,p->controller_sid,a->sid_size)!=0);
}
BOOL df_nc05_server_begin_r1(ULONGLONG limit, Pin *out) {
    if(InterlockedCompareExchange(&phase,BUSY,FRESH)!=FRESH) {
        InterlockedExchange(&poison,1); return FALSE;
    }
    owner=GetCurrentThreadId();
    if(!owner || !out || stopped() || !usable(limit) ||
       df_nc05_protected_server_snapshot_r1(NULL,limit,&original)!=TRUE) {
        InterlockedExchange(&phase,SPENT); return FALSE;
    }
    cutoff=original.deadline;
    if(!shaped(&original) || cutoff>limit || !usable(cutoff) || stopped()) {
        InterlockedExchange(&phase,SPENT);
        df_nc05_protected_server_retire_r1(TRUE); return FALSE;
    }
    holds_lease=TRUE;
    address=out;
    memcpy(out,&original,sizeof original);
    InterlockedExchange(&phase,HELD);
    return TRUE;
}
BOOL df_nc05_server_still_current_r1(const Pin *p, HANDLE h, ULONGLONG limit) {
    Pin fresh;
    BOOL ok;
    if(InterlockedCompareExchange(&phase,BUSY,HELD)!=HELD) {
        InterlockedExchange(&poison,1); return FALSE;
    }
    memset(&fresh,0,sizeof fresh);
    ok=holds_lease && !stopped() && GetCurrentThreadId()==owner && p==address &&
        !memcmp(p,&original,sizeof original) && limit<=cutoff && usable(limit) &&
        h!=INVALID_HANDLE_VALUE && h!=original.executor &&
        (!h ? !preflight : (preflight && (!endpoint || endpoint==h))) &&
        df_nc05_protected_server_snapshot_r1(h,limit,&fresh)==TRUE &&
        !memcmp(&fresh,&original,sizeof original) && !memcmp(p,&original,sizeof original) &&
        usable(limit) && !stopped();
    if(ok) { preflight=TRUE; endpoint=h; cutoff=limit; }
    else InterlockedExchange(&poison,1);
    InterlockedExchange(&phase,HELD);
    return ok;
}
void df_nc05_server_end_r1(BOOL quarantine) {
    if(!holds_lease || GetCurrentThreadId()!=owner ||
       InterlockedCompareExchange(&phase,SPENT,HELD)!=HELD) {
        InterlockedExchange(&poison,1); return;
    }
    holds_lease=FALSE;
    df_nc05_protected_server_retire_r1(quarantine!=FALSE || stopped() ||
        !endpoint || !usable(cutoff) ||
        memcmp(address,&original,sizeof original)!=0);
}
