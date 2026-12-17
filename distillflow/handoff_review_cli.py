"""Installed review and explicit continuation of one fixed public W09 fixture."""
import argparse
from contextlib import closing
from dataclasses import asdict
import hmac
import json
import os
from pathlib import Path
from queue import Empty, Queue
import secrets
import stat
import sys
from threading import Thread
import time

from . import fixture_handoff as handoff
from . import recovery
from .channels import (AdapterCapability, Qualification, RouteApproval, RouteRequest,
                       SyntheticEndpoint, SyntheticRoute, preview_disposition,
                       required_fixture_capabilities)
from .contracts import Command
from .personal_rt_coverage_cli import _linux_local_paths, _local_stage_path, _path_components
from .state import FixtureAuthority, Session, State, canonical, digest
from .workspace import SelectedHandoff, read_workspace_summary


_TASK = "fixture-installed"
_ARTIFACT = "fixture-artifact"
_INPUT_SECONDS = 30
_MAX_LINE = 160


class _BadArguments(ValueError):
    pass


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _BadArguments()


class _Once(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            raise _BadArguments()
        setattr(namespace, self.dest, values)


def _emit(record):
    line = (json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode("ascii")
    fd = sys.stdout.fileno()
    # A raw complete write makes the prompt visible before input and leaves
    # nothing buffered to re-flush at teardown if the consumer closed output.
    while line:
        n = os.write(fd, line)
        if n <= 0:
            raise OSError("output_closed")
        line = line[n:]


def _terminal(status, reason):
    return dict(status=status, reason=reason, synthetic_only=True, release=False)


def _now():
    return time.monotonic()


def _fresh_challenge():
    return secrets.token_hex(32)


def _read_line(timeout_seconds):
    """Read one bounded byte line, or end with no authorization on EOF/timeout."""
    if timeout_seconds <= 0:
        raise TimeoutError()
    result = Queue(maxsize=1)
    fd = os.dup(sys.stdin.fileno())

    def read():
        # Do not use buffered stdin: a daemon blocked in a Python buffered read
        # can hold its lock through interpreter shutdown. A raw descriptor may
        # remain blocked until this one-shot child exits on timeout.
        out = bytearray()
        try:
            while len(out) < _MAX_LINE:
                byte = os.read(fd, 1)
                if not byte:
                    result.put(None if not out else ValueError())
                    return
                if byte == b"\n":
                    result.put(bytes(out).removesuffix(b"\r"))
                    return
                if byte not in b"\r" and not 32 <= byte[0] <= 126:
                    result.put(ValueError())
                    return
                out.extend(byte)
            result.put(ValueError())
        except OSError:
            result.put(ValueError())
        finally:
            os.close(fd)

    reader = Thread(target=read, daemon=True)
    try:
        reader.start()
    except BaseException:
        os.close(fd)
        raise
    try:
        value = result.get(timeout=timeout_seconds)
    except Empty:
        raise TimeoutError() from None
    if isinstance(value, ValueError):
        raise value
    return value


def _new_store(work, installed_root):
    path = _local_stage_path(work)
    root = Path(installed_root).resolve(strict=True)
    if path == root or root in path.parents or path in root.parents:
        raise ValueError("installation_scope")
    _path_components(path, directory=True, allow_missing_leaf=True)
    if os.name == "nt":
        import ctypes
        from ._file_personal_r30 import require_long_path

        if ctypes.WinDLL("shell32", use_last_error=True).IsUserAnAdmin():
            raise ValueError("ordinary_scope")
        # Windows inherits the operator's private parent ACL. No ACL claim or
        # change is made; canonical fixed-local paths and reparse checks apply.
        require_long_path(path.parent)
    else:
        _linux_local_paths((path.parent,))
        parent = path.parent.lstat()
        if os.geteuid() == 0 or parent.st_uid != os.geteuid() or stat.S_IMODE(parent.st_mode) & 0o077:
            raise ValueError("private_scope")
    # Exclusive leaf creation works for existing directories, files or links;
    # the single store below is only ever created inside our newly empty leaf.
    path.mkdir(mode=0o700, exist_ok=False)
    _path_components(path, directory=True)
    return path / "fixture.sqlite"


def _reopen(path, authority):
    _path_components(path, directory=False)
    return State(path, authority)


def _adapter(channel, model):
    return AdapterCapability(channel, model, "1", "1", "fixture-zero", 0, 8192,
                             ("text_echo", "multiline_text"))


def _progress(store, actor, selection):
    out = read_workspace_summary(store, actor, selected_handoff=selection)
    return out["handoff_progress"]


def _fixed_route_endpoint(dst, opened_ms, expires_ms):
    # Fixed local observation, not independent external qualification or authority.
    return SyntheticEndpoint(dst, Qualification(dst.binding(), "supported_and_authorized",
                                                 "fixture:review-echo", opened_ms, expires_ms))


def _route_checkpoint(current, oracle, actor, destination, staged_request, stage_pin,
                      opened_ms, expires_ms):
    # Called while holding the same live FixtureAuthority lock as continuation.
    if not (oracle.permits(actor, "read") and oracle.permits(actor, "write")):
        raise ValueError("current scope unavailable")
    stage, request, claim, result = handoff._open(current, actor, _TASK, stage_pin)
    if (claim is not None or result is not None or request != staged_request
            or stage["destination_adapter"] != destination.binding()
            or stage["destination_model"] != destination.model_id):
        raise ValueError("current suspension unavailable")
    endpoint = _fixed_route_endpoint(destination, opened_ms, expires_ms)
    revision = current.revision(actor)
    now = int(_now() * 1000)
    reason = preview_disposition(endpoint, request, now)
    cap, qual = endpoint.capability, endpoint.qualification
    if reason == "eligible" and (cap != destination or endpoint.fixture_outcome != "echo"
                                or request.budget_units != 0 or cap.attempt_units != 0):
        reason = "fixed_route_scope_mismatch"
    pin = digest(canonical(["DF.049.FIXED_HANDOFF_DECISION", stage_pin, request.binding(),
                            asdict(endpoint), actor.project_id, actor.principal_id,
                            oracle.acl_revision, revision, opened_ms, expires_ms, reason]))
    projection = dict(channel=destination.channel_id, model=destination.model_id,
                      protocol_version=cap.protocol_version, capabilities=list(cap.capabilities),
                      max_input_chars=cap.max_input_chars,
                      required_capabilities=list(required_fixture_capabilities(request)),
                      available=endpoint.available,
                      qualification="unknown" if qual is None else qual.status,
                      synthetic_budget_units=request.budget_units,
                      synthetic_attempt_units=cap.attempt_units, reason=reason,
                      decision_sha256=pin)
    return request, endpoint, now, projection


def _run(work, installed_root):
    oracle = FixtureAuthority()
    actor = Session("fixture-owner", "fixture-w09")
    src = _adapter("fixture-src", "fixture-alpha")
    dst = _adapter("fixture-dst", "fixture-beta")
    path = _new_store(work, installed_root)
    oracle.set_grant(actor, read=True, write=True)
    with closing(State(path, oracle, create=True)) as created:
        created.create_project(actor)
        created.submit(actor, Command("1", _ARTIFACT, actor.principal_id, actor.project_id,
                              str(created.revision(actor)), "put_artifact",
                              dict(id=_ARTIFACT, bytes_hex=handoff.PUBLIC_SAMPLE.hex(),
                                   content_type="text/plain", source="fixture-public",
                                   retention_class="synthetic_local_only")))
        staged = handoff.stage(created, actor, task_id=_TASK, source_artifact=_ARTIFACT,
                               source_sha256=digest(handoff.PUBLIC_SAMPLE), source=src, destination=dst)
    pin, request = staged["stage_sha256"], staged["request"]
    if not (type(request) is RouteRequest and request.project_id == actor.project_id
            and request.task_id == _TASK and request.fixture.fixture_id == _TASK
            and request.task_revision == digest(handoff.PUBLIC_SAMPLE) and request.budget_units == 0):
        return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")
    selection = SelectedHandoff(_TASK, pin)
    opened = _now()
    deadline = opened + _INPUT_SECONDS
    opened_ms, expires_ms = int(opened * 1000), int(deadline * 1000)
    try:
        with closing(_reopen(path, oracle)) as reopened:
            with oracle._lock:
                progress = _progress(reopened, actor, selection)
                if progress != {"status": "SUSPENDED", "next_step": "VIEW_ONLY", "synthetic_only": True}:
                    return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")
                epoch = oracle.acl_revision
                _, _, shown_now, decision = _route_checkpoint(reopened, oracle, actor, dst,
                                                              request, pin, opened_ms, expires_ms)
        if shown_now >= expires_ms:
            return _terminal("UNAVAILABLE", "CONFIRMATION_TIMEOUT")
    except (Exception, KeyboardInterrupt):
        return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")
    if decision["reason"] != "eligible":
        return dict(_terminal("UNAVAILABLE", "ROUTE_UNAVAILABLE"), route_decision=decision)
    challenge = digest(canonical(["DF.049.CURRENT_SYNTHETIC_ECHO", _fresh_challenge(),
                                  pin, decision["decision_sha256"], deadline]))
    confirm = f"CONFIRM SYNTHETIC_ECHO {pin} {challenge}"
    _emit(dict(progress, release=False, task=_TASK,
               source="fixture-src/fixture-alpha", destination="fixture-dst/fixture-beta",
               operation="ONE_DESTINATION_ECHO", cost_units=0, writes="LOCAL_FIXTURE_STORE_ONLY",
               timeout_seconds=_INPUT_SECONDS, confirm=confirm, cancel="CANCEL",
               route_decision=decision))
    try:
        choice = _read_line(deadline - _now())
    except TimeoutError:
        return _terminal("UNAVAILABLE", "CONFIRMATION_TIMEOUT")
    except (ValueError, OSError):
        return _terminal("UNAVAILABLE", "CONFIRMATION_REJECTED")
    if choice is None or choice == b"CANCEL":
        return _terminal("CANCELLED", "NOT_CONFIRMED")
    if type(choice) is not bytes or not hmac.compare_digest(choice, confirm.encode("ascii")):
        return _terminal("UNAVAILABLE", "CONFIRMATION_REJECTED")

    attempted = False
    returned_continued = False
    try:
        with closing(_reopen(path, oracle)) as current:
            with oracle._lock:
                progress = _progress(current, actor, selection)
                if (progress != {"status": "SUSPENDED", "next_step": "VIEW_ONLY", "synthetic_only": True}
                        or not oracle.permits(actor, "read") or not oracle.permits(actor, "write")
                        or oracle.acl_revision != epoch):
                    return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")
                selected_request, endpoint, now, current_decision = _route_checkpoint(
                    current, oracle, actor, dst, request, pin, opened_ms, expires_ms)
                if now >= expires_ms:
                    return _terminal("UNAVAILABLE", "CONFIRMATION_TIMEOUT")
                if (current_decision["reason"] != "eligible"
                        or not hmac.compare_digest(current_decision["decision_sha256"],
                                                   decision["decision_sha256"])):
                    return _terminal("UNAVAILABLE", "ROUTE_DECISION_CHANGED")
                # Freeze the last valid time for the original approval and evaluator.
                now = int(_now() * 1000)
                if now >= expires_ms:
                    return _terminal("UNAVAILABLE", "CONFIRMATION_TIMEOUT")
                if preview_disposition(endpoint, selected_request, now) != "eligible":
                    return _terminal("UNAVAILABLE", "ROUTE_DECISION_CHANGED")
                approval = RouteApproval("fixture:review:" + challenge, selected_request.binding(),
                                         (endpoint.capability.binding(),), 0, now, expires_ms,
                                         SyntheticRoute.POLICY_REVISION)
                attempted = True
                observed = handoff.continue_fixture(current, actor, task_id=_TASK,
                                  expected_stage_sha256=pin, endpoint=endpoint,
                                  approval=approval, now=now)
                returned_continued = (observed.get("status") == "FIXTURE_CONTINUED"
                                      and observed.get("synthetic_only") is True and observed.get("release") is False)
    except (Exception, KeyboardInterrupt):
        returned_continued = False
        if not attempted:
            return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")

    # One read-only observation, never use saved state to reacquire authorization
    # or to issue a second action. An exception after calling is not success.
    try:
        with closing(_reopen(path, oracle)) as after:
            progress = _progress(after, actor, selection)
    except (Exception, KeyboardInterrupt):
        return _terminal("UNKNOWN", "CONTINUATION_UNCONFIRMED")
    if progress == {"status": "FIXTURE_CONTINUED", "next_step": "NO_ACTION", "synthetic_only": True} and returned_continued:
        return _terminal("FIXTURE_CONTINUED", "CONFIRMED_SYNTHETIC_ECHO")
    if progress == {"status": "HOLD_NO_REPLAY", "next_step": "CHECK_MANUALLY", "synthetic_only": True}:
        return _terminal("HOLD_NO_REPLAY", "CLAIM_RETAINED_NO_REPLAY")
    if progress == {"status": "UNAVAILABLE", "next_step": "NONE", "synthetic_only": True}:
        return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")
    return _terminal("UNKNOWN", "CONTINUATION_UNCONFIRMED")


def main(argv=None, *, installed_root=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--work", required=True, action=_Once)
    parser.add_argument("--fallback", action=_Once, nargs=0)
    try:
        args = parser.parse_args(argv)
        if installed_root is None:
            raise _BadArguments()
        if args.fallback is not None:
            from .fixture_fallback import run
            out = run(args.work, installed_root)
        else:
            out = _run(args.work, installed_root)
    except (Exception, KeyboardInterrupt):
        out = _terminal("UNAVAILABLE", "INPUT_OR_SCOPE_UNAVAILABLE")
    try:
        _emit(out)
    except (OSError, ValueError):
        # Once stdout is lost do not retry a prompt, emit raw diagnostics,
        # change any retained fixture state, or imply successful delivery.
        return 2
    return 0 if out["status"] in ("FIXTURE_CONTINUED", "CANCELLED") else 2


_RESTORE_SOURCE = "fixture.sqlite"
_RESTORE_COPY = "recovered.sqlite"
_RESTORE_STAGE = f"w09-fixture:{_TASK}:stage"
_RESTORE_BASE = dict(dispatch=False, release=False, execution_eligible=False,
                     synthetic_only=True)


def _restore_need(condition):
    if not condition:
        raise ValueError("recovery scope unavailable")


def _restore_target(work, target):
    _path_components(work, directory=True)
    _restore_need(target == work / _RESTORE_COPY
                  and {p.name for p in work.iterdir()} == {_RESTORE_SOURCE})


def _restore_file_pin(path):
    _path_components(path, directory=False)
    before = path.lstat()
    with path.open("rb") as handle:
        _restore_need(os.path.samestat(before, os.fstat(handle.fileno())))
        raw = handle.read(1024 * 1024 + 1)
    after = path.lstat()
    identity = lambda st: (st.st_dev, st.st_ino, st.st_size,
                           st.st_mtime_ns, st.st_ctime_ns, st.st_nlink)
    _restore_need(0 < before.st_size == len(raw) <= 1024 * 1024
                  and identity(before) == identity(after))
    return identity(after), digest(raw)


def _restore_categories(artifact, history, stage_pin, actor, epoch):
    _restore_need(artifact == [dict(
        type="artifact", id=_ARTIFACT, digest=digest(handoff.PUBLIC_SAMPLE),
        bytes_hex=handoff.PUBLIC_SAMPLE.hex(), content_type="text/plain",
        source="fixture-public", retention_class="synthetic_local_only",
        acl_revision=epoch)] and len(history) == 1)
    row = history[0]
    _restore_need(set(row) == {"type", "id", "body"} and row["type"] == "record"
                  and row["id"] == _RESTORE_STAGE and digest(canonical(row["body"])) == stage_pin
                  and row["body"].get("project_id") == actor.project_id
                  and row["body"].get("task_id") == _TASK)


def _restore_checkpoint(package, actor, stage_pin, creation_epoch):
    categories = package["categories"]
    _restore_need(set(categories) == {"user_data", "history", "memory", "configuration"}
                  and categories["memory"] == categories["configuration"] == []
                  and package["manifest"]["project_id"] == actor.project_id
                  and package["manifest"]["project_revision"] == 2)
    _restore_categories(categories["user_data"], categories["history"], stage_pin, actor,
                        creation_epoch)
    commands = package["commands"]
    _restore_need(len(commands) == 2 and [c["id"] for c in commands] == [_ARTIFACT, _RESTORE_STAGE])
    for revision, command in enumerate(commands, 1):
        _restore_need(command["principal"] == actor.principal_id
                      and command["result"] == dict(
                          revision=revision, authorization="synthetic_fixture_only",
                          evidence_ref=command["id"]))


def _restore_work(raw, installed_root):
    work = _local_stage_path(raw)
    root = Path(installed_root).resolve(strict=True)
    _path_components(work, directory=True)
    _restore_need(str(work) == raw and str(Path.cwd()) == raw
                  and work != work.parent and work != Path.home()
                  and not work.is_relative_to(root) and not root.is_relative_to(work)
                  and not any(os.path.lexists(p / name) for p in (work, *work.parents)
                              for name in (".git", ".distillflow"))
                  and not any(work.iterdir()))
    if sys.platform.startswith("linux"):
        _linux_local_paths((work,))
        meta = work.lstat()
        _restore_need(os.geteuid() != 0 and meta.st_uid == os.geteuid()
                      and stat.S_IMODE(meta.st_mode) == 0o700)
    else:
        _restore_need(os.name == "nt")
    return work


def _run_restore(work, *, recheck=lambda: True, emit=_emit, read=_read_line,
                 mark=lambda _: None):
    mark("SOURCE_SETUP")
    oracle = FixtureAuthority()
    actor = Session("fixture-owner", "fixture-w09")
    source, target = work / _RESTORE_SOURCE, work / _RESTORE_COPY
    _restore_need(not any(work.iterdir()))
    oracle.set_grant(actor, read=True, write=True, backup=True)
    creation_epoch = oracle.acl_revision
    src = _adapter("fixture-src", "fixture-alpha")
    dst = _adapter("fixture-dst", "fixture-beta")
    with closing(State(source, oracle, create=True)) as initial:
        initial.create_project(actor)
        initial.submit(actor, Command("1", _ARTIFACT, actor.principal_id, actor.project_id,
                        str(initial.revision(actor)), "put_artifact",
                        dict(id=_ARTIFACT, bytes_hex=handoff.PUBLIC_SAMPLE.hex(),
                             content_type="text/plain", source="fixture-public",
                             retention_class="synthetic_local_only")))
        staged = handoff.stage(initial, actor, task_id=_TASK, source_artifact=_ARTIFACT,
                               source_sha256=digest(handoff.PUBLIC_SAMPLE), source=src,
                               destination=dst)
        stage_pin = staged["stage_sha256"]
        selection = SelectedHandoff(_TASK, stage_pin)
        suspended = {"status": "SUSPENDED", "next_step": "VIEW_ONLY", "synthetic_only": True}
        _restore_need(_progress(initial, actor, selection) == suspended)
        oracle.set_grant(actor, read=True, backup=True)
        package = initial.backup_project(actor)
    mark("FIXED_CHECKPOINT")
    _restore_checkpoint(package, actor, stage_pin, creation_epoch)
    mark("SOURCE_IDENTITY")
    _restore_target(work, target)
    source_pin = _restore_file_pin(source)
    work_identity = work.lstat()
    mark("RESTRICTED_PREVIEW")
    backup_pin = digest(canonical(package))
    preview = recovery.preview_backup(package, oracle, actor, expected_digest=backup_pin)
    _restore_need(preview.decision.state == "read_only_pending_reconciliation")
    epoch = oracle.acl_revision
    public = dict(_RESTORE_BASE, task=_TASK, task_original=handoff.PUBLIC_SAMPLE.decode("ascii"),
                  stage_sha256=stage_pin, backup_sha256=backup_pin,
                  source_role=_RESTORE_SOURCE, recovery_role=_RESTORE_COPY,
                  snapshot_status="SUSPENDED_HISTORY_ONLY")
    deadline = _now() + _INPUT_SECONDS
    binding = digest(canonical(["DF.048.RESTRICTED_RECOVERY", backup_pin, stage_pin,
                                actor.project_id, str(target), work_identity.st_dev,
                                work_identity.st_ino, source_pin, epoch, deadline,
                                _fresh_challenge()]))
    confirm = "CONFIRM RESTRICTED_RECOVERY " + binding
    mark("CONFIRM_DISPLAY")
    emit(dict(public, status="CONFIRM", confirm=confirm, timeout_seconds=_INPUT_SECONDS,
              cancel="CANCEL"))
    try:
        reply = read(deadline - _now())
    except (OSError, ValueError, TimeoutError):
        reply = None
    if (type(reply) is not bytes or not hmac.compare_digest(reply, confirm.encode("ascii"))
            or _now() >= deadline):
        return dict(_RESTORE_BASE, status="HOLD", reason="NOT_CONFIRMED")

    attempted = False
    try:
        with oracle._lock:
            _restore_target(work, target)
            _restore_need(os.path.samestat(work_identity, work.lstat())
                          and _restore_file_pin(source) == source_pin
                          and oracle.acl_revision == epoch
                          and oracle.permits(actor, "read") and oracle.permits(actor, "backup")
                          and not any(oracle.permits(actor, action)
                                      for action in ("write", "execute", "egress", "export")))
            with closing(_reopen(source, oracle)) as current:
                _restore_need(_progress(current, actor, selection) == suspended)
            _restore_need(_restore_file_pin(source) == source_pin
                          and digest(canonical(package)) == backup_pin and _now() < deadline)
            _restore_target(work, target)
            _restore_need(recheck() and _now() < deadline)
            attempted = True
            recovery.restore_backup(package, oracle, actor, target, expected_digest=backup_pin)
            _restore_need(not os.path.samestat(source.lstat(), target.lstat())
                          and _restore_file_pin(source) == source_pin)
            with closing(State(target, oracle, restricted=True)) as view:
                _restore_need(view.read_artifact(actor, _ARTIFACT) == handoff.PUBLIC_SAMPLE)
                _restore_categories(view.read_category(actor, "user_data"),
                                    view.read_category(actor, "history"), stage_pin, actor,
                                    creation_epoch)
                _restore_need(view.read_category(actor, "configuration") ==
                              view.read_category(actor, "memory") == [])
    except (Exception, KeyboardInterrupt):
        return dict(_RESTORE_BASE, status="UNKNOWN" if attempted else "HOLD",
                    reason="RECOVERY_UNCONFIRMED" if attempted else "RECOVERY_UNAVAILABLE")
    return dict(public, status="RECOVERED_SNAPSHOT")


def restore_main(raw, *, installed_root, recheck):
    phase = "LOCAL_STAGING"
    def mark(value):
        nonlocal phase
        phase = value
    try:
        result = _run_restore(_restore_work(raw, installed_root), recheck=recheck, mark=mark)
    except (Exception, KeyboardInterrupt):
        result = dict(_RESTORE_BASE, status="HOLD", reason=phase)
    try:
        _emit(result)
    except (OSError, ValueError):
        return 2
    return 0 if result["status"] == "RECOVERED_SNAPSHOT" else 2
