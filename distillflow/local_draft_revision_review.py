"""Read-only 057 projection of a revision against one current 106 local draft."""

from base64 import b64decode
import os
from pathlib import Path
import re
import sys

from .personal_draft_workspace import _MANAGED, _PENDING, operate
from .selected_task_intent import (
    _MAX_INPUT, _MAX_PACKET, _load_draft, _prepare_raw, _read_pinned, _selected_path,
)
from .state import canonical
from .task_intent_review import _SAFETY, _compare

_HOLD = "LOCAL_DRAFT_INTENT_REVIEW_HOLD"
_FLAGS = ["--directory", "--project-id", "--revised-source", "--revised-source-sha256"]
_DIFF_KEYS = {"source_bytes_changed", "projected_content_changed", "requirements", "literals"}


def _need(condition):
    if not condition:
        raise ValueError(_HOLD)


def _revision_path(value, installed_root, project_directory):
    chosen = _selected_path(value, installed_root)
    _need(not chosen.is_relative_to(Path(project_directory)) and
          chosen.name.casefold() not in _MANAGED and
          not chosen.name.casefold().startswith(_PENDING))
    for ancestor in chosen.parents:
        for marker in _MANAGED:
            try:
                (ancestor / marker).lstat()
            except FileNotFoundError:
                continue
            raise ValueError(_HOLD)
    return chosen


def review_local(argv, *, installed_root, guard):
    _need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
          and len(argv) == 8 and argv[::2] == _FLAGS)
    directory, project_id, source, revised_pin = argv[1::2]
    _need(type(revised_pin) is str and re.fullmatch(r"[0-9a-f]{64}", revised_pin))

    # Only the existing 106 open path may obtain the baseline. In particular,
    # no independent legacy draft pin is reconstructed from the local record.
    opened = operate(["open", "--directory", directory, "--project-id", project_id],
                     installed_root, guard=guard)
    _need(opened["status"] == "LOCAL_DRAFT_OPENED" and opened["project_id"] == project_id
          and opened["scope"] == "LOCAL_CONSISTENCY_ONLY")
    baseline, baseline_pin, baseline_packet = _load_draft(
        b64decode(opened["draft_capsule_b64"], validate=True))
    _need(baseline_packet == opened["draft"])

    chosen = _revision_path(source, installed_root, directory)
    revised = _read_pinned(str(chosen), revised_pin, installed_root, _MAX_INPUT)
    result, _, code = compare_captured(baseline, baseline_pin, baseline_packet, revised, revised_pin)
    return result, code


def compare_captured(baseline, baseline_pin, baseline_packet, revised, revised_pin):
    """Keep the exact 107 output and the prepared revision on the same bytes."""
    revised_packet = _prepare_raw(revised, revised_pin)
    inputs = dict(baseline_source_sha256=baseline_pin, revised_source_sha256=revised_pin)
    compared = _compare(baseline, baseline_packet, revised, revised_packet, inputs)

    base = dict(_SAFETY, scope="LOCAL_CONSISTENCY_ONLY", origin="UNVERIFIED", inputs=inputs)
    if compared["status"] == "CLARIFY":
        return dict(base, status="LOCAL_DRAFT_INTENT_CLARIFY", reason=compared["reason"],
                    clarification_ranges=compared["clarification_ranges"]), revised_packet, 2
    _need(compared["status"] == "INTENT_CHANGE_REVIEW")
    keys = _DIFF_KEYS | ({"goal_change"} if "goal_change" in compared else set())
    # Emit the existing comparison projection inside a distinctly local,
    # non-adoptable envelope, never the external review or a revised request.
    return dict(base, status="LOCAL_DRAFT_INTENT_REVIEW",
                comparison={key:compared[key] for key in keys}), revised_packet, 0


def main(argv, *, installed_root, guard):
    try:
        result, code = review_local(argv, installed_root=installed_root, guard=guard)
        wire = canonical(result) + b"\n"
        _need(len(wire) <= _MAX_PACKET)
        sys.stdout.buffer.write(wire)
        sys.stdout.buffer.flush()
        return code
    except (Exception, KeyboardInterrupt):
        print(_HOLD,file=sys.stderr)
        return 2
