"""Production-only, in-process read-session boundary; no launcher or I/O at import."""
from contextlib import contextmanager
from dataclasses import dataclass
import json
import math
from pathlib import PurePath
import re
from threading import Condition
from time import monotonic
from unicodedata import category

TOOL = "local_confirmed_intent_preview"
DESCRIPTION = "Read the single retained intent confirmed for this local session."
HOLD = "LOCAL_PREVIEW_HOLD"
NO_GRANT, READY, TERMINATED = "NO_GRANT", "READY", "TERMINATED"
_BASIS = "DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1"
_KEYS = {"schema", "status", "current", "binding_sha256", "draft_status", "local_verdict",
         "origin", "verification_scope", "task_completion", "intent"}
_PIN = re.compile(r"[a-f0-9]{64}")
_SELECTOR = re.compile(r"[a-f0-9]{32}")
_PROJECT = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
_MAX_RESULT = 16_384


def _require(ok):
    if not ok:
        raise ValueError(HOLD)


def _strict_dict(pairs):
    out = dict(pairs)
    _require(len(out) == len(pairs))
    return out


def _stable_time(value):
    _require(type(value) in (int, float) and math.isfinite(value))
    return value


def _tool():
    return dict(name=TOOL, description=DESCRIPTION,
                inputSchema=dict(type="object", properties={}, additionalProperties=False))


@dataclass(frozen=True, repr=False)
class _Selection:
    launcher: PurePath
    workspace: PurePath
    project: str
    selector: str
    binding: str
    directory: PurePath

    @classmethod
    def capture(cls, kit, directory):
        root, launcher = kit.workspace, kit.launcher
        _require(all(isinstance(p, PurePath) and p.is_absolute() for p in (launcher, root, directory))
                 and type(kit.project) is str and _PROJECT.fullmatch(kit.project)
                 and type(kit.selector) is str and _SELECTOR.fullmatch(kit.selector)
                 and type(kit.binding) is str and _PIN.fullmatch(kit.binding))
        return cls(launcher, root, kit.project, kit.selector, kit.binding, directory)

    def preview(self, reader):
        # Supply both fields from the same verified in-memory kit. No MCP
        # argument or configuration value can reach either side of the check.
        return reader(launcher=self.launcher, workspace=self.workspace, project_id=self.project,
                      selected=self.selector, supplied=self.selector, expected_binding=self.binding,
                      binding=self.binding, directory=self.directory)


def _public_projection(raw, selection):
    _require(type(raw) is str and 0 < len(raw.encode("utf-8")) <= _MAX_RESULT)
    result = json.loads(raw, object_pairs_hook=_strict_dict)
    _require(type(result) is dict and result.keys() == _KEYS
             and result["schema"] == _BASIS and result["status"] == "LOCAL_PREVIEW_ONLY"
             and result["current"] in ("ORIGINAL", "REVISION")
             and result["binding_sha256"] == selection.binding and result["draft_status"] == "UNSENT"
             and result["local_verdict"] in ("LOCAL_CANDIDATE_MATCHED", "LOCAL_CANDIDATE_MISMATCH")
             and result["origin"] == "UNVERIFIED"
             and result["verification_scope"] == "BOUNDED_LOCAL_INTEGER_CASES"
             and result["task_completion"] == "UNKNOWN")
    rows = result["intent"]
    _require(type(rows) is list and 2 <= len(rows) <= 8)
    # The guarded original projection already rejects recognized protected
    # path spans. Additionally refuse literal session-private values even if
    # present as ordinary text; this is not a general secret detector.
    private = tuple(str(v).replace("\\", "/").casefold()
                    for v in (selection.workspace, selection.launcher, selection.directory,
                              selection.project, selection.selector, selection.binding))
    out, seen, total = [], set(), 0
    for n, row in enumerate(rows):
        role = "goal" if n == 0 else "confirmed"
        _require(type(row) is dict and row.keys() == {"role", "text"} and row["role"] == role)
        value = row["text"]
        _require(type(value) is str and value.strip() and value not in seen
                 and not any(category(c) in ("Cc", "Cf", "Zl", "Zp") for c in value))
        size = len(value.encode("utf-8"))
        total += size
        normalized = value.replace("\\", "/").casefold()
        _require(0 < size <= 1024 and total <= 4096 and not any(p in normalized for p in private))
        out.append(dict(role=role, text=value))
        seen.add(value)
    return dict(status="LOCAL_PREVIEW_ONLY", current=result["current"], intent=out)


@dataclass(frozen=True, repr=False)
class _Ticket:
    """Opaque to the tool dispatcher: no text, private path or binding."""
    generation: object


@dataclass(frozen=True, repr=False)
class EditorPort:
    """Only this port belongs in MCP. No methods to issue or restore grants."""
    list_tools: object
    invoke: object
    eof: object


@dataclass(frozen=True, repr=False)
class LocalPort:
    """Keep inside the trusted local controller, never bind to an MCP method."""
    bind_confirmed: object
    decline: object
    poll_phase: object
    take_current: object


def create_session(*, verified_reader, startup_timeout, session_timeout, clock=monotonic):
    """Return an editor port and a separate local port. Default state is NO_GRANT.

    verified_reader is the independently verified private protocol's original
    run_selected; only the trusted launcher supplies it. bind_confirmed is a
    holding context: the trusted caller enters it only after exact local
    register-v2 consent and while it holds the verified kit's descriptor,
    package and path guards. The caller keeps those guards live until this
    context exits. It drains an admitted read; no arbitrary or unbounded reader
    is supported. The original reader self-terminates its dedicated process on
    budget expiry. There is no public grant protocol or default launcher here.
    """
    _require(callable(verified_reader) and callable(clock)
             and 0 < _stable_time(startup_timeout) <= 900
             and 0 < _stable_time(session_timeout) <= 900)
    limit = _stable_time(clock()) + startup_timeout
    lock = Condition()
    phase = NO_GRANT
    selected = generation = pending = None
    in_flight = False

    def stop():
        nonlocal phase, selected, generation, pending
        phase, selected, generation, pending = TERMINATED, None, None, None

    def advance():
        if phase == TERMINATED:
            return
        try:
            if _stable_time(clock()) >= limit:
                stop()
        except Exception:
            stop()

    def terminate():
        with lock:
            stop()

    def poll_phase():
        with lock:
            advance()
            return phase

    @contextmanager
    def bind_confirmed(kit, *, directory):
        nonlocal phase, selected, limit, generation
        accepted = False
        with lock:
            advance()
            if phase == NO_GRANT:
                try:
                    candidate = _Selection.capture(kit, directory)
                    # Recheck because even a trusted kit reader can take time.
                    now = _stable_time(clock())
                    if now >= limit:
                        stop()
                    else:
                        limit = now + session_timeout
                        phase, selected, generation, accepted = READY, candidate, object(), True
                except Exception:
                    stop()
            elif phase == READY:
                # Rebinding the same running editor connection is not allowed.
                stop()
        try:
            yield accepted
        finally:
            if accepted:
                interrupted = None
                with lock:
                    stop()
                    while in_flight:
                        try:
                            lock.wait()
                        except KeyboardInterrupt as exc:
                            # A thread being cancelled is not the native reader
                            # finishing; retain the caller's guard until drain.
                            interrupted = exc
                if interrupted is not None:
                    raise interrupted

    def list_tools():
        with lock:
            advance()
            return [_tool()] if phase == READY else []

    def invoke(name, arguments=None):
        nonlocal in_flight, pending
        with lock:
            advance()
            if (phase != READY or in_flight or pending is not None or type(name) is not str or name != TOOL
                    or not (arguments is None or type(arguments) is dict and not arguments)):
                return None
            snapshot, admitted_generation = selected, generation
            # Admission linearizes here. EOF before this point prevents a
            # read; EOF after this point revokes output but drains this read.
            in_flight = True
        payload = ticket = None
        try:
            raw = snapshot.preview(verified_reader)
            payload = _public_projection(raw, snapshot)
        except (Exception, KeyboardInterrupt):
            pass
        finally:
            with lock:
                try:
                    advance()
                    if phase == READY and generation is admitted_generation:
                        if payload is None:
                            # Unknown read outcomes are terminal, with no retry.
                            stop()
                        else:
                            ticket = _Ticket(admitted_generation)
                            pending = (ticket, payload)
                finally:
                    in_flight = False
                    lock.notify_all()
        return ticket

    def take_current(ticket):
        """Trusted writer's one-shot prewrite check; not a transport or EOF fence.

        A future writer must serialize this check and actual send initiation
        against its observed EOF, cancellation, and terminal transitions,
        without yielding or queueing the released text in between. No layer
        here can revoke data after release or observe physical pipe EOF.
        """
        nonlocal pending
        with lock:
            advance()
            if (phase != READY or pending is None or pending[0] is not ticket
                    or ticket.generation is not generation):
                return None
            _, payload = pending
            pending = None
            return payload

    return EditorPort(list_tools, invoke, terminate), LocalPort(bind_confirmed, terminate, poll_phase, take_current)


def sdk_server():
    """Fail-closed SDK scaffold; stock callback-to-writer is Not Wired.

    It never advertises the local tool and does not admit or return a private
    read, even if an unrelated local controller currently holds a grant.
    """
    from mcp import types
    from mcp.server import Server

    server = Server("distillflow-local-read", version="1")

    @server.list_tools()
    async def tools():
        return []

    @server.call_tool(validate_input=False)
    async def call(name, arguments):
        return types.CallToolResult(isError=True, content=[types.TextContent(type="text", text=HOLD)])

    return server, server.create_initialization_options()
