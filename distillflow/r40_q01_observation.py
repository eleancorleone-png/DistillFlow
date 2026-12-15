"""Q01 evidence intake: byte/identity reconciliation only; never a native gate release.
The operator supplies an independently retained SHA-256 of the observer receipt
and the separately scoped expected dispatch. No external trust root is enrolled here.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
import json
import re

_HEX = re.compile(r"[0-9a-f]{64}")
_KEY = re.compile(r"[A-Za-z0-9_.:-]{1,96}")
_LIMIT = 131072
_KINDS = {"payload", "reference", "wrapper", "indeterminate"}

def _hash(data):
    return sha256(data).hexdigest()

def _unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError("duplicate key")
        out[k] = v
    return out

@dataclass(frozen=True)
class Dispatch:
    event: str
    request: bytes
    authority_sha256: str
    tokenizer_sha256: str
    renderer_sha256: str

def check_capture(dispatches, *, receipt, observer_pin, received):
    """Check one scoped, ordered event list using externally pinned receipt bytes.
    
    Received maps physical event IDs to separately captured request frames.
    An identical repeated observation is deduplicated, while a separately
    recorded retransmission stays distinct even if its body is identical.
    """
    hold = {"status": "HOLD", "physical_tokens": None, "native_gate_accepted": False}
    try:
        if (type(dispatches) is not tuple or not 1 <= len(dispatches) <= 32
            or type(receipt) is not bytes or not 1 <= len(receipt) <= _LIMIT
            or type(observer_pin) is not str or not _HEX.fullmatch(observer_pin)
            or not compare_digest(_hash(receipt), observer_pin) or type(received) is not dict):
            return dict(hold, reason="UNPINNED_OR_INVALID")
        if any(type(d) is not Dispatch or type(d.event) is not str or not _KEY.fullmatch(d.event)
               or type(d.request) is not bytes or not 1 <= len(d.request) <= _LIMIT
               or any(type(h) is not str or not _HEX.fullmatch(h) for h in
                   (d.authority_sha256, d.tokenizer_sha256, d.renderer_sha256))
               for d in dispatches):
            return dict(hold, reason="DISPATCH_FORMAT")
        expected = {d.event: d for d in dispatches}
        report = json.loads(receipt.decode("utf-8"), object_pairs_hook=_unique)
        if (len(expected) != len(dispatches) or received.keys() != expected.keys()
            or type(report) is not dict or report.keys() != {"profile","events"}
            or report["profile"] != "Q01-OBSERVATION-INTAKE/1"
            or type(report["events"]) is not list or not 1 <= len(report["events"]) <= 96):
            return dict(hold, reason="OBSERVATION_SCOPE")
        seen = {}
        totals = dict.fromkeys(_KINDS, 0)
        for row in report["events"]:
            if type(row) is not dict or row.keys() != {"event","request_sha256","authority_sha256",
                   "tokenizer_sha256","renderer_sha256","spans","observed_tokens"}:
                return dict(hold, reason="OBSERVATION_FORMAT")
            key = row["event"]
            d = expected[key]
            body = received[key]
            if (type(body) is not bytes or body != d.request
                or row["request_sha256"] != _hash(body)
                or row["authority_sha256"] != d.authority_sha256
                or row["tokenizer_sha256"] != d.tokenizer_sha256
                or row["renderer_sha256"] != d.renderer_sha256):
                return dict(hold, reason="IDENTITY_OR_WIRE_MISMATCH")
            spans = row["spans"]
            if type(spans) is not list or not 1 <= len(spans) <= 256:
                return dict(hold, reason="PARTITION")
            pos, count = 0, 0
            subtotal = dict.fromkeys(_KINDS, 0)
            for span in spans:
                if type(span) is not list or len(span) != 4:
                    return dict(hold, reason="PARTITION")
                lo, hi, kind, n = span
                if (type(lo) is not int or type(hi) is not int or lo != pos
                    or not lo < hi <= len(body) or kind not in _KINDS
                    or type(n) is not int or not 0 <= n <= _LIMIT):
                    return dict(hold, reason="PARTITION")
                pos, count = hi, count + n
                subtotal[kind] += n
            if (pos != len(body) or type(row["observed_tokens"]) is not int
                or row["observed_tokens"] != count):
                return dict(hold, reason="PARTITION")
            if key in seen:
                if seen[key] != row:
                    return dict(hold, reason="CONFLICTING_DUPLICATE")
            else:
                seen[key] = row
                for kind in _KINDS:
                    totals[kind] += subtotal[kind]
        if tuple(seen) != tuple(expected):
            return dict(hold, reason="MISSING_OR_UNORDERED_EVENTS")
        return dict(hold, status="PINNED_OBSERVATION_RECONCILED_NOT_QUALIFIED",
                    events=len(seen), duplicate_observations=len(report["events"])-len(seen),
                    observer_reported_parts=totals, observer_reported_total=sum(totals.values()))
    except (KeyError, TypeError, ValueError, RecursionError, OverflowError):
        return dict(hold, reason="INVALID_OBSERVATION")

