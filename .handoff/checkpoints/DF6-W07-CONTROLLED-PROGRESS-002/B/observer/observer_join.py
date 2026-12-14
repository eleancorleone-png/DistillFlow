"""One archived SYNTHETIC sample only. Compare raw cut and its private
candidate against fixed-entry fixture values frozen separately from input.
No native I/O, file access, process, release, retry or state transition.
"""
from hashlib import sha256
import json
from nc05_release import unique
from nc05_observer_snapshot import pack_snapshot
from nc05_fixed_entry import _fixture, fixed_entry

# 658c7853 / nc05_fixed_entry.py::_fixture. Never derive expectations from raw.
PINS = ("79edc96515660af3df7e988f3221e003a57caa67232f6963a4b0bf0558f80de4",
        "5cc2b18c4a08764cdfcf577371aae0483b52c79c1cf218ba70fdaba1a8db73cb",
        "d78e1191c5524806073672bf272e531b25c668c69712f885ed6e1d5d70ad431d")
EXPECTED = ((51, 10, 20, 0), (52, 11, 21, 0), (53, 12, 22, 0))
RAW_SHA = "17b48bb395ad6524fc0991e582d987a3d551e48d664856d88bcbf1d598879a10"
PRIVATE_SHA = "572bec17bb799f217b221c5c45f5ad8b3c369bd5cdf72737b23e7e16a0de2d88"


def review(raw):
    def hold(reason):
        return dict(reason=reason, disposition="HOLD_NO_EFFECT", scope="synthetic_only",
                    dispatch=False, qualified=False, retry=False, authority="NONE",
                    provenance="unverified", native="not_run")

    status, candidate = pack_snapshot(raw, PINS)
    if status != "HOLD_REVIEW_ONLY" or type(candidate) is not bytes:
        return hold("shape_or_pins")
    cut = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    if cut["job"] != {"active": 0, "total": 3, "limit_terminated": 0}:
        return hold("job_projection")
    for row, (pid, birth, ended, code) in zip(cut["rows"], EXPECTED, strict=True):
        if row["pid"] != pid or int(row["creation_filetime"], 16) != birth:
            return hold("process_projection")
        if not row["signaled"]:
            return hold("not_signaled")
        # 259 with signaled=true is an exit, not STILL_ACTIVE.
        if int(row["exit_filetime"], 16) != ended or row["exit_code"] != code:
            return hold("exit_projection")
    if sha256(raw).hexdigest() != RAW_SHA or sha256(candidate).hexdigest() != PRIVATE_SHA:
        return hold("bytes_or_envelope")
    descriptor, registration, grant, frozen, expected_pins = _fixture()
    if raw != frozen or expected_pins != PINS:
        return hold("fixture_drift")
    # Feed the actual observed input, never the expected bytes in its place.
    result = fixed_entry(descriptor, registration, grant, raw)
    if (result.get("status") != "HOLD_SYNTHETIC_BRIDGE_ONLY" or
            result.get("private_candidate_sha256") != PRIVATE_SHA or
            result.get("disposition") != "HOLD_NO_EFFECT" or
            any(result.get(k) is not False for k in (
                "dispatch", "retry", "authorization_spent", "qualified")) or
            type(result.get("native_effects")) is not int or result["native_effects"] != 0):
        return hold("entry_mismatch")
    return hold("exact_synthetic_cut_only")
