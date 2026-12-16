"""Prospective Q04 Personal private-original consumption for read-only review.

Uses the AEM R1 binding field shape without substituting a synthetic host for
the registrar, issuer, observer or custodian. This wire profile is not adopted
for Q04 acceptance. The operator independently establishes provenance, holds
the expected pins and observed object metadata, and supplies the verified
review cut. No access, signing, enrollment, history repair or dispatch here.
"""
import hashlib
import json
import re

_PROFILE = "DF.W07.Q04.PERSONAL.REVIEW/0.1"
_STAGES = (("registrar.enroll", "registrar"), ("I.grant", "issuer"),
           ("E.terminal", "executor"), ("K.seal", "custodian"),
           ("W.observe", "observer"), ("authority.tip", "authority"))
_FACTS = ("project", "task", "attempt", "effect_scope", "epoch",
          "release_sha256", "manifest_sha256", "grant_id", "authority_head", "revocation_head")
_HEX = frozenset(("release_sha256", "manifest_sha256", "authority_head", "revocation_head"))
_BIND = frozenset(("task", "attempt", "stage", "role", "source", "sha256",
                  "size", "kind", "access"))
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", re.ASCII)
_SHA = re.compile(r"[a-f0-9]{64}", re.ASCII)
_MAX = 16384
_MAX_T = 253402300799
_EXTRAS = ((), ("expires",), ("outcome", "result_sha256"),
           ("terminal_sha256",), ("terminal_sha256",), ("decision",))


def _unique(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate key")
        out[key] = value
    return out


def _nonfinite(_):
    raise ValueError("not JSON")


def _matches(regex, value):
    return type(value) is str and regex.fullmatch(value) is not None


def _int_range(value, end):
    return type(value) is int and 0 < value <= end


def _shape(value, keys):
    return (type(value) is dict and len(value) == len(keys)
            and all(type(key) is str and key in keys for key in value))


def _binding(value):
    return (_shape(value, _BIND) and _int_range(value["size"], _MAX)
            and all(type(value[k]) is str for k in _BIND - {"size"})
            and _matches(_ID, value["source"]) and _matches(_SHA, value["sha256"]))


def reconcile_q04(*, expected, originals, cutoff):
    """Join independently pinned receipts and independently observed raw originals.

    Externally retained and authenticated inputs are a deployment precondition;
    this SDK does not verify effective role controls, trusted-clock freshness,
    rollback immunity, or isolation from older effects. An effect_scope match
    is not isolation. The result is not a grant, release decision or acceptance.
    """
    common = dict(authorized=False, retry=False, qualified=False, accepted=False,
                  physical_measurement=False, legacy_history="NOT_REVIEWED_UNCHANGED")
    try:
        review = _reconcile(expected, originals, cutoff)
    except (ValueError, RecursionError):
        return dict(common, status="HOLD", reason="INVALID_OR_UNPROVEN_EVIDENCE")
    return dict(common, status="MATCHED_FOR_REVIEW_ONLY", reason="PINNED_BINDINGS_MATCH", **review)


def _reconcile(expected, originals, cutoff):
    if not _int_range(cutoff, _MAX_T) or not _shape(expected, (*_FACTS, "bindings")):
        raise ValueError("scope")
    facts = {k: expected[k] for k in _FACTS}
    for k, v in facts.items():
        if not (_int_range(v, _MAX_T) if k == "epoch" else _matches(_SHA if k in _HEX else _ID, v)):
            raise ValueError("pin")
    pinned = expected["bindings"]
    if (type(pinned) not in (tuple, list) or type(originals) not in (tuple, list)
            or len(pinned) != len(_STAGES) or len(originals) != len(_STAGES)):
        raise ValueError("receipt count")
    seen = set()
    previous = 0
    terminal = outcome = None
    for i, ((stage, role), pin, record) in enumerate(zip(_STAGES, pinned, originals)):
        if not _binding(pin) or type(record) not in (tuple, list) or len(record) != 2:
            raise ValueError("binding shape")
        observed, raw = record
        if not _binding(observed) or pin != observed or type(raw) is not bytes or len(raw) != pin["size"]:
            raise ValueError("binding or length")
        source = pin["source"]
        if (pin["task"] != facts["task"] or pin["attempt"] != facts["attempt"]
                or pin["stage"] != stage or pin["role"] != role or pin["kind"] != "original"
                or pin["access"] != "private" or source in seen
                or hashlib.sha256(raw).hexdigest() != pin["sha256"]):
            raise ValueError("original mismatch")
        seen.add(source)
        body = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_nonfinite)
        core = dict(facts, profile=_PROFILE, stage=stage, role=role, source=source)
        if (not _shape(body, (*core, "at", *_EXTRAS[i]))
                or any(type(body[k]) is not type(v) or body[k] != v for k, v in core.items())
                or json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                              allow_nan=False).encode("ascii") != raw):
            raise ValueError("body mismatch")
        at = body["at"]
        if not _int_range(at, cutoff) or at < previous:
            raise ValueError("time order")
        previous = at
        if i == 1:
            expiry = body["expires"]
            if not _int_range(expiry, _MAX_T) or cutoff >= expiry:
                raise ValueError("expired grant")
        elif i == 2:
            outcome = body["outcome"]
            if outcome not in ("COMPLETED", "FAILED") or not _matches(_SHA, body["result_sha256"]):
                raise ValueError("not determinate")
            terminal = pin["sha256"]
        elif i in (3, 4) and body["terminal_sha256"] != terminal:
            raise ValueError("terminal unbound")
        elif i == 5 and (at != cutoff or body["decision"] != "ACTIVE"):
            raise ValueError("no current active tip")
    return dict(terminal_outcome=outcome, terminal_sha256=terminal,
                matched_stages=tuple(stage for stage, _ in _STAGES))


def review_retained_q04_terminal(*, scope, launcher_raw, launcher_pin, captured_raw,
                                 observer_raw, observer_pin):
    """Consume the existing R1 terminal bytes without changing native history.

    The caller must retain pins and effective read-only custody independently.
    A match refers to those supplied originals, not qualification or a run.
    """
    from ._q04_retained_receipts_r1 import join_retained

    facts = join_retained(scope, launcher_raw, launcher_pin, captured_raw, observer_raw, observer_pin)
    return dict(facts, authorized=False, retry=False, qualified=False, accepted=False,
                physical_measurement=False, legacy_history="NOT_REVIEWED_UNCHANGED")
