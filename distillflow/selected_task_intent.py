"""Prepare an offline W06 input from one explicitly selected local text file."""
import base64
import codecs
import hmac
import json
import os
import re
from pathlib import Path

from .intent import Source, render_intent
from .state import canonical, digest
from .task_result_handoff import _read_stable, _stage


_MAX_INPUT = 8192
_MAX_RENDER = 65536
_MAX_PACKET = 96 * 1024
_HEX = re.compile(r"[0-9a-f]{64}")
_PROTECTED_MARKERS = (".git", ".distillflow", ".handoff")
_MANAGED_PARTS = {*_PROTECTED_MARKERS, "restaged-task"}
_MANAGED_FILES = {
    "approved.json", "receiver.json", "capture.json", "request.raw.json",
    "provider.raw.json", "result.json", "task-result.json", "state.json",
    "integration-receipt.json",
}
_STATE_SUFFIXES = (".sqlite", ".sqlite-wal", ".sqlite-shm", ".sqlite3", ".db")
_SAFETY = dict(dispatch=False, release=False, execution_eligible=False,
               formal_acceptance=False)
_HOLD = dict(_SAFETY, status="HOLD", reason="TASK_INTENT_UNAVAILABLE")


def _selected_path(value, installed_root):
    path = _stage(value, Path(installed_root))
    # Known management locations only; filenames cannot classify private data.
    if (str(path) != value or any(part.casefold() in _MANAGED_PARTS for part in path.parts)
            or path.name.casefold() in _MANAGED_FILES
            or path.name.casefold().endswith(_STATE_SUFFIXES)
            or any(os.path.lexists(parent / marker) for parent in path.parents
                   for marker in _PROTECTED_MARKERS)):
        raise ValueError("select ordinary text outside managed roots")
    return path


def _text(raw):
    if type(raw) is not bytes or not 0 < len(raw) <= _MAX_INPUT or raw.startswith(codecs.BOM_UTF8):
        raise ValueError("bounded UTF-8 without BOM required")
    text = raw.decode("utf-8", errors="strict")
    if not text.strip() or any(
            (ord(ch) < 32 and ch not in "\t\r\n") or 127 <= ord(ch) <= 159 for ch in text):
        raise ValueError("nonblank text without control characters required")
    return text


def _read_pinned(value, expected, installed_root, limit):
    if type(expected) is not str or not _HEX.fullmatch(expected):
        raise ValueError("explicit SHA-256 required")
    path = _selected_path(value, installed_root)
    raw = _read_stable(path, limit)
    if not hmac.compare_digest(digest(raw), expected):
        raise ValueError("selected bytes did not match")
    return raw


def _prepare_raw(raw, expected):
    text = _text(raw)
    source = Source.capture("selected-local-task", raw)
    rendered = render_intent(source, representation="json", limit=_MAX_RENDER,
                             allow_raw_fallback=False)
    if rendered.mode == "clarify":
        return dict(_SAFETY, status="CLARIFY", reason="CONFLICTING_OR_UNSPECIFIED_INTENT",
                    clarification_ranges=rendered.clarification_ranges)
    if rendered.mode != "json" or rendered.source_sha256 != expected:
        raise ValueError("request unavailable")
    fields = json.loads(rendered.payload)["records"]
    is_verbatim = len(fields) == 1 and fields[0]["role"] == "verbatim"
    if is_verbatim and any(
            (line.startswith("Ambiguity: ") and line[len("Ambiguity: "):].strip())
            or (line.startswith("Conflict: ") and line[len("Conflict: "):].strip())
            for line in re.split(r"[\r\n]", text)):
        # W06 treats mixed syntax as opaque; don't mint a packet carrying a
        # recognized explicit hold marker in otherwise unstructured text.
        raise ValueError("mixed explicit clarification marker")
    return dict(
        _SAFETY, status="UNSENT", origin="UNVERIFIED", selected_sha256=expected,
        representation="verbatim" if is_verbatim else "structured",
        instruction_request=dict(original_b64=base64.b64encode(rendered.payload).decode("ascii"),
                                 sha256=digest(rendered.payload), source_sha256=expected),
    )


def prepare(value, expected, installed_root):
    return _prepare_raw(_read_pinned(value, expected, installed_root, _MAX_INPUT), expected)


def main(argv, *, installed_root):
    try:
        if len(argv) != 4 or argv[::2] != ["--file", "--sha256"]:
            raise ValueError("select exactly one text file and digest")
        result = prepare(argv[1], argv[3], installed_root)
        wire = canonical(result)
        if len(wire) + 1 > _MAX_PACKET:
            raise ValueError("machine packet limit")
    except (OSError, ValueError, TypeError, RecursionError, KeyboardInterrupt):
        result = _HOLD
        wire = canonical(result)
    try:
        print(wire.decode("ascii"), flush=True)
    except (OSError, ValueError):
        return 2
    return 0 if result["status"] == "UNSENT" else 2
