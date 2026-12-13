"""Classify post-retirement NC05 cleanup evidence; never authorize or run cleanup.

The caller must supply the frozen scope and authenticated observer digest
from protected sources, not from this receipt. Local is the original trusted
launcher's retirement journal projection. The sequence is one protected,
same-attempt ordering source used by both records, not two local clocks.
No signature, source/observer qualification, terminal or acceptance check.
"""
import hashlib
import hmac
import json
import re

_MAX_RECEIPT_BYTES = 16384
_LOCAL_STATUSES = {"closed", "failed", "unknown", "not_created_proven"}
_OBSERVED_STATUSES = {"absent", "present", "unknown"}


def _hex_digest(s):
    return type(s) is str and re.fullmatch(r"[0-9a-f]{64}", s) is not None


def _tag(s):
    return type(s) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", s) is not None


def _seq(n):
    return type(n) is int and 0 < n <= 2**63 - 1


def _fields(record, fields):
    return type(record) is dict and set(record) == fields


def _items(record, scope_keys, statuses):
    return (
        type(record) is dict
        and set(record) == scope_keys
        and all(type(value) is str and value in statuses for value in record.values())
    )


def _unique_fields(pairs):
    out = {}
    for key, val in pairs:
        if key in out:
            raise ValueError("duplicate JSON field")
        out[key] = val
    return out


def classify_cleanup(scope, local, observed_raw, authenticated_observer_digest):
    """Return separate local-close and observer states; only an evidence join.

    Scope uses stable opaque resource labels and a digest binding host epoch,
    generation, release and attempt. Authenticated digest must refer to the
    exact original bytes of the designated observer's readback.
    """
    result = {"local_close": "unknown", "readback": "unknown",
              "cleanup_evidence_complete": False}
    if not _fields(scope, {"attempt", "actor", "observer", "resources"}):
        return result
    attempt, actor, observer = (scope[k] for k in ("attempt", "actor", "observer"))
    resources = scope["resources"]
    if (not _hex_digest(attempt) or not _tag(actor) or not _tag(observer)
            or actor == observer or type(resources) not in (list, tuple)
            or not 1 <= len(resources) <= 32 or not all(_tag(k) for k in resources)
            or len(set(resources)) != len(resources)):
        return result
    keys = set(resources)
    if (not _fields(local, {"attempt", "actor", "after_action_seq", "items"})
            or local["attempt"] != attempt or local["actor"] != actor
            or not _seq(local["after_action_seq"])
            or not _items(local["items"], keys, _LOCAL_STATUSES)):
        return result
    result["local_close"] = (
        "complete" if all(v in {"closed", "not_created_proven"}
                          for v in local["items"].values()) else "incomplete"
    )
    if (type(observed_raw) is not bytes or not 1 <= len(observed_raw) <= _MAX_RECEIPT_BYTES
            or not _hex_digest(authenticated_observer_digest)
            or not hmac.compare_digest(
                hashlib.sha256(observed_raw).hexdigest(), authenticated_observer_digest)):
        return result
    try:
        observed = json.loads(observed_raw.decode("utf-8"), object_pairs_hook=_unique_fields)
    except (ValueError, RecursionError):
        return result
    if (not _fields(observed, {"attempt", "observer", "after_action_seq", "read_seq", "items"})
            or observed["attempt"] != attempt or observed["observer"] != observer
            or not _seq(observed["after_action_seq"]) or not _seq(observed["read_seq"])
            or observed["after_action_seq"] != local["after_action_seq"]
            or observed["read_seq"] <= local["after_action_seq"]
            or not _items(observed["items"], keys, _OBSERVED_STATUSES)):
        return result
    states = observed["items"].values()
    if "present" in states:
        result["readback"] = "residual"
    elif all(state == "absent" for state in states):
        result["readback"] = "absent_observed"
        result["cleanup_evidence_complete"] = result["local_close"] == "complete"
    return result
