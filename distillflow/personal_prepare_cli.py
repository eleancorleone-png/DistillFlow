"""Prepare an approved Windows FILE source and optional separately approved dependency.

Supply a previously retained SHA-256 and byte count for the exact source. This
does not discover files, grant external send authority, or apply/run Python.
Each selected source has its own retained digest, byte count and approval.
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

from .edit_intent_preflight import (
    ClarificationRequired, EditIntentPinError, check_task, edit_intent_option_attempted,
    edit_intent_sha256, report_clarification, report_edit_intent_hold,
)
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


class _ApproveOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, False):
            raise _Stop("ARGUMENTS")
        setattr(namespace, self.dest, True)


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


def _publish_spec(path, value):
    # Both names are in the private workspace. On Windows rename never
    # overwrites an existing name. On failure leave private staging untouched.
    if os.name != "nt":
        raise OSError("native no-overwrite move requires Windows")
    pending = path.with_suffix(".pending")
    _save_new(pending, value)
    os.rename(pending, path)


def _reply(status, **fields):
    print(json.dumps(dict(status=status, authorized_dispatch=False, **fields),
                     ensure_ascii=True, allow_nan=False))
    return 0 if status == "PREPARED" else 2


def _checked_options(args):
    if not args.approve_local_snapshot:
        raise _Stop("LOCAL_APPROVAL_REQUIRED")
    return _checked_scope(args)


def _checked_scope(args):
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


def _checked_dependency(args, work):
    fields = (args.dependency, args.dependency_sha256, args.dependency_length)
    if all(value is None for value in fields) and not args.approve_local_dependency:
        return None
    if any(value is None for value in fields) or not args.approve_local_dependency:
        raise _Stop("DEPENDENCY_APPROVAL_REQUIRED")
    if not re.fullmatch(r"[0-9a-f]{64}", args.dependency_sha256):
        raise _Stop("DEPENDENCY_EXPECTED_HASH")
    if (not re.fullmatch(r"[1-9][0-9]{0,3}", args.dependency_length)
            or int(args.dependency_length) > _MAX_VERSION):
        raise _Stop("DEPENDENCY_EXPECTED_LENGTH")
    try:
        dependency = _absolute(args.dependency)
    except _Stop as exc:
        raise _Stop("DEPENDENCY_PATH") from exc
    if dependency.suffix.lower() != ".py" or dependency.is_relative_to(work):
        raise _Stop("DEPENDENCY_PATH")
    return dependency, int(args.dependency_length)


def _label(path):
    # Retain the original single-source label rule.
    label = path.stem + ".py"
    if len(label) > 256 or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*\.py", label):
        return "selected.py"
    return label


class _RetainIntentOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, False):
            raise EditIntentPinError()
        setattr(namespace, self.dest, True)


def _prepare(args):
    source, work, length = _checked_options(args)
    picked = _checked_dependency(args, work)
    if os.name != "nt":
        raise _Stop("WINDOWS_REQUIRED")
    check_task(args.task)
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
    label = _label(source)
    dependency = None
    if picked is not None:
        dependency, dependency_length = picked
        try:
            dependency = engine.local_path(str(dependency))
            engine.require_long_path(dependency)
            dependency_info = engine.check_regular(dependency)
        except (OSError, engine.Refusal) as exc:
            raise _Stop("DEPENDENCY_PATH") from exc
        if dependency_info.st_size != dependency_length:
            raise _Stop("DEPENDENCY_LENGTH_MISMATCH")
        # The observed preflight metadata is not a cross-delivery identity
        # proof. Native FILE later binds each approved path, digest and length.
        if (str(source).casefold() == str(dependency).casefold()
                or (info.st_ino and info.st_ino == dependency_info.st_ino
                    and info.st_dev == dependency_info.st_dev)
                or args.sha256 == args.dependency_sha256):
            raise _Stop("DEPENDENCY_COLLISION")
        dependency_label = _label(dependency)
        if label.casefold() == dependency_label.casefold():
            raise _Stop("DEPENDENCY_LABEL_COLLISION")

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

    deliveries = {label: delivery}
    required = ()
    if dependency is not None:
        # Primary success is now authority-owned. No cleanup, replay or
        # publishing a single-source fallback after a second-task failure.
        try:
            second = files.approve_new(dependency, sha256=args.dependency_sha256,
                                       length=dependency_length)
            _save_new(work / "dependency-attempt.json", dict(
                version="DistillFlow.Personal.Prepare.Dependency/1", file_task_id=second.task,
                installation=asdict(files.installation), authorized_dispatch=False,
            ))
            deliveries[dependency_label] = files.deliver(second)
        except Exception:
            return _reply("HOLD", reason="DEPENDENCY_DELIVERY_UNAVAILABLE")
        required = (dependency_label,)
    installation = files.installation
    # R32 binds catalogue row order. The spec writer sorts JSON keys; use
    # that same order before pinning and validating or a later reader can
    # reconstruct a different catalogue even though both FILE receipts match.
    deliveries = dict(sorted(deliveries.items()))
    try:
        entries = tuple(LocalEntry(name, LocalVersion.from_delivery(item))
                        for name, item in deliveries.items())
        pin = manifest_sha256(installation, entries)
        with LocalContext.open(files, retained_installation=installation, entries=entries,
                               expected_manifest_sha256=pin) as view:
            try:
                # Exact R36 task/scope validation over the audited snapshot, not
                # another read of the source. No provider is constructed.
                CodeEdit(view).prepare(task=args.task, target=label, allowed=tuple(deliveries),
                                       symbol=args.symbol, required=required)
            except (InferenceError, SyntaxError, UnicodeError, ValueError,
                    OverflowError, RecursionError):
                return _reply("HOLD" if dependency is not None else "REJECTED", reason="EDIT_SCOPE")
        document = dict(installation=asdict(installation), files=deliveries, task=args.task,
                        target=label, symbol=args.symbol, required=list(required))
        extra = {}
        if getattr(args, "retain_edit_intent_pin", False):
            extra["edit_intent_sha256"] = edit_intent_sha256(document, pin)
        if dependency is None:
            _save_new(spec, document)
        else:
            _publish_spec(spec, document)
    except (FilePersonalError, LocalContextError, OSError, ValueError, TypeError):
        return _reply("HOLD", reason="SPEC_UNAVAILABLE")
    return _reply("PREPARED", spec=str(spec), manifest_sha256=pin, **extra)


def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    pin_attempted = edit_intent_option_attempted(raw)
    if pin_attempted and any(token in ("-h", "--help") for token in raw):
        return report_edit_intent_hold()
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
    parser.add_argument("--dependency", action=_Once, help="one separately approved absolute .py path")
    parser.add_argument("--dependency-sha256", action=_Once, help="separately retained dependency SHA-256")
    parser.add_argument("--dependency-length", action=_Once, help="separately retained dependency byte count")
    parser.add_argument("--approve-local-dependency", action=_ApproveOnce, nargs=0, default=False,
                        help="approve only this dependency for read-only offline context")
    parser.add_argument("--retain-edit-intent-pin", action=_RetainIntentOnce, nargs=0, default=False,
                        help="include a separate edit-intent digest in the successful prepare receipt")
    try:
        return _prepare(parser.parse_args(raw))
    except ClarificationRequired as exc:
        return report_clarification(exc)
    except EditIntentPinError:
        return report_edit_intent_hold()
    except _Stop as exc:
        if pin_attempted and exc.reason == "ARGUMENTS":
            return report_edit_intent_hold()
        return _reply("REJECTED", reason=exc.reason)
    except Exception:
        # Nothing leaks through unbounded exception text; not authority to retry.
        return _reply("HOLD", reason="PREPARATION_UNCERTAIN")


if __name__ == "__main__":
    raise SystemExit(main())
