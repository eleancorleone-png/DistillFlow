"""Read one fixed 050 public terminal line and prepare a local W06 request."""
import base64
import hmac
import json
import re
import sys
from pathlib import Path

from .fixture_handoff import PUBLIC_SAMPLE
from .intent import Source, render_intent
from .state import canonical, digest
from .task_result_handoff import _read_stable, _stage


_MAX_TERMINAL = 8192
_BASE = {
    "synthetic_only": True, "dispatch": False, "release": False,
    "execution_eligible": False, "status": "RESTAGED_PAUSED",
    "state_role": "restaged-task/fixture.sqlite",
    "task_original": PUBLIC_SAMPLE.decode("utf-8"),
}
_HEX = re.compile(r"[0-9a-f]{64}")
_TASK = re.compile(r"fixture-restaged-[0-9a-f]{32}")
_HOLD = {"status": "HOLD", "reason": "CONTINUATION_UNAVAILABLE",
         "dispatch": False, "release": False, "execution_eligible": False,
         "formal_acceptance": False}


def _terminal_source(raw, expected):
    if (type(raw) is not bytes or not 0 < len(raw) <= _MAX_TERMINAL
            or type(expected) is not str or not _HEX.fullmatch(expected)
            or not hmac.compare_digest(digest(raw), expected)):
        raise ValueError("terminal bytes or pin")
    end = b"\r\n" if raw.endswith(b"\r\n") else b"\n"
    body = raw[:-len(end)]
    if not raw.endswith(end) or b"\r" in body or b"\n" in body:
        raise ValueError("one terminal line required")
    fields = json.loads(body.decode("ascii"))
    if type(fields) is not dict:
        raise ValueError("terminal shape")
    declared = dict(_BASE)
    for key, pattern in (("task", _TASK), ("snapshot_sha256", _HEX), ("stage_sha256", _HEX)):
        val = fields.get(key)
        if type(val) is not str or not pattern.fullmatch(val):
            raise ValueError("terminal field")
        declared[key] = val
    # Exact 050 wire shape, including real bool types; this also rejects
    # duplicate or extra keys, noncanonical values and repaired transcripts.
    if body != json.dumps(declared, sort_keys=True, allow_nan=False).encode("ascii"):
        raise ValueError("terminal format")
    return Source.capture("public-paused-handoff", fields["task_original"].encode("utf-8"))


def prepare(value, expected, installed_root):
    if type(expected) is not str or not _HEX.fullmatch(expected):
        raise ValueError("explicit SHA-256 required")
    path = _stage(value, Path(installed_root))
    if (str(path) != value
            or any(part.casefold() in {"restaged-task", ".distillflow", ".git"} for part in path.parts)
            or path.suffix.casefold() in {".sqlite", ".db", ".sqlite3", ".sqlite-wal", ".sqlite-shm"}):
        raise ValueError("select the retained terminal line, not project state")
    source = _terminal_source(_read_stable(path, _MAX_TERMINAL), expected)
    rendered = render_intent(source, representation="json", limit=4096, allow_raw_fallback=False)
    if rendered.mode != "json" or rendered.source_sha256 != source.sha256:
        raise ValueError("request unavailable")
    return {
        "status": "UNSENT", "origin": "UNVERIFIED", "selected_sha256": expected,
        "dispatch": False, "release": False, "execution_eligible": False,
        "formal_acceptance": False,
        "historical": {"state": "PAUSED_DECLARED", "current_state": "UNVERIFIED",
                       "pending": "UNKNOWN"},
        "instruction_request": {
            "original_b64": base64.b64encode(rendered.payload).decode("ascii"),
            "sha256": digest(rendered.payload), "source_sha256": source.sha256,
        },
    }


def main(argv, *, installed_root):
    try:
        if len(argv) != 4 or argv[::2] != ["--file", "--sha256"]:
            raise ValueError("select exactly one result and digest")
        result = prepare(argv[1], argv[3], installed_root)
    except (OSError, ValueError, TypeError, RecursionError, KeyboardInterrupt):
        result = _HOLD
    try:
        print(canonical(result).decode("ascii"), flush=True)
    except (OSError, ValueError):
        return 2
    return 0 if result["status"] == "UNSENT" else 2
