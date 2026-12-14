"""Compare NC05 release and R4b pre-registration metadata. No loader or registration.

This adapter accepts synthetic R4b packets only. As in nc05_fixed_entry._fixture,
release_ref names the canonical *candidate*, not the envelope including review.
This comparison profile uses the selector's policy, loader-closure and detached
review digests as the three R4b review references. It defines no production wire.
Pass nc05_release.py on the import path; no file, callback or system interface here.
"""
from dataclasses import dataclass
import json

import nc05_release as release
import preparation as p
import source_compare_q04_r4b as source


@dataclass(frozen=True)
class Expected:
    """Supply separately fixed synthetic expectations, never derived at readback.

    references maps the selected four original readbacks, five enrollment
    obligations and six provider names to their individual digest pins.
    The historical attempt is never a new grant, job or effect request.
    """
    candidate_sha256: str
    envelope_sha256: str
    history_state: str
    attempt_ref: str | None
    references: dict


def _hold(reason):
    return p.deny(reason, history="UNKNOWN", authority=False, dispatch=False,
                  registered=False, accepted=False)


def compare(packet, common, projections, descriptor, expected):
    """Read-only join; even an exact match is neither current history nor trust."""
    if type(packet) is not bytes:
        return _hold("HOLD_INPUT")
    stage = p.inspect(packet)
    if stage["reason"] not in ("HOLD_SYNTHETIC_STRUCTURE_ONLY", "HOLD_MISSING_REFERENCES"):
        return _hold(stage["reason"])
    if type(expected) is not Expected or type(expected.history_state) is not str:
        return _hold("HOLD_EXPECTATIONS")
    if expected.history_state == "UNKNOWN":
        return _hold("HOLD_ORIGINAL_READBACK_ONLY")
    try:
        obj = json.loads(packet.decode("ascii"), object_pairs_hook=p.duplicate_free)
        history = obj["history"]
        if (history["state"] != expected.history_state
                or (expected.attempt_ref is not None and not p.pin(expected.attempt_ref))
                or history["attempt_ref"] != expected.attempt_ref):
            return _hold("HOLD_PRIOR_ATTEMPT")
        result = source.compare(packet, common, projections)
        if result["reason"] != "HOLD_SYNTHETIC_HISTORY_PROJECTIONS_MATCH_ONLY":
            return _hold(result["reason"])
        # The original source comparator also accepts packets missing later
        # references: it checks history, not enrollment or provider completeness.
        if stage["reason"] == "HOLD_MISSING_REFERENCES":
            return _hold(stage["reason"])
        if type(expected.references) is not dict:
            return _hold("HOLD_EXPECTATIONS")
        refs = expected.references.copy()
        keys = (*history["readbacks"], *p.STAGE, *p.PORTS)
        if (not p.exact(refs, keys) or not all(p.pin(v) for v in refs.values())
                or not p.pin(expected.candidate_sha256) or not p.pin(expected.envelope_sha256)):
            return _hold("HOLD_EXPECTATIONS")
        for bucket, reason in ((history["readbacks"], "HOLD_PRIOR_READBACK"),
                               (obj["enrollment"], "HOLD_ENROLLMENT_REFERENCE"),
                               (obj["providers"], "HOLD_PROVIDER_REFERENCE")):
            if any(item["reference"] != refs[name] for name, item in bucket.items()):
                return _hold(reason)

        selected = release.select(descriptor)
        if (selected["descriptor"] != "shape_only" or
                selected["candidate_sha256"] != expected.candidate_sha256 or
                selected["envelope_sha256"] != expected.envelope_sha256 or
                obj["scope"]["release_ref"] != expected.candidate_sha256):
            return _hold("HOLD_RELEASE_SCOPE")
        env = json.loads(descriptor.decode("utf-8"), object_pairs_hook=release.unique)
        review = {
            "token_job_handle_and_image_policy": env["candidate"]["policy_digest"],
            "closed_binary_and_loader_manifest": env["candidate"]["loader_closure_digest"],
            "independent_review_native_provider": env["review"]["review_digest"],
        }
        if review != {k:v["reference"] for k,v in obj["reviews"].items()}:
            return _hold("HOLD_RELEASE_REVIEW")
        return _hold("HOLD_SYNTHETIC_PREREGISTRATION_MATCH_ONLY")
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError):
        return _hold("HOLD_INVALID_JOIN")
