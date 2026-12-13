"""NC05 terminal snapshot -> private observer candidate bytes, offline only.

The upstream trusted carrier serializes the held-handle adapter's read-only
cut as UTF-8 JSON. Its three configured pins are separately supplied to
pack_snapshot(), never taken from the raw record as expected values. This
function checks structure and equality, not provenance.

Wire schema q04.nc05.terminal-cut.v1:
  root: schema, pins {source, attempt, manifest}, job, rows.
  job: active, total, limit_terminated, all unsigned DWORD values.
  rows: exactly three in adapter order, with pid, creation_filetime, signaled,
        exit_filetime and exit_code. Filetimes are 16 lowercase hexadecimal
        digits (no prefix), not monotonic times. Exit fields are null when
        not signaled; otherwise nonzero FILETIME and unsigned DWORD.
  pins: nonzero lowercase 64-hex values, bound to carrier source, attempt,
        and exact admitted manifest by the caller before any observation.

The returned candidate is for a private evidence path only. It retains the
exact input bytes (including whitespace) and their digest. It never creates
T1/C11 start, reap, seal, process-membership, custody or timing events.
The native snapshot can contain sensitive process metadata; publish neither
its raw bytes nor the private envelope. There is no output or file I/O.
"""
import base64
from hashlib import sha256
import json

from nc05_release import canonical, digest, require, unique

LIMIT = 4096
INPUT_SCHEMA = "q04.nc05.terminal-cut.v1"
CANDIDATE_SCHEMA = "q04.nc05.private-observer-snapshot-candidate.v1"
PIN_FIELDS = ("source", "attempt", "manifest")
ROW_FIELDS = {"pid", "creation_filetime", "signaled", "exit_filetime", "exit_code"}


def _u32(value, minimum=0):
    require(type(value) is int and minimum <= value <= 0xFFFFFFFF)


def _shape(obj):
    require(type(obj) is dict and set(obj) == {"schema", "pins", "job", "rows"})
    require(obj["schema"] == INPUT_SCHEMA)
    require(type(obj["pins"]) is dict and set(obj["pins"]) == set(PIN_FIELDS))
    for key in PIN_FIELDS:
        digest(obj["pins"][key])

    job = obj["job"]
    require(type(job) is dict and set(job) == {"active", "total", "limit_terminated"})
    for value in job.values():
        _u32(value)
    require(job["active"] <= job["total"] and job["limit_terminated"] <= job["total"])

    rows = obj["rows"]
    require(type(rows) is list and len(rows) == 3)
    pids = set()
    for row in rows:
        require(type(row) is dict and set(row) == ROW_FIELDS)
        _u32(row["pid"], 1)
        require(row["pid"] not in pids)
        pids.add(row["pid"])
        digest(row["creation_filetime"], 16)
        require(type(row["signaled"]) is bool)
        if row["signaled"]:
            digest(row["exit_filetime"], 16)
            _u32(row["exit_code"])
        else:
            require(row["exit_filetime"] is None and row["exit_code"] is None)


def pack_snapshot(raw, expected_pins):
    """Return (HOLD reason, private canonical bytes or None).

    expected_pins must be a tuple in source, attempt, manifest order, supplied
    by the trusted caller. This function cannot tell whether the binding was
    independently attested. It deliberately accepts no authority parameter
    and has no success, release, execution or retry route.
    """
    try:
        require(type(expected_pins) is tuple and len(expected_pins) == len(PIN_FIELDS))
        for pin in expected_pins:
            digest(pin)
        require(type(raw) is bytes and 0 < len(raw) <= LIMIT)
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        _shape(obj)
        accepted_pins = dict(zip(PIN_FIELDS, expected_pins))
        require(obj["pins"] == accepted_pins)
    except (ValueError, RecursionError):
        return "HOLD_INPUT", None

    candidate = {
        "schema": CANDIDATE_SCHEMA,
        "disposition": "HOLD_NO_EFFECT",
        "for_role": "observations",
        "sample_type": "read_only_terminal_cut",
        "pins": accepted_pins,
        "snapshot_b64": base64.b64encode(raw).decode("ascii"),
        "snapshot_sha256": sha256(raw).hexdigest(),
        "requires": [
            "independent_observer_identity_and_prearming",
            "same_attempt_object_role_and_ancestry_binding",
            "trusted_clock_and_original_event_sequence",
            "separate_original_custody_and_terminal_validation",
        ],
    }
    return "HOLD_REVIEW_ONLY", canonical(candidate)
