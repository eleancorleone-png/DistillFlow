"""Q04 advisory classifier. One JSON object on stdin. Never takes action.
Only pre-classified labels, not raw data. Codes: 0 retain/review; 79 hold.
Caller labels are NOT proof. Neither result authorizes reuse, cleanup or access.
"""
import json
import sys

PIN = {"interface", "schema", "registration_template", "registration_history", "audit_index"}
LIVE = {"lease", "temporary_account", "credential", "workspace", "live_registration"}
PROOFS = {"rights_closed", "same_generation", "authoritative_terminal", "archive_readback"}


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def classify(raw):
    try:
        if len(raw) > 2048:
            raise ValueError
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        kind = obj["kind"]
        phase = obj["phase"]
        if phase not in ("active", "closeout"):
            raise ValueError
        if kind in PIN and set(obj) == {"kind", "phase", "versioned_non_authorizing_metadata"}:
            if obj["versioned_non_authorizing_metadata"] is True:
                return "PIN_HISTORY_REVIEW_ONLY" if phase == "closeout" else "PIN_VERSIONED_METADATA"
        if kind in LIVE and set(obj) == PROOFS | {"kind", "phase"}:
            if all(obj[key] is True for key in PROOFS):
                return "SEPARATE_DISPOSITION_REVIEW_ONLY"
    except (ValueError, TypeError, KeyError, RecursionError):
        pass
    return "HOLD_RECONCILE_NOW_NO_RETRY"


if __name__ == "__main__":
    status = classify(sys.stdin.buffer.read(2049))
    print(json.dumps(dict(status=status, cleanup_authorized=False,
                          authority_reusable=False, preserve_evidence=True,
                          security_closure="PER_ATTEMPT_NEVER_DEFER")))
    sys.exit(79 if status.startswith("HOLD") else 0)
