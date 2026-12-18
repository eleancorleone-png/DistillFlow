"""Installed review and explicit continuation of one fixed public W09 fixture."""
import argparse
from contextlib import closing, nullcontext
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
from .contracts import Command, SyntheticRequest
from .intent import Source, render_intent
from .personal_rt_coverage_cli import _linux_local_paths, _local_stage_path, _path_components
from .state import FixtureAuthority, Session, State, canonical, digest
from .workspace import SelectedHandoff, read_workspace_summary


_TASK = "fixture-installed"
_PROJECT = "fixture-w09"
_SOURCE_ROUTE = "fixture-src/fixture-alpha"
_DESTINATION_ROUTE = "fixture-dst/fixture-beta"
_RESULT_SCHEMA = "DF.PUBLIC.W09.HANDOFF.RESULT/1"
_RESULT_OUTPUT = "BOUNDED_TERMINAL_RECEIPT"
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
    if os.name == "nt" and record.get("schema") == _RESULT_SCHEMA:
        # The retained 077 wire is ASCII plus one LF, even if the inherited
        # Windows descriptor normally translates newlines. Legacy output stays unchanged.
        import msvcrt

        msvcrt.setmode(fd, os.O_BINARY)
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


def _fixed_result(request, claim_sha256):
    if type(claim_sha256) is not str or not handoff.HASH.fullmatch(claim_sha256):
        raise ValueError("claim occurrence required")
    return dict(_terminal("FIXTURE_CONTINUED", "CONFIRMED_SYNTHETIC_ECHO"),
                schema=_RESULT_SCHEMA, task=_TASK, source=_SOURCE_ROUTE,
                destination=_DESTINATION_ROUTE, cost_units=0,
                task_original=handoff.PUBLIC_SAMPLE.decode("utf-8"),
                source_sha256=request.task_revision, request_sha256=request.binding(),
                result_sha256=digest(request.fixture.text.encode("utf-8")),
                result_text=request.fixture.text, result_kind="FIXED_REQUEST_TEXT_ECHO_PROJECTION",
                claim_sha256=claim_sha256, next_action="REVIEW_ONLY_NO_REPLAY")


def _result_receipt(store, oracle, actor, epoch, stage_pin, selected_request, approval_pin, observed):
    from .paused_continuation import _MAX_TERMINAL, _terminal_wire

    def live():
        return store.authority is oracle and oracle.acl_revision == epoch and oracle.permits(actor, "read")

    if not live():
        raise ValueError("result read authority changed")
    stage, request, claim, retained = handoff._open(store, actor, _TASK, stage_pin)
    if (claim is None or retained is None or type(observed) is not dict
            or canonical(retained) != canonical(observed) or request != selected_request
            or stage["source_adapter"] != _adapter("fixture-src", "fixture-alpha").binding()
            or stage["destination_adapter"] != _adapter("fixture-dst", "fixture-beta").binding()
            or stage["source_model"] != "fixture-alpha" or stage["destination_model"] != "fixture-beta"
            or not hmac.compare_digest(claim["approval_sha256"], approval_pin)):
        raise ValueError("result not bound to the approved occurrence")
    out = _fixed_result(request, retained["claim_sha256"])
    if (out["result_sha256"] != retained["result_sha256"]
            or out["request_sha256"] != retained["request_sha256"]
            or out["source_sha256"] != retained["source_sha256"]
            or not 0 < len(_terminal_wire(out)) <= _MAX_TERMINAL or not live()):
        raise ValueError("result projection unavailable")
    return out


def _review_result_file(value, file_pin, claim_pin, installed_root):
    from .paused_continuation import (_MAX_TERMINAL, _pinned_terminal, _read_stable,
                                      _selected_terminal_path, _terminal_wire)

    if not all(type(pin) is str and handoff.HASH.fullmatch(pin) for pin in (file_pin, claim_pin)):
        raise ValueError("independent file and occurrence pins required")
    if os.name == "nt":
        import ctypes

        if ctypes.WinDLL("shell32", use_last_error=True).IsUserAnAdmin():
            raise ValueError("ordinary scope required")
    elif not sys.platform.startswith("linux") or os.geteuid() == 0:
        raise ValueError("ordinary scope required")
    raw = _read_stable(_selected_terminal_path(value, installed_root), _MAX_TERMINAL)
    selected = _pinned_terminal(raw, file_pin)
    seen_claim = selected.get("claim_sha256")
    if (type(seen_claim) is not str or not handoff.HASH.fullmatch(seen_claim)
            or not hmac.compare_digest(seen_claim, claim_pin)):
        raise ValueError("occurrence pin mismatch")
    # Reconstruct the fixed installed W06 request without opening State,
    # recreating an authority, or running the Echo. This checks content only.
    original = Source.capture(_TASK, handoff.PUBLIC_SAMPLE)
    rendered = render_intent(original, representation="json", limit=8192)
    if rendered.mode != "json" or rendered.source_sha256 != original.sha256:
        raise ValueError("fixed request unavailable")
    fixed = RouteRequest(_PROJECT, _TASK, original.sha256,
                         SyntheticRequest("1", _TASK, rendered.payload.decode("utf-8")), 0)
    receipt = _fixed_result(fixed, claim_pin)
    if raw != _terminal_wire(receipt):
        raise ValueError("result receipt shape or fixed content mismatch")
    return dict(status="HANDOFF_RESULT_REVIEW", synthetic_only=True, release=False,
                content="MATCH", provenance="UNVERIFIED", result_file_sha256=file_pin, result=receipt)


def _run(work, installed_root, *, include_result=False):
    oracle = FixtureAuthority()
    actor = Session("fixture-owner", _PROJECT)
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
    disclosure = {"result_output": _RESULT_OUTPUT} if include_result else {}
    binding = ["DF.049.CURRENT_SYNTHETIC_ECHO", _fresh_challenge(),
               pin, decision["decision_sha256"], deadline]
    if include_result:
        binding.append(disclosure)
    challenge = digest(canonical(binding))
    confirm = f"CONFIRM SYNTHETIC_ECHO {pin} {challenge}"
    _emit(dict(progress, release=False, task=_TASK,
               source=_SOURCE_ROUTE, destination=_DESTINATION_ROUTE,
               operation="ONE_DESTINATION_ECHO", cost_units=0, writes="LOCAL_FIXTURE_STORE_ONLY",
               timeout_seconds=_INPUT_SECONDS, confirm=confirm, cancel="CANCEL",
               route_decision=decision, **disclosure))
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
        # 077 holds the original live lock across connection close/reopen.
        # The state permits one writer lease, so close current before re-opening.
        with (oracle._lock if include_result else nullcontext()):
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
                    if include_result:
                        approval_pin = digest(canonical(asdict(approval)))
                    attempted = True
                    observed = handoff.continue_fixture(current, actor, task_id=_TASK,
                                      expected_stage_sha256=pin, endpoint=endpoint,
                                      approval=approval, now=now)
                    returned_continued = (observed.get("status") == "FIXTURE_CONTINUED"
                                          and observed.get("synthetic_only") is True and observed.get("release") is False)
            if include_result and returned_continued:
                with closing(_reopen(path, oracle)) as after:
                    receipt = _result_receipt(after, oracle, actor, epoch, pin,
                                              selected_request, approval_pin, observed)
                return receipt
    except (Exception, KeyboardInterrupt):
        returned_continued = False
        if not attempted:
            return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")
        if include_result:
            # An attempted effect with no safe projection is not undoable,
            # successful delivery, or permission to try a second action.
            return _terminal("UNKNOWN", "CONTINUATION_UNCONFIRMED")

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
    return _terminal("UNKNOWN", "CONTINUATION_UNCONFIRMED")


def main(argv=None, *, installed_root=None):
    parser = _Parser(description=__doc__, allow_abbrev=False)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--work", action=_Once)
    mode.add_argument("--result-file", action=_Once)
    parser.add_argument("--fallback", action=_Once, nargs=0)
    parser.add_argument("--include-result", action=_Once, nargs=0)
    parser.add_argument("--result-sha256", action=_Once)
    parser.add_argument("--claim-sha256", action=_Once)
    reviewing = False
    try:
        args = parser.parse_args(argv)
        reviewing = args.result_file is not None
        if installed_root is None:
            raise _BadArguments()
        if reviewing:
            if args.fallback is not None or args.include_result is not None:
                raise _BadArguments()
            out = _review_result_file(args.result_file, args.result_sha256, args.claim_sha256,
                                      installed_root)
        elif args.result_sha256 is not None or args.claim_sha256 is not None:
            raise _BadArguments()
        elif args.fallback is not None:
            if args.include_result is not None:
                raise _BadArguments()
            from .fixture_fallback import run
            out = run(args.work, installed_root)
        elif args.include_result is not None:
            out = _run(args.work, installed_root, include_result=True)
        else:
            out = _run(args.work, installed_root)
    except (Exception, KeyboardInterrupt):
        out = (_terminal("HOLD", "RESULT_REVIEW_UNAVAILABLE") if reviewing
               else _terminal("UNAVAILABLE", "INPUT_OR_SCOPE_UNAVAILABLE"))
    try:
        _emit(out)
    except (OSError, ValueError):
        # Once stdout is lost do not retry a prompt, emit raw diagnostics,
        # change any retained fixture state, or imply successful delivery.
        return 2
    return 0 if out["status"] in ("FIXTURE_CONTINUED", "CANCELLED", "HANDOFF_RESULT_REVIEW") else 2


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


_RESTAGE_DIR = "restaged-task"
_RESTAGE_ROLE = _RESTAGE_DIR + "/fixture.sqlite"
_RESTAGE_ARTIFACT = "fixture-restaged-original"
_RESTAGE_MAX = 8192
_RESTAGE_BASE = dict(synthetic_only=True, dispatch=False, release=False,
                     execution_eligible=False)


def _restage_digest(pin):
    return (type(pin) is str and len(pin) == 64
            and all(c in "0123456789abcdef" for c in pin))


def _restage_pairs(items):
    obj = {}
    for key, value in items:
        _restore_need(key not in obj)
        obj[key] = value
    return obj


def _restage_constant(_):
    raise ValueError("restage JSON")


def _restage_original(raw, expected):
    _restore_need(type(raw) is bytes and 0 < len(raw) <= _RESTAGE_MAX
                  and _restage_digest(expected)
                  and hmac.compare_digest(digest(raw), expected))
    ending = b"\r\n" if raw.endswith(b"\r\n") else b"\n"
    _restore_need(raw.endswith(ending))
    body = raw[:-len(ending)]
    _restore_need(b"\n" not in body and b"\r" not in body and body.isascii())
    obj = json.loads(body.decode("ascii"), object_pairs_hook=_restage_pairs,
                     parse_constant=_restage_constant)
    _restore_need(type(obj) is dict and body ==
                  json.dumps(obj, sort_keys=True, allow_nan=False).encode("ascii"))
    expected_fixed = dict(_RESTAGE_BASE, task=_TASK, source_role=_RESTORE_SOURCE,
                          recovery_role=_RESTORE_COPY, status="RECOVERED_SNAPSHOT",
                          snapshot_status="SUSPENDED_HISTORY_ONLY")
    _restore_need(set(obj) == set(expected_fixed) |
                  {"backup_sha256", "stage_sha256", "task_original"})
    for key, value in expected_fixed.items():
        _restore_need(type(obj[key]) is type(value) and obj[key] == value)
    _restore_need(_restage_digest(obj["backup_sha256"]) and _restage_digest(obj["stage_sha256"])
                  and type(obj["task_original"]) is str)
    original = obj["task_original"].encode("utf-8")
    _restore_need(original == handoff.PUBLIC_SAMPLE)
    return original


def _restage_source(raw_path, expected, work, installed_root):
    from .task_result_handoff import _stage, _read_stable

    path = _stage(raw_path, installed_root)
    _restore_need(str(path) == raw_path and not path.is_relative_to(work)
                  and not work.is_relative_to(path)
                  and not installed_root.is_relative_to(path)
                  and not any(os.path.lexists(part / marker) for part in path.parents
                              for marker in (".git", ".distillflow")))
    def identity(st):
        return (st.st_dev, st.st_ino, st.st_nlink, st.st_size, st.st_ctime_ns, st.st_mtime_ns)
    before = path.lstat()
    _restore_need(before.st_ino and before.st_nlink == 1)
    original = _restage_original(_read_stable(path, _RESTAGE_MAX, before=before), expected)
    _restore_need(identity(path.lstat()) == identity(before))
    return original, identity(before)


def _restage_create_home(work, installed_root):
    target = work / _RESTAGE_DIR
    if os.name == "nt":
        from .workspace_preview import _private_home

        _restore_need(_private_home(installed_root, selected=target) == target)
    else:
        target.mkdir(mode=0o700, exist_ok=False)
        info = target.lstat()
        _restore_need(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700)
    return target


def _restage_run(snapshot, expected, work, root, directory_pin, *, recheck,
                 emit=_emit, read=_read_line):
    attempted = False
    try:
        _restore_need(_restage_digest(directory_pin) and recheck())
        observed, source_id = _restage_source(snapshot, expected, work, root)
        deadline = _now() + _INPUT_SECONDS
        nonce = _fresh_challenge()
        challenge = "CONFIRM RESTAGE PAUSED_WORK " + digest(canonical([
            "DF.050.RESTAGE_PAUSED_WORK", expected, source_id, str(work), directory_pin,
            nonce, deadline]))
        public = dict(_RESTAGE_BASE, task_original=observed.decode("utf-8"), snapshot_sha256=expected)
        emit(dict(public, status="CONFIRM", operation="PREPARE_NEW_PAUSED_FIXTURE",
                  confirm=challenge, timeout_seconds=_INPUT_SECONDS, cancel="CANCEL"))
        try:
            reply = read(deadline - _now())
        except (OSError, ValueError, TimeoutError):
            reply = None
        if (type(reply) is not bytes or not hmac.compare_digest(reply, challenge.encode("ascii"))
                or _now() >= deadline):
            return dict(_RESTAGE_BASE, status="HOLD", reason="NOT_CONFIRMED")

        original, final_id = _restage_source(snapshot, expected, work, root)
        _restore_need((original, final_id) == (observed, source_id)
                      and recheck() and _now() < deadline)
        # Before entering the exclusive mkdir there has been no project write.
        # If a directory wins the race it is never opened as our own.
        attempted = True
        private = _restage_create_home(work, root)
        target = private / "fixture.sqlite"
        lineage = secrets.token_hex(16)
        task = "fixture-restaged-" + lineage
        actor = Session("fixture-restage-owner-" + lineage, "fixture-restage-project-" + lineage)
        oracle = FixtureAuthority()
        oracle.set_grant(actor, read=True, write=True)
        src = _adapter("fixture-src", "fixture-alpha")
        dst = _adapter("fixture-dst", "fixture-beta")
        with closing(State(target, oracle, create=True)) as store:
            store.create_project(actor)
            store.submit(actor, Command("1", _RESTAGE_ARTIFACT, actor.principal_id,
                         actor.project_id, str(store.revision(actor)), "put_artifact",
                         dict(id=_RESTAGE_ARTIFACT, bytes_hex=original.hex(),
                              content_type="text/plain", source="fixture-public",
                              retention_class="synthetic_local_only")))
            stage = handoff.stage(store, actor, task_id=task, source_artifact=_RESTAGE_ARTIFACT,
                                  source_sha256=digest(original), source=src, destination=dst)
            stage_pin = stage["stage_sha256"]
        # Only re-read while this new, local synthetic authority remains alive.
        oracle.set_grant(actor, read=True)
        with closing(_reopen(target, oracle)) as review:
            stage_entry, _, claim, result = handoff._open(review, actor, task, stage_pin)
            commands = review.read_command_history(actor)
            _restore_need(claim is None and result is None
                          and stage_entry["source_sha256"] == digest(original)
                          and review.read_artifact(actor, _RESTAGE_ARTIFACT) == original
                          and [c["id"] for c in commands] ==
                              [_RESTAGE_ARTIFACT, handoff._key(task, "stage")]
                          and _progress(review, actor, SelectedHandoff(task, stage_pin)) ==
                              {"status": "SUSPENDED", "next_step": "VIEW_ONLY", "synthetic_only": True})
        return dict(public, status="RESTAGED_PAUSED", task=task,
                    stage_sha256=stage_pin, state_role=_RESTAGE_ROLE)
    except (Exception, KeyboardInterrupt):
        return dict(_RESTAGE_BASE, status="UNKNOWN" if attempted else "HOLD",
                    reason="RESTAGE_UNCONFIRMED" if attempted else "RESTAGE_UNAVAILABLE")


def restage_main(snapshot, expected, raw_work, *, installed_root, directory_pin, recheck):
    try:
        work = _restore_work(raw_work, installed_root)
        result = _restage_run(snapshot, expected, work, Path(installed_root), directory_pin,
                              recheck=recheck)
    except (Exception, KeyboardInterrupt):
        result = dict(_RESTAGE_BASE, status="HOLD", reason="RESTAGE_UNAVAILABLE")
    try:
        _emit(result)
    except (OSError, ValueError):
        return 2
    return 0 if result["status"] == "RESTAGED_PAUSED" else 2
