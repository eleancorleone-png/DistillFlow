/* Controller only. Compile INSTEAD of the standalone projected guard TU.
 * Its private registration/identity comparators, guard, tail and one-shot
 * retirement semantics remain unchanged. */
#include "slot_r15.h"
#include "nc05_guard_projected_r1.c"
#ifdef _WIN32
#include <bcrypt.h>
#else
#if !defined(DF_R15_SYNTHETIC_ONLY)
#error non-Windows builds are limited to the synthetic witness
#endif
#include <openssl/sha.h>
#endif

/* Exactly the original #17 byte codec. Equality is not trust. */
size_t nc05_binding_fixture_bytes(unsigned, const unsigned char *, size_t,
                                  uint64_t, uint64_t, uint64_t, char *, size_t);

static BOOL bound_cut(const struct r15_cut *c)
{
    const struct df_nc05_native_registration_r1 *r = &c->proof.original;
    const struct df_nc05_use_session_r1 *s = &c->proof.session;
    const BYTE *fields[] = { r->profile, r->schedule, r->release, r->host_epoch,
        r->attempt, r->registration, r->prearmed_observer, r->protected_fixture,
        c->identity,c->issuer,c->executor,c->custodian,c->observer,c->grant_hash };
    BYTE flat[14*32], hash[32] = {0};
    char bytes[1019];
    size_t i, n;
    _Static_assert(sizeof(fields)/sizeof(*fields)==14,"#17 fields");
    if (!nc05_prefix_valid_r1(r,s) || !tick_ok(c->tick,s) ||
        !guarded_nonzero(c->proof.ticket) || !guarded_nonzero(s->binding) ||
        !memcmp(c->proof.ticket,s->binding,32)) return FALSE;
    for (i=0;i<14;++i) memcpy(flat+i*32,fields[i],32);
    n=nc05_binding_fixture_bytes(r->abi,flat,sizeof flat,
         (uint64_t)s->generation,(uint64_t)s->not_before,(uint64_t)s->expires,
         bytes,sizeof bytes);
    if (n<965 || n>sizeof bytes) return FALSE;
#ifdef _WIN32
    {
        BCRYPT_ALG_HANDLE alg=NULL;
        BOOL ok;
        if (!BCRYPT_SUCCESS(BCryptOpenAlgorithmProvider(&alg,BCRYPT_SHA256_ALGORITHM,
                MS_PRIMITIVE_PROVIDER,0))) return FALSE;
        ok=BCRYPT_SUCCESS(BCryptHash(alg,NULL,0,(BYTE*)bytes,(ULONG)n,hash,32));
        if (!BCRYPT_SUCCESS(BCryptCloseAlgorithmProvider(alg,0)) || !ok) return FALSE;
    }
#else
    if (!SHA256((const unsigned char *)bytes,n,hash)) return FALSE;
#endif
    return memcmp(hash,s->binding,32)==0;
}

/* One process / thread / frame. No output from ACK, no transaction here.
 * The original tail still requires its own atomic final protected fence. */
static volatile LONG once;
#if defined(_MSC_VER)
static __declspec(thread) BOOL inside;
#else
static _Thread_local BOOL inside;
#endif
static struct r15_peer peer;
static struct df_nc05_guard_proof_r1 held;
static int64_t last;
static BOOL fresh_peer(void)
{
    struct r15_peer p={0};
    return inside && df_nc05_refresh_peer_r15(&p)==TRUE &&
        p.endpoint==peer.endpoint && p.deadline==peer.deadline &&
        same_reg_guard(&p.reg,&peer.reg);
}
static BOOL agrees(const struct r15_cut *c)
{
    return c->endpoint==peer.endpoint && c->proof.session.ledger &&
        same_reg_guard(&c->proof.original,&peer.reg) &&
        bound_cut(c) && fresh_peer();
}
BOOL df_nc05_protected_acquire_slot_r1(struct df_nc05_guard_proof_r1 *out)
{
    struct r15_cut c={0};
    if (!out || !inside || last || !fresh_peer() ||
        df_nc05_authenticated_held_cut_r15(&c)!=TRUE) return FALSE;
    if (!agrees(&c) || !sqlite3_get_autocommit(c.proof.session.ledger) ||
        sqlite3_txn_state(c.proof.session.ledger,"main")!=SQLITE_TXN_NONE ||
        sqlite3_next_stmt(c.proof.session.ledger,NULL)) {
        df_nc05_protected_reject_slot_r1();
        return FALSE;
    }
    last=c.tick;
    held=c.proof;
    *out=c.proof;
    return TRUE;
}
static BOOL held_equal(const BYTE ticket[32],
    const struct df_nc05_native_registration_r1 *reg,
    const struct df_nc05_use_session_r1 *s)
{
    return ticket && reg && s && !memcmp(ticket,held.ticket,32) &&
        same_reg_guard(reg,&held.original) && s->ledger==held.session.ledger &&
        s->generation==held.session.generation && s->not_before==held.session.not_before &&
        s->expires==held.session.expires && !memcmp(s->binding,held.session.binding,32);
}
int64_t df_nc05_protected_recheck_slot_r1(const BYTE ticket[32],
    const struct df_nc05_native_registration_r1 *reg,
    const struct df_nc05_use_session_r1 *session)
{
    struct r15_cut c={0};
    if (!inside || !last || !held_equal(ticket,reg,session) || !fresh_peer() ||
        df_nc05_authenticated_held_cut_r15(&c)!=TRUE ||
        !held_equal(c.proof.ticket,&c.proof.original,&c.proof.session) ||
        c.tick<last || !agrees(&c)) return 0;
    last=c.tick;
    return last;
}
BOOL df_nc05_join_r15(void)
{
    if (InterlockedCompareExchange(&once,1,0)!=0 ||
        df_nc05_refresh_peer_r15(&peer)!=TRUE || !peer.endpoint ||
        peer.endpoint==INVALID_HANDLE_VALUE || !peer.deadline ||
        g.phase!=G_ENTER) return FALSE;
    inside=TRUE;
    df_nc05_native_attempt_frozen_fixture_once_r1(&peer.reg,&peer.reg.expected);
    inside=FALSE;
    /* The guard's G_RETIRED requires both the protected retire callback
     * and local close. Preserve ambiguity if either side did not finish. */
    return g.phase==G_RETIRED && !slot_owner;
}
