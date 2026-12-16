"""Prepare one explicitly approved Windows FILE snapshot for offline R36 review.

Supply a previously retained SHA-256 and byte count for the exact source. This
does not discover files, grant external send authority, or apply/run Python.
Choose a new work directory under a local parent writable only by the trusted
operator and their system administrators. Keep the spec, database, and review
artifact private; the new directory inherits the parent permissions.
"""

import argparse
from dataclasses import asdict
import json
import keyword
import os
from pathlib import Path
import re

from ._ollama import InferenceError, wire
from .code_edit import CodeEdit
from .file_personal import FilePersonal, FilePersonalError, _engine
from .local_context import LocalContext, LocalContextError, LocalEntry, LocalVersion, _MAX_VERSION, manifest_sha256


class _Stop(Exception):
    def __init__(self, reason):
        self.reason = reason


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse errors can echo path, task text, or another supplied value.
        raise _Stop("ARGUMENTS")


class _Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            raise _Stop("ARGUMENTS")
        setattr(namespace, self.dest, values)


def _absolute(raw):
    spelling = raw.replace("/", "\\")
    path = Path(spelling)
    if (not re.match(r"^[A-Za-z]:\\", spelling) or not path.is_absolute()
            or str(path) != spelling or ".." in path.parts or path == Path(path.anchor)):
        raise _Stop("ABSOLUTE_LOCAL_PATH_REQUIRED")
    return path


def _save_new(path, value):
    data = wire(value)
    with path.open("xb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _reply(status, **fields):
    print(json.dumps(dict(status=status, authorized_dispatch=False, **fields),
                     ensure_ascii=True, allow_nan=False))
    return 0 if status == "PREPARED" else 2


def _checked_options(args):
    if not args.approve_local_snapshot:
        raise _Stop("LOCAL_APPROVAL_REQUIRED")
    if not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        raise _Stop("EXPECTED_HASH")
    if not re.fullmatch(r"[1-9][0-9]{0,3}", args.length) or int(args.length) > _MAX_VERSION:
        raise _Stop("EXPECTED_LENGTH")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", args.project):
        raise _Stop("PROJECT_ID")
    if (len(args.symbol) > 256 or not args.symbol.isidentifier()
            or keyword.iskeyword(args.symbol)):
        raise _Stop("SYMBOL")
    try:
        if not args.task.strip() or len(args.task.encode("utf-8")) > 8192:
            raise _Stop("TASK")
        args.symbol.encode("utf-8")
    except UnicodeError as exc:
        raise _Stop("TEXT_ENCODING") from exc

    source = _absolute(args.source)
    work = _absolute(args.work)
    if source.suffix.lower() != ".py" or source.is_relative_to(work):
        raise _Stop("SOURCE_PATH")
    return source, work, int(args.length)


def _prepare(args):
    source, work, length = _checked_options(args)
    if os.name != "nt":
        raise _Stop("WINDOWS_REQUIRED")
    engine = _engine()
    # Path and file metadata checks only. No source data opens before FILE has
    # consumed the explicit approval and committed its native reservation.
    try:
        work = engine.local_path(str(work))
        engine.require_long_path(work.parent)
    except (OSError, engine.Refusal) as exc:
        raise _Stop("WORK_PATH") from exc
    try:
        source = engine.local_path(str(source))
        engine.require_long_path(source)
        info = engine.check_regular(source)
    except (OSError, engine.Refusal) as exc:
        raise _Stop("SOURCE_PATH") from exc
    if info.st_size != length:
        raise _Stop("LENGTH_MISMATCH")

    try:
        work.mkdir(mode=0o700)
    except FileExistsError as exc:
        raise _Stop("WORK_EXISTS") from exc
    except OSError:
        return _reply("HOLD", reason="WORK_CREATE_UNCERTAIN")

    # Work has been claimed. Never overwrite, clean it up, or replay a failed
    # attempt. The authoritative task state stays in the native FILE database.
    try:
        spec = engine.local_path(str(work / "edit-spec.json"))
        engine.require_long_path(work)
        files = FilePersonal.initialize(work / "local.p30db", principal_id="operator",
                                        project_id=args.project)
        approval = files.approve_new(source, sha256=args.sha256, length=length)
        _save_new(work / "intake-attempt.json", dict(
            version="DistillFlow.Personal.Prepare/1", file_task_id=approval.task,
            installation=asdict(files.installation), authorized_dispatch=False,
        ))
        delivery = files.deliver(approval)
    except FilePersonalError as exc:
        if exc.reason in {"HASH_MISMATCH", "LENGTH_MISMATCH"}:
            return _reply("REJECTED", reason=exc.reason)
        return _reply("HOLD", reason="FILE_ATTEMPT_UNCERTAIN")
    except Exception:
        return _reply("HOLD", reason="FILE_ATTEMPT_UNCERTAIN")

    # Labels are logical, not a path to revisit. Preserve simple names when
    # possible; use one static label for any other approved Windows .py name.
    label = source.stem + ".py"
    if len(label) > 256 or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*\.py", label):
        label = "selected.py"
    installation = files.installation
    entries = (LocalEntry(label, LocalVersion.from_delivery(delivery)),)
    try:
        pin = manifest_sha256(installation, entries)
        with LocalContext.open(files, retained_installation=installation, entries=entries,
                               expected_manifest_sha256=pin) as view:
            try:
                # Exact R36 task/scope validation over the audited snapshot, not
                # another read of the source. No provider is constructed.
                CodeEdit(view).prepare(task=args.task, target=label, allowed=(label,),
                                       symbol=args.symbol)
            except (InferenceError, SyntaxError, UnicodeError, ValueError,
                    OverflowError, RecursionError):
                return _reply("REJECTED", reason="EDIT_SCOPE")
        _save_new(spec, dict(installation=asdict(installation), files={label: delivery},
                             task=args.task, target=label, symbol=args.symbol, required=[]))
    except (FilePersonalError, LocalContextError, OSError, ValueError, TypeError):
        return _reply("HOLD", reason="SPEC_UNAVAILABLE")
    return _reply("PREPARED", spec=str(spec), manifest_sha256=pin)


def main(argv=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source", required=True, action=_Once, help="one absolute local .py path")
    parser.add_argument("--sha256", required=True, action=_Once, help="previously retained SHA-256")
    parser.add_argument("--length", required=True, action=_Once, help="previously retained byte count")
    parser.add_argument("--project", required=True, action=_Once, help="local project identifier")
    parser.add_argument("--symbol", required=True, action=_Once, help="one top-level function")
    parser.add_argument("--task", required=True, action=_Once, help="local edit task (not sent)")
    parser.add_argument("--work", required=True, action=_Once, help="new absolute private workspace")
    parser.add_argument("--approve-local-snapshot", action="store_true",
                        help="approve only this source, digest, size, project, symbol, and task")
    try:
        return _prepare(parser.parse_args(argv))
    except _Stop as exc:
        return _reply("REJECTED", reason=exc.reason)
    except Exception:
        # Nothing leaks through unbounded exception text; not authority to retry.
        return _reply("HOLD", reason="PREPARATION_UNCERTAIN")


if __name__ == "__main__":
    raise SystemExit(main())
