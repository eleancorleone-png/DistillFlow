/* Private controller image ONLY. Sole static inclusion of nc05_tail_r1.inc.
   Requires the unchanged fe6cc705 nc05_at_use_r1.{c,h} call sequence.
   No runtime loader, fallback, dispatch parameters, registry or DB calls
   here. Link closure must exclude untrusted in-process callers and unload.
   Only the successful TLS claimant ever reads/writes g. Wrong threads do
   not access it, even on TID reuse. A dead owner strands the process:
   independent outer history remains unresolved, never reset or takeover. */
#include "nc05_guard_ports_r1.h"
#include <string.h>
enum guard_phase { G_ENTER, G_READY, G_CHECKING, G_BLOCKED, G_SPENT,
                   G_FINISHED, G_LEAVING, G_RETIRED, G_QUARANTINE };
static volatile LONG claimed_once;
#if defined(_MSC_VER)
static __declspec(thread) BOOL slot_owner;
#else
static _Thread_local BOOL slot_owner;
#endif
static struct guard_state {
    struct df_nc05_use_session_r1 snap;
    struct df_nc05_native_registration_r1 reg;
    struct df_nc05_native_identity_r1 id;
    const struct df_nc05_use_session_r1 *address;
    BYTE ticket[32];
    int64_t last, consumed;
    unsigned reads;
    enum guard_phase phase;
} g;

static BOOL guarded_nonzero(const BYTE v[32])
{
    static const BYTE zero[32] = {0};
    return memcmp(v, zero, 32) != 0;
}
static BOOL same_id_guard(const struct df_nc05_native_identity_r1 *a,
                          const struct df_nc05_native_identity_r1 *b)
{
    DWORD n = a->sid_size;
    DWORD i;
    if (!a->process_id || !a->session_id || n < 8u || n > sizeof(a->sid) ||
        a->sid[0] != 1 || n != 8u + 4u * (DWORD)a->sid[1] ||
        !(a->process_birth.dwHighDateTime || a->process_birth.dwLowDateTime))
        return FALSE;
    for (i = n; i < sizeof(a->sid); ++i) if (a->sid[i] != 0) return FALSE;
#define GUARD_LUID(x) (a->x.LowPart == b->x.LowPart && a->x.HighPart == b->x.HighPart)
    return a->process_id == b->process_id && a->session_id == b->session_id &&
        n == b->sid_size && !memcmp(a->sid,b->sid,sizeof(a->sid)) &&
        GUARD_LUID(token_id) && GUARD_LUID(authentication_id) && GUARD_LUID(modified_id) &&
        a->process_birth.dwHighDateTime == b->process_birth.dwHighDateTime &&
        a->process_birth.dwLowDateTime == b->process_birth.dwLowDateTime;
#undef GUARD_LUID
}
static BOOL same_reg_guard(const struct df_nc05_native_registration_r1 *a,
                           const struct df_nc05_native_registration_r1 *b)
{
#define GUARD_PIN(x) (guarded_nonzero(a->x) && !memcmp(a->x,b->x,32))
    return a->abi == DF_NC05_NATIVE_ABI_R1 && b->abi == a->abi &&
        same_id_guard(&a->expected,&b->expected) &&
        GUARD_PIN(profile) && GUARD_PIN(schedule) && GUARD_PIN(release) &&
        GUARD_PIN(host_epoch) && GUARD_PIN(attempt) && GUARD_PIN(registration) &&
        GUARD_PIN(prearmed_observer) && GUARD_PIN(protected_fixture);
#undef GUARD_PIN
}
static BOOL still_same(const struct df_nc05_use_session_r1 *s)
{
    return s != NULL && s == g.address && s->ledger == g.snap.ledger &&
        !memcmp(s->binding,g.snap.binding,32) && s->generation == g.snap.generation &&
        s->not_before == g.snap.not_before && s->expires == g.snap.expires;
}
static BOOL tick_ok(int64_t tick, const struct df_nc05_use_session_r1 *s)
{
    return tick >= s->not_before && tick < s->expires;
}
BOOL df_nc05_control_enter_r1(const struct df_nc05_native_registration_r1 *r,
    const struct df_nc05_native_identity_r1 *id, struct df_nc05_use_session_r1 *s)
{
    struct df_nc05_guard_proof_r1 p = {0};
    int64_t now;
    if (InterlockedCompareExchange(&claimed_once,1,0) != 0) return FALSE;
    if (!r || !id || !s || !same_id_guard(id,&r->expected)) return FALSE;
    if (df_nc05_protected_acquire_slot_r1(&p) != TRUE) return FALSE;
    if (!same_reg_guard(&p.original,r) || !same_id_guard(id,&p.original.expected) ||
        !p.session.ledger || !guarded_nonzero(p.session.binding) ||
        !guarded_nonzero(p.ticket) || !memcmp(p.ticket,p.session.binding,32) ||
        p.session.generation <= 0 || p.session.generation >= INT64_MAX ||
        p.session.not_before <= 0 || p.session.expires <= p.session.not_before)
        goto reject;
    now = df_nc05_protected_recheck_slot_r1(p.ticket,&p.original,&p.session);
    if (!tick_ok(now,&p.session)) goto reject;
    g.snap = p.session;
    g.reg = p.original;
    g.id = *id;
    g.address = s;
    memcpy(g.ticket,p.ticket,32);
    g.last = now;
    *s = g.snap;
    g.phase = G_READY;
    slot_owner = TRUE;
    return TRUE;
reject:
    df_nc05_protected_reject_slot_r1();
    return FALSE;
}
/* Protected callbacks may not call back. A nested claim cannot pass a busy
   phase. Only the original frame, never an equal copy, may advance. */
static int64_t fresh_guard(const struct df_nc05_use_session_r1 *s, BOOL effect)
{
    int64_t t;
    if (!slot_owner || g.phase != G_READY) return 0;
    g.phase = G_BLOCKED;
    if (!still_same(s) || (effect ? g.reads != 3u : g.reads >= 3u)) return 0;
    g.phase = G_CHECKING;
    t = df_nc05_protected_recheck_slot_r1(g.ticket,&g.reg,&g.snap);
    g.phase = G_BLOCKED;
    if (!still_same(s) || t < g.last || !tick_ok(t,&g.snap)) return 0;
    g.last = t;
    if (effect) g.phase = G_SPENT;
    else {
        if (++g.reads == 2u) g.consumed = t;
        g.phase = G_READY;
    }
    return t;
}
int64_t df_nc05_control_current_r1(const struct df_nc05_use_session_r1 *s)
{
    return fresh_guard(s,FALSE);
}
static BOOL guard_claim_effect(void)
{
    return slot_owner && fresh_guard(g.address,TRUE) > 0;
}
static void guard_finish_effect(BOOL known)
{
    if (slot_owner && g.phase == G_SPENT)
        g.phase = known == TRUE ? G_FINISHED : G_BLOCKED;
}
static BOOL guard_claim_leave(BOOL *quarantine)
{
    if (!slot_owner || !quarantine || (g.phase != G_READY &&
            g.phase != G_BLOCKED && g.phase != G_FINISHED)) return FALSE;
    *quarantine = g.phase != G_FINISHED || !still_same(g.address);
    g.phase = G_LEAVING;
    return TRUE;
}
static void guard_finish_leave(BOOL known)
{
    if (slot_owner && g.phase == G_LEAVING) {
        g.phase = known == TRUE ? G_RETIRED : G_QUARANTINE;
        g.address = NULL;
        slot_owner = FALSE;
    }
}
#include "nc05_tail_r1.inc"
