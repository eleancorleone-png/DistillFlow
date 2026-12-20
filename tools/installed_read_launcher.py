"""CI-only fixed-editor counted response and one Stop-before-write witness."""
from collections import deque
from hashlib import sha256
from importlib.metadata import version
from importlib.util import find_spec
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
from time import monotonic, sleep
from types import ModuleType, SimpleNamespace

BRANCH = "refs/heads/work/w09-editor-winpipe-counted-writer"
PROTO = "2025-11-25"
TOOL = "local_confirmed_intent_preview"
DESCRIPTION = "Read the fixed public W09 writer test projection."
INTENT = [dict(role="goal", text="Count synthetic cards."),
          dict(role="confirmed", text="Keep the blue pile last.")]
EXPECTED = dict(status="LOCAL_PREVIEW_ONLY", current="REVISION", intent=INTENT)
KIT = SimpleNamespace(launcher=PureWindowsPath("C:/CI-fiction/install/launch.py"),
                      workspace=PureWindowsPath("C:/CI-fiction/no-project"),
                      project="12345678-1234-1234-1234-123456789abc",
                      selector="a"*32, binding="b"*64)
CALLER = PureWindowsPath("C:/CI-fiction/no-caller")
EOF_NAMES = {38:"HANDLE_EOF", 109:"BROKEN_PIPE", 233:"PIPE_NOT_CONNECTED"}
PINS = {'windows_inherited_byte_pipe.py': (6440, '8204fd3a61731d407c0f5f293486827584850a875c1e4fe782b2626de5f16043'), 'production_read_session.py': (11409, '9415f9472831fe213ff12a7ad779d5e5bd7c9bd1326e16c0a89804484a9e4870'), 'windows_pipe_writer.py': (4213, '9d63cb4109904ac6ae2559130fa2432170d3406e4a5b16a2147d55c70fbe8712')}


class Hold(Exception):
    pass


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"


def synthetic_reader(**args):
    if args != dict(launcher=KIT.launcher, workspace=KIT.workspace, project_id=KIT.project,
                    selected=KIT.selector, supplied=KIT.selector, expected_binding=KIT.binding,
                    binding=KIT.binding, directory=CALLER):
        raise Hold("SYNTHETIC_SCOPE_MISMATCH")
    return wire(dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1", **EXPECTED,
                     binding_sha256=KIT.binding, draft_status="UNSENT",
                     local_verdict="LOCAL_CANDIDATE_MATCHED", origin="UNVERIFIED",
                     verification_scope="BOUNDED_LOCAL_INTEGER_CASES",
                     task_completion="UNKNOWN")).decode("ascii").strip()


class Slot:
    """One owner; the admitted ID and returned ticket object cannot be substituted."""
    def __init__(self, writer, outcomes):
        self.writer, self.outcomes = writer, outcomes
        self.id = self.ticket = None
        self.used = False

    def admit(self, request_id):
        if self.id is not None or type(request_id) is not int:
            raise Hold("PENDING_SLOT_BUSY")
        if not self.writer.permit_read(request_id):
            raise Hold("PRE_READ_CONTROL_HOLD")
        self.id, self.used = request_id, False

    def attach(self, ticket):
        if self.id is None or ticket is None or self.ticket is not None or self.used:
            raise Hold("PENDING_TICKET_HOLD")
        self.ticket = ticket

    def publish(self, request_id, ticket):
        if (self.used or type(request_id) is not int or request_id != self.id
                or ticket is None or ticket is not self.ticket):
            return self.outcomes.SUPPRESSED
        self.used = True
        return self.writer.publish(request_id=request_id, ticket=ticket)

    def clear(self):
        self.id = self.ticket = None
        self.used = False


class HostWire:
    """One ordinary child; no runner discovery, response queue or service framework."""
    def __init__(self, pipe, modes, owner, types, record, now, delay):
        self.pipe, self.code, self.control, self.types = pipe, modes.Code, owner.Control, types
        self.record, self.now, self.delay = record, now, delay
        self.tail, self.messages = b"", deque()
        self.received = self.frames = 0
        self.eof = None
        self.private_calls = 0
        self.private_attempts = []
        self.second_publish = False
        self.second_drains = 0
        self.stop_edge = None

    def pull(self):
        if self.eof is not None:
            return self.code.EOF
        status, data, error = self.pipe.read_some()
        if status is self.code.DATA and data:
            self.received += len(data)
            self.tail += data
            if self.received > 24576 or len(self.tail) > 8192:
                raise Hold("INBOUND_LIMIT")
            while b"\n" in self.tail:
                line, self.tail = self.tail.split(b"\n", 1)
                self.frames += 1
                if self.frames > 16:
                    raise Hold("INBOUND_FRAME_LIMIT")
                try:
                    self.messages.append(self.types.JSONRPCMessage.model_validate_json(line).root)
                except Exception:
                    raise Hold("INBOUND_WIRE_HOLD") from None
        elif status is self.code.EOF and error in EOF_NAMES and not self.tail:
            self.eof = EOF_NAMES[error]
        elif status is not self.code.EMPTY:
            raise Hold("NATIVE_READ_HOLD")
        return status

    def write_public(self, ident, value):
        msg = self.types.JSONRPCResponse(jsonrpc="2.0", id=ident, result=value)
        frame = msg.model_dump_json(by_alias=True, exclude_none=True).encode("utf-8") + b"\n"
        status, count, _error = self.pipe.write_once(frame)
        if status is not self.code.WRITTEN or count != len(frame):
            raise Hold("PUBLIC_WRITE_HOLD")

    def write_once(self, frame):
        index = len(self.private_attempts)
        self.private_attempts.append((len(frame), None))
        native = self.pipe.write_once(frame)
        self.private_attempts[index] = (len(frame), native[1])
        return native

    def _consume_controls(self, request_id):
        for _ in range(8):
            while self.messages:
                msg = self.messages.popleft()
                if (not isinstance(msg, self.types.JSONRPCNotification)
                        or msg.method != "notifications/cancelled"):
                    return self.control.UNKNOWN
                try:
                    note = self.types.CancelledNotification.model_validate(msg.model_dump())
                except Exception:
                    return self.control.UNKNOWN
                if type(note.params.requestId) is int and note.params.requestId == request_id:
                    return self.control.CANCEL
                # Ignore a well-formed foreign notification, not a foreign publication.
            status = self.pull()
            if status is self.code.EOF:
                return self.control.EOF
            if status is self.code.EMPTY:
                return self.control.CLEAR if not self.tail else self.control.UNKNOWN
        return self.control.UNKNOWN

    def drain(self, request_id):
        if self.second_publish:
            self.second_drains += 1
            if self.second_drains == 2:
                if len(self.private_attempts) != 1:
                    raise Hold("SECOND_ALREADY_WRITTEN")
                self.record("writer-prewrite.json", dict(boundary="ENCODED_BEFORE_WRITE", second_attempts=0))
                deadline = self.now() + 6
                while self.now() < deadline:
                    control = self._consume_controls(request_id)
                    if control in (self.control.EOF, self.control.CANCEL):
                        self.stop_edge = "EOF" if control is self.control.EOF else "EXACT_CANCEL"
                        return control
                    if control is not self.control.CLEAR:
                        return control
                    self.delay(.02)
                return self.control.TIMEOUT
        return self._consume_controls(request_id)

    def wait_distinct_eof(self, request_id):
        until = self.now() + 6
        while self.eof is None and self.now() < until:
            observed = self._consume_controls(request_id)
            if observed is self.control.UNKNOWN:
                raise Hold("POST_STOP_INPUT_HOLD")
            if observed is not self.control.EOF:
                self.delay(.02)
        if self.eof is None:
            raise Hold("POST_STOP_EOF_UNOBSERVED")


def run(pipe, modes, rules, owner, types, record, *, now=monotonic, delay=sleep):
    host = HostWire(pipe, modes, owner, types, record, now, delay)
    editor, local = rules.create_session(verified_reader=synthetic_reader,
                                        startup_timeout=10, session_timeout=28, clock=now)
    publisher = owner.WindowsPipeWriter(host, native_codes=modes.Code, take_current=local.take_current,
        poll_phase=local.poll_phase, stop=editor.eof, drain_control=host.drain)
    slot = Slot(publisher, owner.Outcome)
    init = initialized = listed = False
    ids = set()
    until = now() + 20
    with local.bind_confirmed(KIT, directory=CALLER) as ready:
        if not ready:
            raise Hold("SYNTHETIC_SESSION_HOLD")
        while now() < until:
            if not host.messages:
                status = host.pull()
                if status is modes.Code.EOF:
                    raise Hold("PREMATURE_NATIVE_EOF")
                if status is modes.Code.EMPTY:
                    delay(.02)
                continue
            msg = host.messages.popleft()
            if (isinstance(msg, types.JSONRPCNotification)
                    and msg.method == "notifications/initialized" and init and not initialized):
                initialized = True
                continue
            if not isinstance(msg, types.JSONRPCRequest) or type(msg.id) is not int or not 1 <= msg.id <= 1000 or msg.id in ids:
                raise Hold("REQUEST_ORDER_HOLD")
            ident, method = msg.id, msg.method
            ids.add(ident)
            if method == "initialize" and not init:
                if type(msg.params) is not dict or msg.params.get("protocolVersion") != PROTO:
                    raise Hold("PROTOCOL_PIN_HOLD")
                host.write_public(ident, dict(protocolVersion=PROTO,
                    capabilities=dict(tools=dict(listChanged=False)),
                    serverInfo=dict(name="df-w09-counted-writer-witness", version="1")))
                init = True
            elif method == "tools/list" and initialized:
                host.write_public(ident, dict(tools=[dict(name=TOOL, description=DESCRIPTION,
                    inputSchema=dict(type="object", properties={}, additionalProperties=False))]))
                listed = True
            elif method == "ping" and init:
                host.write_public(ident, {})
            elif method == "tools/call" and listed and host.private_calls < 2:
                args = dict(msg.params or {})
                meta = args.pop("_meta", {})
                if (type(meta) is not dict or set(meta) - {"progressToken"}
                    or ("progressToken" in meta and (type(meta["progressToken"]) not in (str,int)
                        or len(str(meta["progressToken"])) > 128))
                    or args not in (dict(name=TOOL, arguments={}), dict(name=TOOL))):
                    raise Hold("PRIVATE_CALL_SCOPE_HOLD")
                host.private_calls += 1
                slot.admit(ident)
                ticket = editor.invoke(TOOL, {})
                slot.attach(ticket)
                if host.private_calls == 1:
                    start = len(host.private_attempts)
                    if (slot.publish(ident + 1, ticket) is not owner.Outcome.SUPPRESSED
                            or slot.publish(ident, object()) is not owner.Outcome.SUPPRESSED
                            or len(host.private_attempts) != start):
                        raise Hold("WRONG_REQUEST_OUTPUT_HOLD")
                    if slot.publish(ident, ticket) is not owner.Outcome.WRITTEN:
                        raise Hold("FIRST_NOT_COUNTED")
                    if len(host.private_attempts) != 1:
                        raise Hold("FIRST_ATTEMPT_MISMATCH")
                    (expected, count), = host.private_attempts
                    if type(count) is not int or count <= 0 or expected != count:
                        raise Hold("FIRST_COUNT_MISMATCH")
                    record("writer-first.json", dict(attempts=1, frame_bytes=expected, native_count=count,
                                                     wrong_id_suppressed=True, wrong_ticket_suppressed=True))
                    slot.clear()
                    continue
                host.second_publish = True
                outcome = slot.publish(ident, ticket)
                if (outcome is not owner.Outcome.SUPPRESSED or host.second_drains != 2
                    or host.stop_edge not in ("EOF", "EXACT_CANCEL") or len(host.private_attempts) != 1
                    or local.poll_phase() != rules.TERMINATED
                    or slot.publish(ident, ticket) is not owner.Outcome.SUPPRESSED):
                    raise Hold("SECOND_STOP_UNOBSERVED_OR_UNSAFE")
                host.wait_distinct_eof(ident)
                return dict(status="STOPPED_WITH_NATIVE_EOF", native_eof=host.eof,
                            stopped_on=host.stop_edge, attempts=1, second_attempts=0, replay=False)
            else:
                raise Hold("WIRE_METHOD_HOLD")
    raise Hold("WRITER_WITNESS_DEADLINE")


def _check_dir(path):
    st = path.lstat()
    if path.resolve(strict=True) != path or not stat.S_ISDIR(st.st_mode) or st.st_file_attributes & 0x400:
        raise Hold("FIXTURE_DIR_HOLD")


def _owned_caller():
    script = Path(__file__).absolute()
    caller, stage = script.parent, script.parent.parent
    if not (os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
            and len(sys.argv) == 1 and cwd_matches(caller, script)
            and re.fullmatch(r"df-w09-editor-[a-f0-9]{32}", stage.name)
            and os.environ.get("GITHUB_ACTIONS") == "true"
            and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
            and os.environ.get("GITHUB_REF") == BRANCH and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"):
        raise Hold("ENV_HOLD")
    for path in (stage, caller):
        _check_dir(path)
    return caller


def cwd_matches(caller, script):
    return script.name == "installed_read_launcher.py" and caller.name == "caller" and Path.cwd() == caller


def _load(caller, leaf, name):
    path = caller / leaf
    count, digest = PINS[leaf]
    def key(st):
        return st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns, st.st_nlink
    st = path.lstat()
    if (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size != count
        or st.st_file_attributes & 0x400 or path.resolve(strict=True) != path or name in sys.modules):
        raise Hold("CODE_PIN_HOLD")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        raw = stream.read(count + 1)
        after = os.fstat(stream.fileno())
    if not (key(st)==key(before)==key(after)==key(path.lstat()) and len(raw)==count and sha256(raw).hexdigest()==digest):
        raise Hold("CODE_PIN_HOLD")
    module = ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(raw, module.__file__, "exec"), module.__dict__)
    return module


def _sdk(home):
    # Same read-only, hash-locked SDK staging as the verified no-model witness.
    win32, glue, dlls = home/"win32", home/"win32"/"lib", home/"pywin32_system32"
    for path in (home, win32, glue, dlls):
        _check_dir(path)
    sys.path[0:0] = [str(home), str(win32), str(glue)]
    dll_handle = os.add_dll_directory(str(dlls))
    spec = find_spec("mcp")
    if (version("mcp") != "1.30.0" or spec is None or not spec.origin
            or Path(spec.origin).resolve(strict=True) != home/"mcp"/"__init__.py"):
        raise Hold("SDK_PIN_HOLD")
    return dll_handle


def main():
    caller = _owned_caller()

    def receipt(name, value):
        if name not in ("writer-first.json", "writer-prewrite.json", "writer-terminal.json", "writer-hold.json"):
            raise Hold("RECEIPT_SCOPE_HOLD")
        body = wire(value)
        with (caller/name).open("xb") as out:
            if out.write(body) != len(body):
                raise Hold("RECEIPT_WRITE_HOLD")

    try:
        protected_inputs = caller.parents[2]/"inputs"
        _check_dir(protected_inputs)
        sdk_handle = _sdk(protected_inputs/"sdk")
        from mcp import types
        modes = _load(caller, "windows_inherited_byte_pipe.py", "windows_inherited_byte_pipe")
        rules = _load(caller, "production_read_session.py", "production_read_session")
        owner = _load(caller, "windows_pipe_writer.py", "windows_pipe_writer")
        with modes.inherited_nowait_client_pair(retire_on_native_eof=True) as pipe:
            result = run(pipe, modes, rules, owner, types, receipt)
        sdk_handle.close()
        receipt("writer-terminal.json", result)
        return 0
    except Hold as exc:
        receipt("writer-hold.json", dict(reason=exc.args[0]))
    except Exception:
        receipt("writer-hold.json", dict(reason="NATIVE_OR_SDK_HOLD"))
    return 75


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        code = 73
    if code:
        print("DF_W09_COUNTED_WRITER_HOLD_" + str(code), file=sys.stderr, flush=True)
    sys.exit(code)
