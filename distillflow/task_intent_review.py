"""Review the W06 projection of a pinned text revision against its saved draft."""
from base64 import b64decode
from collections import defaultdict
import hmac
import json
import os
from pathlib import Path
import re
import sys

from .selected_task_intent import (
    _MAX_DRAFT, _MAX_INPUT, _MAX_PACKET, _REFERENCE_DRAFT_OPTIONS,
    _assemble_reference_draft, _load_draft, _prepare_raw,
    _pipe_projection, _prepare_reference_draft_baseline, _prepare_reference_task, _read_pinned,
    _read_reference_draft,
)
from .state import canonical, digest


_ROLES = ("baseline-packet", "baseline-source", "revised-source")
_OPTIONS = {name for role in _ROLES for name in ("--" + role, "--" + role + "-sha256")}
_PIPE_ROLES = ("pipe-baseline", "baseline-source", "revised-source")
_PIPE_OPTIONS = {name for role in _PIPE_ROLES for name in ("--" + role, "--" + role + "-sha256")}
_DRAFT_OPTIONS = {name for role in ("draft-capsule", "revised-source")
                  for name in ("--" + role, "--" + role + "-sha256")}
_USE_REVIEW_PIN = "--use-reviewed-sha256"
_USE_PIPE_OPTIONS = _PIPE_OPTIONS | {_USE_REVIEW_PIN}
_USE_DRAFT_OPTIONS = _DRAFT_OPTIONS | {_USE_REVIEW_PIN}
_REFERENCE_REVIEW_OPTIONS = {*_REFERENCE_DRAFT_OPTIONS, "--revised-source", "--revised-source-sha256"}
_USE_REFERENCE_REVIEW_OPTIONS = _REFERENCE_REVIEW_OPTIONS | {_USE_REVIEW_PIN}
_HEX = re.compile(r"[0-9a-f]{64}")
_LITERALS = {"code", "path", "formula", "number"}
_SAFETY = dict(dispatch=False, release=False, execution_eligible=False, formal_acceptance=False)
_HOLD = dict(_SAFETY, status="HOLD", reason="TASK_INTENT_REVIEW_UNAVAILABLE")
_UNSUPPORTED = dict(_SAFETY, status="UNSUPPORTED_COMPARISON")


def _arguments(argv):
    if not any(len(argv) == 2 * len(options) and set(argv[::2]) == options
               for options in (_OPTIONS, _PIPE_OPTIONS, _USE_PIPE_OPTIONS,
                               _DRAFT_OPTIONS, _USE_DRAFT_OPTIONS,
                               _REFERENCE_REVIEW_OPTIONS, _USE_REFERENCE_REVIEW_OPTIONS)):
        raise ValueError("select exactly one comparison mode and its digests")
    arguments = dict(zip(argv[::2], argv[1::2]))
    if "--pipe-baseline" in arguments:
        if _USE_REVIEW_PIN in arguments and not _HEX.fullmatch(arguments[_USE_REVIEW_PIN]):
            raise ValueError("explicit lowercase SHA-256 values required")
        for role in _PIPE_ROLES:
            flag = "--" + role
            value = arguments[flag]
            if not _HEX.fullmatch(arguments[flag + "-sha256"]):
                raise ValueError("explicit lowercase SHA-256 values required")
            if "\0" in value or not Path(value).is_absolute():
                raise ValueError("explicit absolute selections required")
    elif "--reference-draft-capsule" in arguments:
        pins = ["--capsule-sha256", "--task-sha256", "--reference-sha256",
                "--revised-source-sha256"]
        if _USE_REVIEW_PIN in arguments:
            pins.append(_USE_REVIEW_PIN)
        if any(not _HEX.fullmatch(arguments[name]) for name in pins):
            raise ValueError("explicit lowercase SHA-256 values required")
    elif _USE_REVIEW_PIN in arguments:
        pins = (_USE_REVIEW_PIN, "--draft-capsule-sha256", "--revised-source-sha256")
        if any(not _HEX.fullmatch(arguments[name]) for name in pins):
            raise ValueError("explicit lowercase SHA-256 values required")
        for name in ("--draft-capsule", "--revised-source"):
            value = arguments[name]
            if "\0" in value or not Path(value).is_absolute():
                raise ValueError("explicit absolute selections required")
    return arguments


def _projection(packet, source):
    # Only our locally regenerated W06 packet is decoded. External bytes are
    # compared to the canonical full envelope and never passed to this parser.
    doc = json.loads(b64decode(packet["instruction_request"]["original_b64"], validate=True))
    requirements = defaultdict(list)
    literals = defaultdict(list)
    records = []
    goal = None
    for row in doc["records"]:
        if row["role"] == "goal":
            ranges, value = row.get("ranges"), row.get("text")
            if (goal is not None or type(value) is not str
                    or type(ranges) is not list or len(ranges) != 1
                    or type(ranges[0]) is not list or len(ranges[0]) != 2):
                raise ValueError("invalid goal record")
            start, end = ranges[0]
            if (type(start) is not int or type(end) is not int
                    or not 0 <= start < end <= len(source)
                    or source[start:end] != value.encode("utf-8")):
                raise ValueError("invalid goal byte range")
            goal = dict(text=value, range=[start, end])
        for start, end in row["ranges"]:
            records.append((start, end, row["role"]))
            if row["role"] == "confirmed":
                requirements[row["text"]].append((start, end))
    if goal is None:
        raise ValueError("missing goal record")
    for atom in doc["protected_spans"]:
        kind = atom["kind"]
        if kind not in _LITERALS:
            continue
        start, end = atom["start"], atom["end"]
        owners = [role for a, b, role in records if a <= start < end <= b]
        owner = owners[0] if len(owners) == 1 else "unclassified"
        literals[kind, atom["bytes_b64"], owner].append((start, end))
    return requirements, literals, goal


def _changes(baseline, revised, key_fields):
    rows = []
    for key in sorted(baseline.keys() | revised.keys()):
        before = sorted(baseline.get(key, ()))
        after = sorted(revised.get(key, ()))
        if not before:
            change = "added"
        elif not after:
            change = "removed"
        elif len(before) != len(after):
            change = "count_changed"
        else:
            change = "retained"
        values = key if isinstance(key, tuple) else (key,)
        rows.append(dict(zip(key_fields, values), change=change,
                         baseline_ranges=before, revised_ranges=after))
    return rows


def _review_reference_draft(arguments, installed_root):
    revised_pin = arguments["--revised-source-sha256"]
    revised = _read_pinned(arguments["--revised-source"], revised_pin, installed_root, _MAX_INPUT)
    revised_packet = _prepare_reference_task(revised, revised_pin)
    if revised_packet["status"] != "UNSENT":
        return revised_packet, None, None
    if revised_packet["representation"] != "structured":
        return _UNSUPPORTED, None, None

    capsule_pin, baseline_pin, reference_pin = (
        arguments[name] for name in ("--capsule-sha256", "--task-sha256", "--reference-sha256")
    )
    retained = _read_reference_draft(arguments["--reference-draft-capsule"], capsule_pin,
                                     baseline_pin, reference_pin, installed_root)
    baseline, baseline_packet = _prepare_reference_draft_baseline(retained, baseline_pin)
    if baseline_packet["status"] != "UNSENT":
        raise ValueError("structured baseline request required")
    inputs = dict(draft_capsule_sha256=capsule_pin, baseline_source_sha256=baseline_pin,
                  reference_source_sha256=reference_pin, revised_source_sha256=revised_pin)
    result = _compare(baseline, baseline_packet, revised, revised_packet, inputs)
    if result["status"] == "INTENT_CHANGE_REVIEW":
        result["reference_verified"] = False
    return result, revised_packet, retained


def _review_pipe_baseline(arguments, installed_root):
    def selected(role, limit):
        flag = "--" + role
        pin = arguments[flag + "-sha256"]
        return _read_pinned(arguments[flag], pin, installed_root, limit), pin

    retained, packet_pin = selected("pipe-baseline", _MAX_PACKET)
    baseline, baseline_pin = selected("baseline-source", _MAX_INPUT)
    baseline_packet, wire = _pipe_projection(baseline)
    if (baseline_packet["status"] != "UNSENT"
            or not hmac.compare_digest(retained, wire)):
        raise ValueError("PIPE baseline does not match the pinned original")
    if baseline_packet["representation"] != "structured":
        return _UNSUPPORTED, None

    revised, revised_pin = selected("revised-source", _MAX_INPUT)
    revised_packet = _prepare_raw(revised, revised_pin)
    inputs = dict(pipe_baseline_sha256=packet_pin, baseline_source_sha256=baseline_pin,
                  revised_source_sha256=revised_pin)
    result = _compare(baseline, baseline_packet, revised, revised_packet, inputs)
    if result["status"] == "INTENT_CHANGE_REVIEW":
        result["preparation"] = dict(origin="UNVERIFIED", independent_pin="NOT_PROVIDED")
    return result, revised_packet


def review(arguments, installed_root):
    if "--pipe-baseline" in arguments:
        result, _ = _review_pipe_baseline(arguments, installed_root)
        return result
    if "--reference-draft-capsule" in arguments:
        result, _, _ = _review_reference_draft(arguments, installed_root)
    else:
        result, _ = _review_with_packet(arguments, installed_root)
    return result


def _review_with_packet(arguments, installed_root):
    def selected(role, limit):
        flag = "--" + role
        pin = arguments[flag + "-sha256"]
        return _read_pinned(arguments[flag], pin, installed_root, limit), pin

    draft = "--draft-capsule" in arguments
    if draft:
        retained, packet_pin = selected("draft-capsule", _MAX_DRAFT)
        baseline, baseline_pin, baseline_packet = _load_draft(retained)
    else:
        retained, packet_pin = selected("baseline-packet", _MAX_PACKET)
        baseline, baseline_pin = selected("baseline-source", _MAX_INPUT)
        baseline_packet = _prepare_raw(baseline, baseline_pin)
        if baseline_packet["status"] != "UNSENT":
            raise ValueError("no canonical baseline packet")
        native = canonical(baseline_packet)
        if not any(hmac.compare_digest(retained, native + end) for end in (b"\n", b"\r\n")):
            raise ValueError("baseline packet does not match the pinned original")

    revised, revised_pin = selected("revised-source", _MAX_INPUT)
    revised_packet = _prepare_raw(revised, revised_pin)
    inputs = {("draft_capsule_sha256" if draft else "baseline_packet_sha256"): packet_pin,
              "baseline_source_sha256": baseline_pin, "revised_source_sha256": revised_pin}
    result = _compare(baseline, baseline_packet, revised, revised_packet, inputs)
    if draft and result["status"] == "INTENT_CHANGE_REVIEW":
        result["historical"] = dict(state="LOCAL_DRAFT_PREPARED_UNSENT",
                                    current_state="UNKNOWN", pending="UNKNOWN")
    return result, revised_packet


def _compare(baseline, baseline_packet, revised, revised_packet, inputs):
    if revised_packet["status"] == "CLARIFY":
        return revised_packet
    if (baseline_packet["representation"] != "structured"
            or revised_packet["representation"] != "structured"):
        return _UNSUPPORTED
    before_req, before_lit, before_goal = _projection(baseline_packet, baseline)
    after_req, after_lit, after_goal = _projection(revised_packet, revised)
    requirements = _changes(before_req, after_req, ("text",))
    literals = _changes(before_lit, after_lit, ("kind", "bytes_b64", "role"))
    goal_changed = before_goal["text"] != after_goal["text"]
    result = dict(_SAFETY, status="INTENT_CHANGE_REVIEW", origin="UNVERIFIED",
                  inputs=inputs,
                  source_bytes_changed=baseline != revised,
                  projected_content_changed=goal_changed or any(
                      row["change"] != "retained" for row in requirements + literals),
                  requirements=requirements, literals=literals)
    if goal_changed:
        result["goal_change"] = dict(before=before_goal, after=after_goal)
    return result


def main(argv, *, installed_root):
    try:
        arguments = _arguments(argv)
        reviewed_pin = arguments.get(_USE_REVIEW_PIN)
        with_reference = "--reference-draft-capsule" in arguments
        if with_reference:
            result, revised_packet, retained = _review_reference_draft(arguments, installed_root)
        elif "--pipe-baseline" in arguments:
            result, revised_packet = _review_pipe_baseline(arguments, installed_root)
        elif reviewed_pin is None:
            result = review(arguments, installed_root)
        else:
            # The comparison and the deliverable share this one read and
            # compilation of the selected revision. Never parse a saved report.
            result, revised_packet = _review_with_packet(arguments, installed_root)
        wire = canonical(result) + b"\n"
        if len(wire) > _MAX_PACKET:
            raise ValueError("review output exceeds bound")
        code = 0 if result["status"] == "INTENT_CHANGE_REVIEW" else 2
        if reviewed_pin is not None and result["status"] != "CLARIFY":
            if (result["status"] != "INTENT_CHANGE_REVIEW"
                    or revised_packet["status"] != "UNSENT"
                    or not hmac.compare_digest(digest(wire), reviewed_pin)):
                raise ValueError("selected review does not match a complete comparison")
            if with_reference:
                # Only a pin matching the entire current LF-terminated review
                # can unlock the old reference member. Use the reviewed packet.
                revised_packet = _assemble_reference_draft(
                    revised_packet, retained, arguments["--reference-sha256"])
            # Match native 056/060 stdout, not the review pin's fixed LF.
            wire = canonical(revised_packet) + os.linesep.encode("ascii")
            if len(wire) > _MAX_PACKET:
                raise ValueError("prepared output exceeds bound")
    except (OSError, ValueError, TypeError, RecursionError, KeyboardInterrupt):
        wire = canonical(_HOLD) + b"\n"
        code = 2
    try:
        sys.stdout.buffer.write(wire)
        sys.stdout.buffer.flush()
    except (OSError, ValueError):
        return 2
    return code
