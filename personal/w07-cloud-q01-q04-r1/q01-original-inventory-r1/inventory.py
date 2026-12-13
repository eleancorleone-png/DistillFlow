"""Read-only D1/D2 checklist. Bytes are supplied by a trusted caller, never discovered."""
from hashlib import sha256
import json

CONTRACT="6cefbd30a2979947dd15bd460ccbbfa0d904095f9bb2da7289d82d319f77c438"


def digest(x):
    return sha256(x).hexdigest()


def inspect(contract, archive, *, originals=None, retained=None):
    """No file, host, transport, signing or permission operation. No input bytes emitted.

    originals: optional role->raw record supplied by authorized intake.
    retained: optional role->SHA256 bytes from a separate prior reference.
    Matching only measures byte identity, never the authority of either source.
    """
    def hold(reason, records=None, unresolved=None):
        return dict(scope="offline_readonly_inventory",finding=reason,
                    evidence=records or {},unresolved=unresolved or [],
                    decision="HOLD_NO_LINK",authority="unverified",history_current="unverified",
                    sealed_backend_verified=False,dispatch=False,retry=False,enroll=False,
                    original_host="not_run",personal_acceptance=False,formal_acceptance=False)
    if type(contract) is not bytes or len(contract)>16384 or digest(contract)!=CONTRACT:
        return hold("CONTRACT_DRIFT")
    c=json.loads(contract)
    symbols=[c["namespace"]+"::"+k for k in c["unresolved"]]
    pins=c["archive_sha256"]
    def subset(src,keys):
        return (type(src) is dict and len(src)<=len(keys) and
                all(type(k) is str and k in keys for k in src))
    if (not subset(archive,pins) or len(archive)!=len(pins) or
        not all(type(archive[k]) is bytes and len(archive[k])<=65536 and
                digest(archive[k])==v for k,v in pins.items())):
        return hold("ARCHIVE_DRIFT",unresolved=symbols)
    if originals is None and retained is None:
        return hold("REFERENCE_AND_FIXTURES_ONLY",unresolved=symbols)
    roles=c["read_only_first"]
    originals={} if originals is None else originals
    retained={} if retained is None else retained
    if not subset(originals,roles) or not subset(retained,roles):
        return hold("UNEXPECTED_SELECTOR",unresolved=symbols)
    states={}
    for k in roles:
        b=originals.get(k)
        p=retained.get(k)
        if k not in originals:
            state="REFERENCE_ONLY" if k in retained else "NO_BYTES_PROVIDED"
        elif type(b) is not bytes or not 0<len(b)<=2097152:
            state="INVALID_OR_OVER_LOCAL_BUDGET"
        elif digest(b) in pins.values():
            state="KNOWN_PUBLIC_REFERENCE_NOT_ORIGINAL"
        elif type(p) is not bytes or len(p)!=32 or not any(p):
            state="NO_VALID_PRIOR_DIGEST"
        elif sha256(b).digest()!=p:
            state="BYTE_MISMATCH"
        else:
            state="BYTES_MATCH_ONLY"
        states[k]=state
    reason="HOLD_INCOMPLETE_OR_MISMATCH"
    if set(states.values())=={"BYTES_MATCH_ONLY"}:
        reason=("RECORD_REUSED_UNPROVEN" if originals["root"]==originals["history"]
                else "EXPLICIT_BYTES_FOR_PROVENANCE_REVIEW_ONLY")
    return hold(reason,states,symbols)

