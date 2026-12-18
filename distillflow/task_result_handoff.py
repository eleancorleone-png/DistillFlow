"""A public, data-only projection of a verified half transaction.

The producer has already checked the live plan, execution and status. A reader
can check consistency and an optional external byte pin, not who ran the task.
No task can be resumed from this projection.
"""
import json
import os
from pathlib import Path
import sys

from . import patch_transaction as tx
from . import personal_rt_coverage_cli as staging
from ._ollama import _invalid, _unique, digest, is_digest, require, wire
from .code_edit import _display_diff
from .intent import Source
from .patch_test_policy import _freeze


_MAX = 8192
_FIELDS = ("target", "symbol", "source_sha256", "candidate_sha256",
           "proposal_sha256", "policy_sha256", "case_count")


def _project(plan, baseline, candidate):
    """Check both actual reports against installed anchors, never against one another."""
    sample = tx._half_fixture()
    source = Source.capture("fixture-public-half", sample["task"].encode("utf-8"))
    original = sample["source_utf8"].encode("utf-8")
    proposed = sample["candidate_utf8"].encode("utf-8")
    policy, policy_pin = _freeze(sample["policy"])
    fixed = dict(target=sample["target"], symbol=sample["symbol"],
                 source_sha256=digest(original), candidate_sha256=digest(proposed),
                 proposal_sha256=digest(tx._half_proposal()), policy_sha256=policy_pin,
                 case_count=len(policy["cases"]),
                 diff=_display_diff(original, proposed, sample["target"]))
    require(wire(plan) == wire(fixed), "INVALID_PLAN")
    for report, old in ((baseline, True), (candidate, False)):
        require(tx._half_report(report, fixed, policy["cases"], baseline=old), "INVALID_REPORT")
    return dict(schema="DF.PUBLIC.HALF.RESULT/1", status="ISOLATED_VERIFIED",
                task_utf8=source.raw.decode("utf-8"), task_sha256=source.sha256,
                plan=plan, plan_sha256=digest(wire(plan)), policy=policy,
                baseline=baseline, candidate=candidate,
                synthetic_only=True, release=False, authorized_dispatch=False,
                restore_authority=False, formal_acceptance=False,
                limits=["ISOLATED_COPY_ONLY", "TWO_ORDERED_CASES_ONLY", "ORIGINAL_NOT_REPLACED"],
                pending=["OUTSIDE_FIXTURE_NOT_VERIFIED", "PRODUCER_NOT_AUTHENTICATED"],
                next_action="REVIEW_ONLY_NO_REPLAY")


def encode_result(plan, row):
    """Called only after the panel's dual observation and live authorization checks."""
    from .workspace_half import _fixed, _verified
    _fixed()
    intent = plan["intent"]
    pin = digest(wire(intent))
    require(plan["status"] == "FIXTURE_PLAN" and plan["release"] is False
            and plan["intent_sha256"] == pin
            and plan["apply_sha256"] == digest(wire(["apply-isolated", pin]))
            and plan["test_sha256"] == digest(wire(["test-before-and-after", pin])),
            "UNBOUND_PLAN")
    # Local paths are only used by the original producer for string comparison.
    _verified(row, plan, Path(intent["root"]) / ("tx-" + intent["transaction_id"]))
    public = {key: intent[key] for key in _FIELDS}
    public["diff"] = plan["diff"]
    raw = wire(_project(public, row["baseline"], row["result"]))
    require(len(raw) <= _MAX, "OVERSIZE")
    return raw


def validate_public(raw):
    """Strict single-document wire contract. Never dereference data from the file."""
    return _validate_public_obj(raw, _decode_result(raw))


def _decode_result(raw):
    require(type(raw) is bytes and 0 < len(raw) <= _MAX, "INPUT_LENGTH")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    require(type(obj) is dict, "INVALID_RECORD")
    return obj


def _validate_public_obj(raw, obj):
    expected = _project(obj.get("plan"), obj.get("baseline"), obj.get("candidate"))
    # Exact canonical bytes also reject unknown metadata, wrong scalar types,
    # extra fields, duplicate/noncanonical encodings and unrecognized versions.
    require(raw == wire(expected), "UNEXPECTED_RECORD")
    return expected



_PINNED_SCHEMA = "DF.PUBLIC.HALF.PINNED.RESULT/1"


def _pinned_project(baseline, candidate):
    """Check exact fixed 043 roles against installed, path-free anchors."""
    from .pure_integer_data import half_binding
    sample = tx._half_fixture()
    binding = half_binding()
    policy, _ = _freeze(sample["policy"])
    plan = dict(fixture="PUBLIC_HALF_FIXED_INTEGER", task_sha256=digest(sample["task"].encode()),
                target=sample["target"], symbol=sample["symbol"], case_count=len(policy["cases"]),
                source_sha256=digest(sample["source_utf8"].encode()),
                candidate_sha256=digest(sample["candidate_utf8"].encode()),
                proposal_sha256=digest(tx._half_proposal()), pinned_data=binding)
    for row, source, old in ((baseline, plan["source_sha256"], True),
                             (candidate, plan["candidate_sha256"], False)):
        require(tx._pinned_observation_bound(row, policy["cases"], binding, source,
                                             baseline=old), "INVALID_PINNED_REPORT")
    return dict(schema=_PINNED_SCHEMA, status="ISOLATED_VERIFIED", plan=plan,
                plan_sha256=digest(wire(plan)), baseline=baseline, candidate=candidate,
                synthetic_only=True, release=False, authorized_dispatch=False,
                restore_authority=False, formal_acceptance=False, origin="UNVERIFIED",
                limits=["ISOLATED_COPY_ONLY", "TWO_ORDERED_CASES_ONLY", "ORIGINAL_NOT_REPLACED"],
                next_action="REVIEW_ONLY_NO_REPLAY")


def encode_pinned_result(baseline, candidate):
    """Encode checked report content, not the producer's identity or authority."""
    raw = wire(_pinned_project(baseline, candidate))
    require(0 < len(raw) <= _MAX, "OVERSIZE")
    return raw


def _review_result(raw, expected_sha256):
    # Validate only the already staged bytes; pinned results always need an external pin.
    require(expected_sha256 is None or is_digest(expected_sha256), "REVIEW_ARGUMENTS")
    sha = digest(raw)
    require(expected_sha256 is None or sha == expected_sha256, "PIN_MISMATCH")
    obj = _decode_result(raw)
    if obj.get("schema") == _PINNED_SCHEMA:
        require(expected_sha256 is not None, "PIN_REQUIRED")
        result = _pinned_project(obj.get("baseline"), obj.get("candidate"))
        require(raw == wire(result), "UNEXPECTED_RECORD")
    else:
        result = _validate_public_obj(raw, obj)
    return _review_envelope(result, sha, expected_sha256)


def _cli_result(raw, expected_sha256):
    return _review_result(raw, expected_sha256)


def _stage(value, root):
    # Reuse the RT reader's stable, trusted local staging contract. No
    # protection against a malicious same-account owner racing path changes.
    path = staging._local_stage_path(value)
    require(not staging._inside(path, root), "INSTALL_DIRECTORY")
    if sys.platform.startswith("linux"):
        staging._linux_local_paths((path, *path.parents))
    staging._path_components(path, directory=False)
    return path


def _read_stable(path, limit, *, before=None):
    if before is None:
        before = path.lstat()
    require(0 < before.st_size <= limit, "FILE_SIZE")
    with path.open("rb") as stream:
        current = os.fstat(stream.fileno())
        require(os.path.samestat(before, current) and current.st_nlink == 1, "FILE_CHANGED")
        raw = stream.read(limit + 1)
    staging._path_components(path, directory=False)
    after = path.lstat()
    require(os.path.samestat(before, after) and before.st_size == len(raw) == after.st_size
            and after.st_mtime_ns == before.st_mtime_ns, "FILE_CHANGED")
    return raw


def _read(value, root):
    return _read_stable(_stage(value, root), _MAX)


def read_verified_result(value, installed_root, *, expected_sha256=None):
    """Read only one staged file and return the existing verified projection."""
    require(expected_sha256 is None or is_digest(expected_sha256), "REVIEW_ARGUMENTS")
    raw = _read(value, Path(installed_root))
    sha = digest(raw)
    require(expected_sha256 is None or sha == expected_sha256, "PIN_MISMATCH")
    return _review_envelope(validate_public(raw), sha, expected_sha256)


def read_paired_result(value, installed_root, *, expected_sha256):
    """Read one staged file for the existing browser with its mandatory pin."""
    require(is_digest(expected_sha256), "REVIEW_ARGUMENTS")
    return _review_result(_read(value, Path(installed_root)), expected_sha256)


def _review_envelope(result, sha, expected_sha256):
    return dict(status="TASK_RESULT_REVIEW", sha256=sha,
                pin="NOT_PROVIDED" if expected_sha256 is None else "MATCH",
                origin="UNVERIFIED", authorized_dispatch=False, release=False, result=result)


def main(argv=None, *, installed_root=None):
    try:
        args = list(sys.argv[1:] if argv is None else argv)
        require(installed_root is not None and len(args) in (2, 4)
                and args[0] == "--file" and (len(args) == 2 or
                (args[2] == "--sha256" and is_digest(args[3]))), "REVIEW_ARGUMENTS")
        out = _cli_result(_read(args[1], Path(installed_root)), args[3] if len(args) == 4 else None)
        print(wire(out).decode("utf-8"), flush=True)
        return 0
    except (Exception, KeyboardInterrupt):
        print('{"status":"HOLD","authorized_dispatch":false,"release":false}', file=sys.stderr)
        return 2
