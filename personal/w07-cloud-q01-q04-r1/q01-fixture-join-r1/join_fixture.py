"""Read-only fixture reconciliation, never an admission or use-time decision."""
from hashlib import sha256
from struct import pack
from typing import NamedTuple
import enrollment as r1
import pinned as r2
import terminal_intake as intake
import terminal_store as store


class ReceiptPolicy(NamedTuple):
    """Frozen verifier-side data, not fields proposed by the sender."""
    config: r2.TrustedConfig
    reference: tuple
    binding: store.Binding
    source: store.ObjectPin
    seed: bytes
    clocks: tuple  # consumed-floor, before and after in one fixture domain
    domains: tuple  # hypothetical operator labels: issuer/ledger/observer/custodian/executor


def valid(ok):
    if not ok:
        raise ValueError("invalid fixture reference")


def digest(x, n=32):
    return type(x) is bytes and len(x)==n and any(x)


def reference(policy):
    valid(type(policy) is ReceiptPolicy and type(policy.config) is r2.TrustedConfig)
    fields=policy.reference
    valid(type(fields) is tuple and len(fields)==len(r1.WIDTH)+len(r1.NUMBERS)
          and all(type(x) is tuple and len(x)==2 and type(x[0]) is str for x in fields))
    data=dict(fields)
    valid(len(fields)==len(data))
    projection=r1.projection(data)
    b=policy.binding
    store.names(b)
    valid(digest(b.expected.attempt_nonce,16) and digest(b.expected.terminal_sha256)
          and digest(b.expected.raw_sender_ack_sha256))
    valid((b.attempt,b.generation,b.keyset_id,b.expected.attempt_nonce)==
          (data["attempt"],data["generation"],data["keyset_id"],data["nonce"]))
    obj=policy.source
    valid(type(obj) is store.ObjectPin and digest(obj.digest) and
          all(type(x) is int and 0<x<2**64 for x in obj[:4]))
    valid(digest(policy.seed))
    valid(type(policy.domains) is tuple and len(policy.domains)==5 and
          all(digest(x) for x in policy.domains))
    valid(type(policy.clocks) is tuple and len(policy.clocks)==3 and
          all(type(p) is tuple and len(p)==2 and
              all(type(t) is int and 0<t<2**64 for t in p) for p in policy.clocks))
    # Standalone readback challenge, NOT an original pre-execution receipt.
    context=(b"DF/Q01/FIXTURE-R3/READBACK-ONLY/consumed_here\0"+policy.seed+
             sha256(projection).digest()+b"".join(b.expected)+
             pack(">4Q",*obj[:4])+obj.digest+
             b"".join(pack(">2Q",*p) for p in policy.clocks)+b"".join(policy.domains))
    challenge=sha256(context).digest()
    return r2.Verifier(policy.config,data,challenge),challenge


def inspect(root, policy, packet):
    def hold(stage):
        return dict(join=stage,decision="HOLD_NO_LINK",authorized=False,dispatch=False,
                    release=False,retry=False,acceptance=False,control_domains_verified=False,
                    independent_custody=False,actual_consumption_proven=False)
    stage="INVALID_OR_MISSING_PINS"
    try:
        verifier,_=reference(policy)
        if len(set(policy.domains))!=5:
            return hold("COMMON_CONTROL")
        stage="INVALID_REGISTRATION_OR_STATE"
        valid(type(packet) is dict and all(type(k) is str for k in packet))
        request=packet.copy()
        valid(type(request["observed"]) is dict)
        request["observed"]=request["observed"].copy()
        result=verifier.check(**request)
        valid(result["binding"]==r2.MATCH and result["authorized"] is False)
        if tuple(request[k] for k in ("prior","before","after"))!=policy.clocks:
            return hold("CONSUMPTION_WINDOW_MISMATCH")
        stage="MISSING_OR_DIFFERENT_OBJECT"
        # Same root fd for both identity check and original store's readback.
        with store.directory(root,False) as (d,rid):
            valid(rid==policy.source[:2])
            valid(store._verify(d,rid,policy.binding,policy.source)==policy.source)
        return hold("FIXTURE_BINDING_ONLY")
    except (store.Hold,OSError,ValueError,TypeError,KeyError,OverflowError):
        return hold(stage)

