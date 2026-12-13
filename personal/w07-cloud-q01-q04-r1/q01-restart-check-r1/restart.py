"""Fixture-only portable wire format and read-only restart check, not W07 wire/authority."""
from hashlib import sha256
from hmac import compare_digest
from struct import pack, unpack
import enrollment as r1
import pinned as r2
import terminal_intake as intake
import terminal_store as store
import join_fixture as join

POLICY=b"Q1REFR01"
PROOF=b"Q1PRFR01"
SIZE=sum(r1.WIDTH.values())+8*len(r1.NUMBERS)
REF_LENGTH=8+130+SIZE+64+64+32+48+160+32
LIMIT=8+130+SIZE+48+4*4+72*2+65536*2


def h(b):
    return sha256(b).digest()


def need(x):
    if not x:
        raise ValueError("fixture encoding")


def reader(data):
    i=0
    def take(n):
        nonlocal i
        need(0<=n<=len(data)-i)
        i+=n
        return data[i-n:i]
    return take


def fields(take):
    f={k:take(n) for k,n in r1.WIDTH.items()}
    f.update({k:int.from_bytes(take(8),"big") for k in r1.NUMBERS})
    r1.projection(f)
    return f


def stamps(take):
    return tuple(unpack(">QQ",take(16)) for _ in range(3))


def times(clocks):
    return b"".join(pack(">QQ",*t) for t in clocks)


def freeze(policy,proof):
    """Test writer's export only. Pin must be retained separately before restart."""
    join.reference(policy)
    need(proof["status"]=="consumed_here" and proof["project"]==r2.PROJECT)
    need(set(proof)==set(("project observed issuer_key ledger_key registration_sig "
        "current_sig prior before after status warrant enrollment").split()))
    signed=[proof[k] for k in ("registration_sig","current_sig","warrant","enrollment")]
    need(all(type(v) is bytes and lo<=len(v)<=hi
             for v,lo,hi in zip(signed,(8,8,1,1),(72,72,65536,65536))))
    packet=(PROOF+proof["issuer_key"]+proof["ledger_key"]+r1.projection(proof["observed"])+
            times((proof["prior"],proof["before"],proof["after"]))+
            b"".join(pack(">I",len(v))+v for v in signed))
    p=policy
    source=p.source
    expected=p.binding.expected
    ref=(POLICY+p.config.issuer+p.config.ledger+r1.projection(dict(p.reference))+
         expected.terminal_sha256+expected.raw_sender_ack_sha256+
         pack(">4Q",*source[:4])+source.digest+p.seed+times(p.clocks)+b"".join(p.domains)+h(packet))
    need(len(ref)==REF_LENGTH and len(packet)<=LIMIT)
    return ref,packet,h(ref)


def restore(root,ref,packet,prior_pin):
    """Caller holds prior 32-byte digest out of band. Never infer it from bundle data."""
    def hold(reason):
        return dict(restart=reason,decision="HOLD_NO_LINK",replay=False,release=False,
                    dispatch=False,authorized=False,freshness=False,acceptance=False,
                    original_handles_continuous=False,independent_control=False)
    reason="REFERENCE_MISMATCH"
    try:
        need(type(prior_pin) is bytes and len(prior_pin)==32 and any(prior_pin))
        need(type(ref) is bytes and len(ref)==REF_LENGTH and compare_digest(h(ref),prior_pin))
        take=reader(ref)
        need(take(8)==POLICY)
        issue,ledger=take(65),take(65)
        f=fields(take)
        cfg=r2.TrustedConfig(r2.PROJECT,issue,ledger,f["keyset_id"])
        expected=intake.Expected(f["nonce"],take(32),take(32))
        b=store.Binding(f["attempt"],f["generation"],f["keyset_id"],expected)
        obj=store.ObjectPin(*unpack(">4Q",take(32)),take(32))
        p=join.ReceiptPolicy(cfg,tuple(f.items()),b,obj,take(32),stamps(take),
                             tuple(take(32) for _ in range(5)))
        reason="PROOF_BYTES_MISMATCH"
        need(type(packet) is bytes and len(packet)<=LIMIT and compare_digest(h(packet),take(32)))
        reason="PROOF_FORMAT"
        take=reader(packet)
        need(take(8)==PROOF)
        req=dict(issuer_key=take(65),ledger_key=take(65),observed=fields(take),
                 project=r2.PROJECT,status="consumed_here")
        req["prior"],req["before"],req["after"]=stamps(take)
        for name,lo,hi in (("registration_sig",8,72),("current_sig",8,72),
                           ("warrant",1,65536),("enrollment",1,65536)):
            n=int.from_bytes(take(4),"big")
            need(lo<=n<=hi)
            req[name]=take(n)
        # Canonical re-encoding rejects trailing data and altered projections.
        need(freeze(p,req)==(ref,packet,prior_pin))
        return hold(join.inspect(root,p,req)["join"])
    except (ValueError,TypeError,KeyError,OSError,store.Hold,OverflowError):
        return hold(reason)

