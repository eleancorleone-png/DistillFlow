#include "observer_r16.h"
/* Private admission-side validation for the existing read-only sampler.
 * No PID lookup, handle creation/transfer, role execution or publication.
 * Membership is sampled BEFORE exit; a terminated process need not still
 * be listed in the job. The owner must retain the exact references. */
typedef struct df_q04_held_cut_input_r1 Held;
static volatile LONG phase;
static Held saved;
static ULONGLONG start, end;
#if defined(_MSC_VER)
static __declspec(thread) BOOL owner;
#else
static _Thread_local BOOL owner;
#endif

static BOOL kept(HANDLE h) {
    DWORD flags=0;
    return (ULONG_PTR)h > 0 && (ULONG_PTR)h < (ULONG_PTR)-16 &&
        GetHandleInformation(h,&flags) && !(flags & HANDLE_FLAG_INHERIT);
}
static BOOL window(void) {
    ULONGLONG now=GetTickCount64();
    return now>=start && now<end && owner==TRUE;
}
BOOL df_q04_observer_bind_r16(const Held *h, ULONGLONG deadline) {
    static const unsigned char zero[32]={0};
    size_t i,j;
    if (InterlockedCompareExchange(&phase,1,0)!=0) return FALSE;
    start=GetTickCount64();
    end=deadline;
    owner=TRUE; /* live thread-local state does not follow recycled TIDs */
    if (!h || !window() || !kept(h->borrowed_job) ||
        !memcmp(h->binding.attempt,zero,32) ||
        !memcmp(h->binding.manifest,zero,32) ||
        !memcmp(h->binding.source,zero,32)) return FALSE;
    for (i=0;i<DF_Q04_NC05_TERMINAL_ROWS;i++) {
        const struct df_q04_obs_process_pin *p=&h->process[i];
        HANDLE a=p->borrowed_process;
        FILETIME birth,death,kernel,user;
        BOOL member=FALSE;
        if (!kept(a) || !p->expected_pid || !p->expected_creation_filetime ||
            GetProcessId(a)!=p->expected_pid ||
            !GetProcessTimes(a,&birth,&death,&kernel,&user) ||
            df_q04_obs_filetime(birth)!=p->expected_creation_filetime ||
            !IsProcessInJob(a,h->borrowed_job,&member) || !member ||
            WaitForSingleObject(a,0)!=WAIT_TIMEOUT) return FALSE;
        for(j=0;j<i;j++) if (h->process[j].expected_pid==p->expected_pid) return FALSE;
    }
    if (!window()) return FALSE;
    saved=*h;
    return InterlockedCompareExchange(&phase,2,1)==1;
}
enum df_q04_cut_hold_r1 df_q04_observer_finish_r16(
        const Held *h, struct df_q04_private_cut_r1 *out) {
    struct df_q04_private_cut_r1 result;
    size_t i;
    LONG old=InterlockedExchange(&phase,3);
    if (!out) return DF_Q04_CUT_HOLD_INPUT;
    memset(out,0,sizeof *out);
    out->sample_status=DF_Q04_OBS_HOLD_INPUT;
    if (old!=2 || !window() || !h || !kept(saved.borrowed_job) ||
        h->borrowed_job!=saved.borrowed_job ||
        memcmp(h->binding.source,saved.binding.source,32) ||
        memcmp(h->binding.manifest,saved.binding.manifest,32) ||
        memcmp(h->binding.attempt,saved.binding.attempt,32)) return DF_Q04_CUT_HOLD_INPUT;
    for (i=0;i<DF_Q04_NC05_TERMINAL_ROWS;i++) {
        const struct df_q04_obs_process_pin *p=&h->process[i], *q=&saved.process[i];
        if (p->borrowed_process!=q->borrowed_process ||
            p->expected_pid!=q->expected_pid ||
            p->expected_creation_filetime!=q->expected_creation_filetime ||
            !kept(q->borrowed_process) ||
            WaitForSingleObject(q->borrowed_process,0)!=WAIT_OBJECT_0)
            return DF_Q04_CUT_HOLD_SAMPLE;
    }
    if (df_q04_observer_private_cut_r1(&saved,&result)!=DF_Q04_CUT_HOLD_PRIVATE_BYTES_ONLY ||
        !window()) return DF_Q04_CUT_HOLD_SAMPLE;
    *out=result;
    return DF_Q04_CUT_HOLD_PRIVATE_BYTES_ONLY;
}
