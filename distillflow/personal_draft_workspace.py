"""Explicitly retain one selected personal offline draft; consistency, not provenance."""

from base64 import b64decode, b64encode
import json
import os
from pathlib import Path
import re
from secrets import token_hex
import stat
import sys
from uuid import UUID, uuid4

from .selected_task_intent import _MAX_DRAFT, _load_draft, _read_pinned, _selected_path
from .state import canonical, digest
from .task_result_handoff import _read_stable

_PROJECT = ".df-personal-offline-project.json"
_DRAFT = ".df-personal-offline-draft.json"
_PROJECT_SCHEMA = "DF-PERSONAL-OFFLINE-PROJECT/1"
_DRAFT_SCHEMA = "DF-PERSONAL-OFFLINE-DRAFT/1"
_SCOPE = "LOCAL_CONSISTENCY_ONLY"
_HEX = re.compile(r"[0-9a-f]{64}")
_PENDING = ".df-personal-offline-pending-"
_MANAGED = {_PROJECT, _DRAFT, ".df-workspace-bundles-v1", "protected-head.json",
            "protected-pending.json", "protected-transition.lock", "protected-writer.lock",
            "project.sqlite3"}
_MAX_PROJECT = 512
_MAX_ENVELOPE = 4 * ((_MAX_DRAFT + 2) // 3) + 768
_HOLD = "PERSONAL_DRAFT_WORKSPACE_HOLD"
_UNKNOWN = "PERSONAL_DRAFT_WORKSPACE_WRITE_UNKNOWN"


class _WriteUnknown(Exception):
    pass


def _need(condition):
    if not condition:
        raise ValueError(_HOLD)


def _project_id(value):
    _need(type(value) is str and len(value) == 36)
    key = UUID(value)
    _need(str(key) == value and key.version == 4)
    return value


def _plain_file(info):
    return (stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & 0x400
            and info.st_nlink == 1 and info.st_ino != 0)


def _read_file(path, limit):
    info = path.lstat()
    _need(_plain_file(info))
    raw = _read_stable(path, limit, before=info)
    after = path.lstat()
    _need(_plain_file(after) and os.path.samestat(info, after))
    return raw, after


def _document(path, limit):
    raw, _ = _read_file(path, limit)
    doc = json.loads(raw.decode("ascii"))
    _need(type(doc) is dict and canonical(doc) == raw)
    return doc


def _publish(root, name, raw, limit, entries, recheck, *, bind_staged_object=False, before_effect=None):
    """045-style create-new, flush, rebind, native no-replace, and read back."""
    target = root / name
    stage = root / (_PENDING + token_hex(16))
    recheck(entries)
    _need(not os.path.lexists(target) and os.name == "nt")
    # Create empty first. Before writing any draft bytes, independently
    # verify the child's actual inherited private ACL and pinned root.
    if before_effect is None:
        stream = stage.open("xb")
    else:
        before_effect()
        try:
            stream = stage.open("xb")
        except (Exception, KeyboardInterrupt) as error:
            # Creation was attempted; do not infer absence or reuse the name.
            raise _WriteUnknown from error
    try:
        with stream:
            initial = os.fstat(stream.fileno())
            _need(_plain_file(initial) and initial.st_size == 0)
        vetted = recheck(entries | {stage.name})
        if bind_staged_object:
            _need(_plain_file(vetted) and os.path.samestat(vetted, initial) and vetted.st_size == 0)
        # The deadline-protected caller writes unbuffered so close cannot
        # flush previously accepted bytes after the next admission check.
        with stage.open("r+b", buffering=-1 if before_effect is None else 0) as writable:
            staged = os.fstat(writable.fileno())
            _need(_plain_file(staged) and os.path.samestat(staged, initial) and staged.st_size == 0
                  and (not bind_staged_object or os.path.samestat(staged, vetted)))
            if before_effect is not None:
                before_effect()
            _need(writable.write(raw) == len(raw))
            writable.flush()
            os.fsync(writable.fileno())
        recheck(entries | {stage.name})
        data, info = _read_file(stage, limit)
        _need(data == raw)
        current = stage.lstat()
        _need(_plain_file(current) and os.path.samestat(current, info)
              and current.st_size == info.st_size and current.st_mtime_ns == info.st_mtime_ns
              and not os.path.lexists(target))
        # Windows os.rename rejects an already existing destination.
        if before_effect is not None:
            before_effect()
        os.rename(stage, target)
        recheck(entries | {name})
        saved, final = _read_file(target, limit)
        _need(saved == raw and os.path.samestat(info, final))
        recheck(entries | {name})
    except (Exception, KeyboardInterrupt) as error:
        # Never remove/overwrite a possibly authoritative object or retry.
        raise _WriteUnknown from error
    return final


def _open_envelope(path, expected):
    return _decode_envelope(_document(path, _MAX_ENVELOPE), expected)


def _decode_envelope(row, expected):
    _need(row.keys() == expected.keys() | {"wire_b64", "wire_sha256", "wire_size"}
          and all(row[key] == val for key, val in expected.items()))
    encoded = row["wire_b64"]
    size = row["wire_size"]
    pin = row["wire_sha256"]
    _need(type(encoded) is str and len(encoded) <= 4 * ((_MAX_DRAFT + 2) // 3)
          and type(size) is int and 0 < size <= _MAX_DRAFT
          and type(pin) is str and _HEX.fullmatch(pin))
    wire = b64decode(encoded, validate=True)
    _need(b64encode(wire).decode("ascii") == encoded and len(wire) == size and digest(wire) == pin
          )
    _, _, prepared = _load_draft(wire)
    _need(prepared["status"] == "UNSENT" and prepared["representation"] == "structured")
    return {"draft": prepared, "draft_size": size, "draft_sha256": pin,
            "draft_capsule_b64": encoded}


def operate(argv, installed_root, *, guard):
    _need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site
          and sys.dont_write_bytecode and len(argv) >= 3 and argv[1] == "--directory")
    verb, raw = argv[0], argv[2]
    root = Path(raw)
    if verb == "create":
        _need(len(argv) == 4 and argv[3] == "--confirm-create")
        project = str(uuid4())
        entries = set()
    elif verb == "save":
        _need(len(argv) == 10 and argv[3:9:2] == ["--project-id","--draft-capsule","--draft-capsule-sha256"]
              and argv[9] == "--confirm-save")
        project = _project_id(argv[4])
        entries = {_PROJECT}
    else:
        _need(verb == "open" and len(argv) == 5 and argv[3] == "--project-id")
        project = _project_id(argv[4])
        entries = {_PROJECT, _DRAFT}
    scope = {"project_id": project, "scope": _SCOPE}

    with guard(raw, installed_root, expected_entries=entries, personal_draft=True) as bound:
        def recheck(expected_entries):
            with guard(raw, installed_root, expected_entries=expected_entries,
                       personal_draft=True) as current:
                _need(current == bound)

        expected = {"schema": _PROJECT_SCHEMA, "project_id": project, "root_binding": bound}
        if verb == "create":
            _publish(root, _PROJECT, canonical(expected), _MAX_PROJECT, entries, recheck)
            return {"status":"LOCAL_DRAFT_PROJECT_CREATED", **scope}

        _need(_document(root / _PROJECT, _MAX_PROJECT) == expected)
        envelope = {**expected, "schema": _DRAFT_SCHEMA}
        if verb == "save":
            source, pin = argv[6], argv[8]
            chosen = _selected_path(source, installed_root)
            _need(not chosen.is_relative_to(root) and chosen.name.casefold() not in _MANAGED
                  and not chosen.name.casefold().startswith(_PENDING))
            for parent in chosen.parents:
                for marker in _MANAGED:
                    try:
                        (parent / marker).lstat()
                    except FileNotFoundError:
                        continue
                    raise ValueError(_HOLD)
            # Independent whole-wire pin is necessary at external ingress;
            # keep exact validated bytes, including any accepted line ending.
            wire = _read_pinned(source, pin, installed_root, _MAX_DRAFT)
            _, _, prepared = _load_draft(wire)
            _need(prepared["status"] == "UNSENT" and prepared["representation"] == "structured")
            whole = digest(wire)
            safe_wire = b64encode(wire).decode("ascii")
            envelope.update(wire_b64=safe_wire, wire_sha256=whole, wire_size=len(wire))
            _need(_document(root / _PROJECT, _MAX_PROJECT) == expected)
            _publish(root, _DRAFT, canonical(envelope), _MAX_ENVELOPE, entries, recheck)
            return {"status":"LOCAL_DRAFT_SAVED", "draft_sha256":whole, **scope}

        result = _open_envelope(root / _DRAFT, envelope)
        _need(_document(root / _PROJECT, _MAX_PROJECT) == expected)
        recheck(entries)
        return {"status":"LOCAL_DRAFT_OPENED", **scope, **result}


def main(argv, *, installed_root, guard):
    try:
        result = operate(argv, installed_root, guard=guard)
    except _WriteUnknown:
        print(_UNKNOWN, file=sys.stderr)
        return 2
    except (Exception, KeyboardInterrupt):
        print(_HOLD, file=sys.stderr)
        return 2
    try:
        print(canonical(result).decode("ascii"), flush=True)
    except (OSError, ValueError, KeyboardInterrupt):
        print(_UNKNOWN if argv[:1] in (["create"],["save"]) else _HOLD, file=sys.stderr)
        return 2
    return 0
