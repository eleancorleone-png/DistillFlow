"""Installed review and explicit continuation of one fixed public W09 fixture."""
import argparse
from contextlib import closing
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
from .channels import AdapterCapability, Qualification, RouteApproval, RouteRequest, SyntheticEndpoint, SyntheticRoute
from .contracts import Command
from .personal_rt_coverage_cli import _linux_local_paths, _local_stage_path, _path_components
from .state import FixtureAuthority, Session, State, digest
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
    with closing(_reopen(path, oracle)) as reopened:
        progress = _progress(reopened, actor, selection)
    if progress != {"status": "SUSPENDED", "next_step": "VIEW_ONLY", "synthetic_only": True}:
        return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")

    challenge = _fresh_challenge()
    confirm = f"CONFIRM SYNTHETIC_ECHO {pin} {challenge}"
    deadline = _now() + _INPUT_SECONDS
    _emit(dict(progress, release=False, task=_TASK,
               source="fixture-src/fixture-alpha", destination="fixture-dst/fixture-beta",
               operation="ONE_DESTINATION_ECHO", cost_units=0, writes="LOCAL_FIXTURE_STORE_ONLY",
               timeout_seconds=_INPUT_SECONDS, confirm=confirm, cancel="CANCEL"))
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
                        or not oracle.permits(actor, "write")):
                    return _terminal("UNAVAILABLE", "CURRENT_SCOPE_UNAVAILABLE")
                now, expires = int(_now() * 1000), int(deadline * 1000)
                if now >= expires:
                    return _terminal("UNAVAILABLE", "CONFIRMATION_TIMEOUT")
                approval = RouteApproval("fixture:review:" + challenge, request.binding(), (dst.binding(),),
                                         0, now, expires, SyntheticRoute.POLICY_REVISION)
                qualified = Qualification(dst.binding(), "supported_and_authorized",
                                          "fixture:review-echo", now, expires)
                now = int(_now() * 1000)
                if now >= expires:
                    return _terminal("UNAVAILABLE", "CONFIRMATION_TIMEOUT")
                attempted = True
                observed = handoff.continue_fixture(current, actor, task_id=_TASK,
                                  expected_stage_sha256=pin, endpoint=SyntheticEndpoint(dst, qualified),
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
