"""Review the W06 projection of a pinned text revision against its saved draft."""
from base64 import b64decode
from collections import defaultdict
import hmac
import json
import sys

from .selected_task_intent import (
    _MAX_DRAFT, _MAX_INPUT, _MAX_PACKET, _load_draft, _prepare_raw, _read_pinned,
)
from .state import canonical


_ROLES = ("baseline-packet", "baseline-source", "revised-source")
_OPTIONS = {name for role in _ROLES for name in ("--" + role, "--" + role + "-sha256")}
_DRAFT_OPTIONS = {name for role in ("draft-capsule", "revised-source")
                  for name in ("--" + role, "--" + role + "-sha256")}
_LITERALS = {"code", "path", "formula", "number"}
_SAFETY = dict(dispatch=False, release=False, execution_eligible=False, formal_acceptance=False)
_HOLD = dict(_SAFETY, status="HOLD", reason="TASK_INTENT_REVIEW_UNAVAILABLE")
_UNSUPPORTED = dict(_SAFETY, status="UNSUPPORTED_COMPARISON")


def _arguments(argv):
    if not any(len(argv) == 2 * len(options) and set(argv[::2]) == options
               for options in (_OPTIONS, _DRAFT_OPTIONS)):
        raise ValueError("select exactly one comparison mode and its digests")
    return dict(zip(argv[::2], argv[1::2]))


def _projection(packet):
    # Only our locally regenerated W06 packet is decoded. External bytes are
    # compared to the canonical full envelope and never passed to this parser.
    doc = json.loads(b64decode(packet["instruction_request"]["original_b64"], validate=True))
    requirements = defaultdict(list)
    literals = defaultdict(list)
    records = []
    for row in doc["records"]:
        for start, end in row["ranges"]:
            records.append((start, end, row["role"]))
            if row["role"] == "confirmed":
                requirements[row["text"]].append((start, end))
    for atom in doc["protected_spans"]:
        kind = atom["kind"]
        if kind not in _LITERALS:
            continue
        start, end = atom["start"], atom["end"]
        owners = [role for a, b, role in records if a <= start < end <= b]
        owner = owners[0] if len(owners) == 1 else "unclassified"
        literals[kind, atom["bytes_b64"], owner].append((start, end))
    return requirements, literals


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


def review(arguments, installed_root):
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
    return result


def _compare(baseline, baseline_packet, revised, revised_packet, inputs):
    if revised_packet["status"] == "CLARIFY":
        return revised_packet
    if (baseline_packet["representation"] != "structured"
            or revised_packet["representation"] != "structured"):
        return _UNSUPPORTED
    before_req, before_lit = _projection(baseline_packet)
    after_req, after_lit = _projection(revised_packet)
    requirements = _changes(before_req, after_req, ("text",))
    literals = _changes(before_lit, after_lit, ("kind", "bytes_b64", "role"))
    return dict(_SAFETY, status="INTENT_CHANGE_REVIEW", origin="UNVERIFIED",
                inputs=inputs,
                source_bytes_changed=baseline != revised,
                projected_content_changed=any(row["change"] != "retained"
                                              for row in requirements + literals),
                requirements=requirements, literals=literals)


def main(argv, *, installed_root):
    try:
        result = review(_arguments(argv), installed_root)
        wire = canonical(result)
        if len(wire) + 1 > _MAX_PACKET:
            raise ValueError("review output exceeds bound")
    except (OSError, ValueError, TypeError, RecursionError, KeyboardInterrupt):
        result = _HOLD
        wire = canonical(result)
    try:
        sys.stdout.buffer.write(wire + b"\n")
        sys.stdout.buffer.flush()
    except (OSError, ValueError):
        return 2
    return 0 if result["status"] == "INTENT_CHANGE_REVIEW" else 2
