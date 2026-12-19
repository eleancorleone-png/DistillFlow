"""Guide one confirmed first draft into the existing Windows personal layout."""

from base64 import b64decode, b64encode
from hmac import compare_digest
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import sys
from time import monotonic
from uuid import uuid4

from .handoff_review_cli import _read_line
from .one_local_reviewed_revision import _eligible_revision, _identity
from .personal_draft_workspace import (
    _DRAFT, _DRAFT_SCHEMA, _MAX_ENVELOPE, _MAX_PROJECT, _PROJECT, _PROJECT_SCHEMA,
    _WriteUnknown, _document, _need, _publish,
)
from .selected_task_intent import (
    _MAX_DRAFT, _MAX_INPUT, _MAX_PACKET, _draft_capsule, _load_draft, _prepare_raw,
    _read_pinned,
)
from .state import canonical, digest

_HOLD = "GUIDED_FIRST_OFFLINE_DRAFT_HOLD"
_UNKNOWN = "GUIDED_FIRST_OFFLINE_DRAFT_WRITE_UNKNOWN"
_FLAGS = ["--directory", "--task-source", "--task-source-sha256"]
_EMPTY = frozenset()
_CREATED = frozenset({_PROJECT})


def _emit(row):
    data = canonical(row) + b"\n"
    _need(len(data) <= _MAX_PACKET)
    _need(sys.stdout.buffer.write(data) == len(data))
    sys.stdout.buffer.flush()


def _confirm(action, project, binding):
    challenge = digest(canonical(["DF-GUIDED-FIRST-OFFLINE-DRAFT/1", action, project,
                                  binding, token_hex(32)]))
    stop = monotonic() + 60
    _emit({"status": "CONFIRM_" + action, "project_id": project["project_id"],
           "challenge": challenge})
    reply = _read_line(stop - monotonic())
    line = f"CONFIRM {action} {challenge}".encode("ascii")
    _need(type(reply) is bytes and compare_digest(reply, line) and monotonic() < stop)
    return stop


def _guide(argv, installed_root, guard, state):
    _need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
          and len(argv) == 6 and argv[::2] == _FLAGS)
    directory, source, pin = argv[1::2]
    _need(re.fullmatch(r"[a-f0-9]{64}", pin))
    root = Path(directory)
    with guard(directory, installed_root, expected_entries=_EMPTY, personal_draft=True) as seal:
        chosen = _eligible_revision(source, installed_root, directory)
        identity = _identity(chosen)

        def capture():
            current = _eligible_revision(source, installed_root, directory)
            _need(current == chosen and _identity(current) == identity)
            raw = _read_pinned(str(current), pin, installed_root, _MAX_INPUT)
            _need(_eligible_revision(source, installed_root, directory) == current
                  and _identity(current) == identity)
            return raw

        original = capture()
        packet = _prepare_raw(original, pin)
        wire = canonical(_draft_capsule(original, pin, packet)) + b"\r\n"
        _need(len(wire) <= _MAX_DRAFT and _load_draft(wire) == (original, pin, packet))
        projection = json.loads(b64decode(packet["instruction_request"]["original_b64"], validate=True))
        preview = {"status": "UNSENT_PREVIEW", "w06": projection}
        preview_bytes = canonical(preview) + b"\n"
        _need(len(preview_bytes) <= _MAX_PACKET)

        project_id = str(uuid4())
        project = {"schema": _PROJECT_SCHEMA, "project_id": project_id, "root_binding": seal}
        marker = canonical(project)
        wire_pin = digest(wire)
        envelope = canonical({**project, "schema": _DRAFT_SCHEMA,
                              "wire_b64": b64encode(wire).decode("ascii"),
                              "wire_sha256": wire_pin, "wire_size": len(wire)})
        _need(len(envelope) <= _MAX_ENVELOPE)

        def check(entries):
            with guard(directory, installed_root, expected_entries=entries, personal_draft=True) as now:
                _need(now == seal)

        def recheck(entries, expires, *, saving):
            check(entries)
            if saving:
                _need(_document(root / _PROJECT, _MAX_PROJECT) == project)
            # Verify current eligibility and the independent original-byte pin;
            # only the already prepared, reviewed wire can be persisted.
            _need(capture() == original and monotonic() < expires)

        create_until = _confirm("CREATE", project, [str(chosen), identity, pin])
        _publish(root, _PROJECT, marker, _MAX_PROJECT, _EMPTY,
                 lambda entries: recheck(entries, create_until, saving=False))
        state["created"] = project_id

        check(_CREATED)
        _need(_document(root / _PROJECT, _MAX_PROJECT) == project and capture() == original)
        _emit(preview)
        save_until = _confirm("SAVE", project, [str(chosen), identity, pin, digest(marker),
                                               wire_pin, digest(preview_bytes)])
        _publish(root, _DRAFT, envelope, _MAX_ENVELOPE, _CREATED,
                 lambda entries: recheck(entries, save_until, saving=True))
        state["saved"] = True
        _emit({"status": "SAVED", "project_id": project_id})


def main(argv, *, installed_root, guard):
    state = {}
    try:
        _guide(argv, installed_root, guard, state)
    except _WriteUnknown:
        print(_UNKNOWN, file=sys.stderr)
        return 2
    except (Exception, KeyboardInterrupt):
        if state.get("saved"):
            # The durable result and a failed stdout receipt are distinct.
            print("GUIDED_FIRST_OFFLINE_DRAFT_RECEIPT_UNKNOWN", file=sys.stderr)
            return 2
        if "created" in state:
            try:
                _emit({"status": "CREATED_NOT_SAVED", "project_id": state["created"]})
            except (OSError, ValueError, KeyboardInterrupt):
                print("GUIDED_FIRST_OFFLINE_DRAFT_CREATED_NOT_SAVED", file=sys.stderr)
                return 2
        print(_HOLD, file=sys.stderr)
        return 2
    return 0
