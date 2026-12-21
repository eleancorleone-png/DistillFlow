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

BRANCH = 'refs/heads/work/w09-editor-custody-full-ref-once'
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
PINS = {'windows_inherited_byte_pipe.py': (6440, '8204fd3a61731d407c0f5f293486827584850a875c1e4fe782b2626de5f16043'), 'production_read_session.py': (11409, '9415f9472831fe213ff12a7ad779d5e5bd7c9bd1326e16c0a89804484a9e4870'), 'windows_pipe_writer.py': (4213, '9d63cb4109904ac6ae2559130fa2432170d3406e4a5b16a2147d55c70fbe8712'), 'local_lifecycle.py': (9104, '7d799e0d7291e5a73350e7110e22e54ee6bf58aca9311d237f6922587c47003c'), 'async_local_lifecycle.py': (8392, 'f74a800f08bb22f7f9ca469ca8f02043b465e25756a77166e20859ec5ed9e693'), 'production_owned_stdio.py': (13991, 'b654085d94528611d33c4e5fb4b5c69a5f2e4f649bd18a8bad89492ef82daf22'), 'native_register_v2.py': (8624, '84b7abaa68c36165d3a759719ed18c0f7a6856ee1923eb32557a8caf37031470'), 'async_native_register_v2.py': (3586, 'c0e0e56cab61c141a2a35888a7a7005f8252bc758e5b8c9fd1b34a313b7f0c45'), 'private_read_companion_141.py': (37871, '7e9e5c519d6a15c035ac5f0272f2e01351e66f8d9c8523e0fd4168ad430a35a7')}


class Hold(Exception):
    pass


def wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii") + b"\n"


SOURCE = 'b20cee936a83f0686f36b775f03f07a7654ec72e'
PRODUCT_PIN = 'ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11'
ASSETS_PIN = '4878e4c795ae6bac7c7f556fbc181c9b8181b6d0c204c5d2144b00bcb60e5593'
INSTALLER_PIN = '6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba'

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


# Appended to the pinned ordinary counted launcher's loader functions by compose.
def main():
    from contextlib import asynccontextmanager
    from threading import Lock
    caller = _owned_caller()
    stage = caller.parent
    trusted = caller.parents[2]/"inputs"
    _check_dir(trusted)
    dlls = _sdk(trusted/"sdk")
    import anyio
    import logging
    logging.disable(logging.CRITICAL)
    from zipfile import ZipFile
    from argparse import Namespace
    modules = {}
    for leaf in ("windows_inherited_byte_pipe", "production_read_session", "windows_pipe_writer",
                 "local_lifecycle", "native_register_v2", "async_native_register_v2",
                 "async_local_lifecycle", "production_owned_stdio"):
        modules[leaf] = _load(trusted, leaf+".py", leaf)
    mode, route = modules["windows_inherited_byte_pipe"], modules["production_owned_stdio"]
    life, authority = modules["local_lifecycle"], modules["async_native_register_v2"]
    install, workspace, selection = stage/"install", stage/"projects"/"revised", stage/"revision-host"
    for folder in (install, workspace, selection):
        _check_dir(folder)
    entry = _load(stage, "private_read_companion_141.py", "_fixed_joint_entry")
    installer, product, assets = stage/"bundle_installer.py", stage/"product.zip", stage/"assets.zip"
    if (entry.S, entry.P, entry.I) != (SOURCE, PRODUCT_PIN, INSTALLER_PIN):
        raise Hold("FIXED_ENTRY")
    for f, expected in ((installer,INSTALLER_PIN),(product,PRODUCT_PIN),(assets,ASSETS_PIN)):
        st=f.lstat()
        if not (f.resolve(strict=True)==f and stat.S_ISREG(st.st_mode) and st.st_nlink==1
                and not st.st_file_attributes & 0x400 and st.st_size <= 45_000_000
                and sha256(f.read_bytes()).hexdigest()==expected):
            raise Hold("FIXED_ASSET")
    _,_,root,launcher,_ = entry._pinned_installation(installer, install, product)
    metadata = entry._read_selected_folder(root, launcher, str(workspace))
    if metadata["current"] != "REVISION":
        raise Hold("FIXED_CURRENT")
    fixed = life.Selection(launcher, workspace, metadata["project_id"], "REVISION", metadata["binding_sha256"])
    request = Namespace(installer=installer, product_archive=product, product_workspace=install,
        assets=assets, assets_sha256=ASSETS_PIN, selection=selection)
    with ZipFile(assets) as z:
        raw = z.read(entry.CORE)
    if sha256(raw).hexdigest()!=entry.PROTOCOL:
        raise Hold("FIXED_READER")
    core = entry._module("_joint_fixed_reader",raw,selection/entry.CORE)
    registration = authority.async_native_registration(entry, request)
    ui_marks, private_calls, attempt_counts = [], [], []
    live, drained, approval_count, positive, negative, phase = False, False, 0, 0, 0, 73
    first_list = False
    state = {"scope": False, "eof": None, "stop": None, "boundary": False, "publish": 0}
    lock = Lock()

    def record(leaf, row):
        if leaf not in {"owner-empty-list.json","owner-registration.json","writer-first.json",
                        "writer-prewrite.json","writer-terminal.json","joint-scope.json"}:
            raise Hold("RECEIPT_SCOPE")
        raw = wire(row)
        if len(raw)>256:
            raise Hold("RECEIPT_LENGTH")
        with (caller/leaf).open("xb") as out:
            if out.write(raw)!=len(raw):
                raise Hold("RECEIPT_WRITE")

    def prepare_test_only():
        until = monotonic()+20
        while monotonic()<until:
            mark=caller/"editor-empty-observed"
            if mark.is_file() and not mark.is_symlink() and mark.stat().st_size==9:
                if mark.read_bytes()==b"OBSERVED\n":
                    return fixed
            sleep(.02)
        return None

    def scripted_decision(challenge):
        nonlocal approval_count
        approval_count+=1
        return life.VisibleDecision(approval_count==1 and challenge.selection==fixed, challenge)

    @asynccontextmanager
    async def inspect_registration(selected, permit):
        nonlocal live, drained, phase
        try:
            async with registration(selected, permit) as item:
                phase=75
                kit,directory,receipt=item
                if ((kit.launcher,kit.workspace,kit.project,kit.binding) !=
                    (launcher,workspace,fixed.project,fixed.binding)):
                    raise Hold("REGISTRATION_SCOPE")
                live=True
                try:
                    record("owner-registration.json",dict(receipt_verified=True,guard_held=True,
                                                          scripted_consent=True,native_consent=False))
                    yield item
                finally:
                    with lock:
                        drained=live and len(private_calls)==2 and all(x=="done" for x in private_calls)
                        live=False
        except entry.Refused:
            # Adapter's exception already attests exact refusal/EOF + native seal.
            if phase != 73:
                raise
            yield None
        except entry.Uncertain:
            phase=74
            raise
        except Exception as exc:
            if str(exc)=="REGISTERED_SERVE_HOLD_75":
                phase=75
            raise

    def read(**kwargs):
        nonlocal positive, negative
        with lock:
            if not live or len(private_calls)>=2:
                raise Hold("READER_GUARD")
            index=len(private_calls)
            private_calls.append("running")
        try:
            wrong=dict(kwargs,binding="0"*64 if fixed.binding!="0"*64 else "1"*64)
            if index==0:
                if core.run_selected(**wrong) is not None:
                    raise Hold("WRONG_BINDING")
                negative+=1
            raw=core.run_selected(**kwargs)
            if not raw:
                raise Hold("INSTALLED_READ")
            positive+=1
            return raw
        finally:
            with lock:
                private_calls[index]="done"

    def factory(drain, stopping):
        return modules["async_local_lifecycle"].create_async_local_lifecycle(
            verified_reader=read, trusted_prepare=prepare_test_only, ask_native=scripted_decision,
            verified_registration=inspect_registration, drain_control=drain, stopping=stopping,
            report=ui_marks.append, startup_seconds=75, session_seconds=75)

    class InspectPipe:
        # Observer only. The original owner still decides every read and write.
        # Do not retain unrelated frames or expose raw records in stdout/logs.
        def __init__(self, native):
            self.native=native
            self.tail=b""
            self.requests={}
            self.pair_written=False
        def read_some(self):
            r=self.native.read_some()
            if r[0] is mode.Code.DATA:
                self.tail+=r[1]
                while b"\n" in self.tail:
                    line,self.tail=self.tail.split(b"\n",1)
                    if not 0<len(line)<=16384:
                        raise Hold("CAPTURE_FRAME_HOLD")
                    row=json.loads(line)
                    if type(row) is dict and row.get("method")=="tools/call":
                        ident=row.get("id")
                        params=row.get("params")
                        if (type(ident) in (int,str) and type(params) is dict and
                                params.get("name")=="local_confirmed_intent_preview"):
                            key=(type(ident),ident)
                            if key in self.requests or len(self.requests)>=2:
                                raise Hold("CAPTURE_REQUEST_ID_HOLD")
                            self.requests[key]=line+b"\n"
                if len(self.tail)>16384:
                    raise Hold("CAPTURE_TAIL_HOLD")
            if r[0] is mode.Code.EOF:
                state["eof"]=EOF_NAMES.get(r[2])
            return r
        def write_once(self, frame):
            nonlocal first_list
            result=self.native.write_once(frame)
            if state["scope"]:
                attempt_counts.append((len(frame),result[1]))
            if result[0] is mode.Code.WRITTEN and result[1]==len(frame):
                row=json.loads(frame)
                if state["scope"]:
                    ident=row.get("id")
                    request=self.requests.get((type(ident),ident))
                    if request is None or self.pair_written:
                        raise Hold("CAPTURE_CORRELATION_HOLD")
                    private=wire(dict(request=request.hex(), response=frame.hex(), native_bytes=result[1]))
                    if len(private)>66000:
                        raise Hold("CAPTURE_SIZE_HOLD")
                    with (caller/"private-counted-pair.json").open("xb") as stream:
                        if stream.write(private)!=len(private):
                            raise Hold("CAPTURE_WRITE_HOLD")
                    self.pair_written=True
                if not first_list and row.get("result")=={"tools":[]}:
                    first_list=True
                    record("owner-empty-list.json",dict(initialize=True,initialized=True,tools=[]))
            return result

    # Observation shim only: original owner/writer logic remains unchanged.
    original=route.WindowsPipeWriter.publish
    controls=modules["windows_pipe_writer"].Control
    def observe_publish(self, *, request_id, ticket):
        state["publish"]+=1
        position=state["publish"]
        original_drain=self._drain
        drains=0
        def observed_drain(ident):
            nonlocal drains
            drains+=1
            if position!=2 or drains!=2:
                return original_drain(ident)
            if len(attempt_counts)!=1 or not live:
                return controls.UNKNOWN
            state["boundary"]=True
            record("writer-prewrite.json",dict(boundary="ENCODED_BEFORE_WRITE",second_attempts=0))
            until=monotonic()+6
            while monotonic()<until:
                current=original_drain(ident)
                if current in (controls.CANCEL,controls.EOF):
                    state["stop"]="EXACT_CANCEL" if current is controls.CANCEL else "EOF"
                    return current
                if current is not controls.CLEAR:
                    return current
                sleep(.02)
            return controls.TIMEOUT
        self._drain=observed_drain
        state["scope"]=True
        try:
            result=original(self,request_id=request_id,ticket=ticket)
        finally:
            state["scope"]=False
            self._drain=original_drain
        if position==1 and result is route.Outcome.WRITTEN and len(attempt_counts)==1:
            size,count=attempt_counts[0]
            if count==size and 0<count<=16384:
                record("writer-first.json",dict(attempts=1,frame_bytes=size,native_count=count))
        return result
    route.WindowsPipeWriter.publish=observe_publish

    try:
        with mode.inherited_nowait_client_pair(retire_on_native_eof=True) as native:
            pipe=InspectPipe(native)
            async def run():
                with anyio.fail_after(115):
                    return await route.serve_owned_pair(pipe, native_codes=mode.Code, trusted_async_factory=factory)
            terminal=anyio.run(run)
            if state["stop"]=="EXACT_CANCEL":
                until=monotonic()+4
                while state["eof"] is None and monotonic()<until:
                    st,_,_=pipe.read_some()
                    if st not in (mode.Code.EOF,mode.Code.EMPTY):
                        raise Hold("POST_STOP")
                    sleep(.02)
        if (terminal not in ("TERMINATED","EOF","CANCEL") or not state["boundary"]
                or state["publish"]!=2 or not state["eof"] or state["stop"] is None
                or len(attempt_counts)!=1 or not pipe.pair_written or not drained or live or (positive,negative,approval_count)!=(2,1,1)
                or ui_marks!=["UI_WORKER_IDLE_OR_EXITED"]):
            raise Hold("JOINT_TERMINAL")
        record("joint-scope.json",dict(installed_product=True,scripted_consent=True,native_consent=False,
            reader_drained=True,wrong_binding_refused=True,ui_pending=False))
        record("writer-terminal.json",dict(status="STOPPED_WITH_NATIVE_EOF",native_eof=state["eof"],
             stopped_on=state["stop"],attempts=1,second_attempts=0,replay=False))
        return 0
    except Exception:
        return phase
    finally:
        route.WindowsPipeWriter.publish=original
        dlls.close()

def _wait_real_editor_child():
    """Hosted witness only; own the fixed stdio child rather than reopening its PID."""
    import subprocess

    caller = _owned_caller()
    receipt = caller / "owner-process-exit.json"
    if receipt.exists() or receipt.is_symlink():
        raise Hold("PROCESS_RECEIPT_PREEXISTS")
    # No output proxy, no intercepted payload, no inherited secret settings beyond
    # the sterile environment admitted by the existing VS Code fixture.
    with subprocess.Popen([sys.executable, "-I", "-B", "-S", str(Path(__file__).resolve()),
                           "--owned-witness-child"], cwd=caller, shell=False, close_fds=True,
                          stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr) as child:
        try:
            code = child.wait(timeout=116)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait(timeout=5)
            return 74
    # Create exactly once. If Stop killed this observer first there is no receipt
    # and the outer witness must HOLD rather than assume a clean exit.
    with receipt.open("xb") as writer:
        raw = wire(dict(source="DIRECT_CHILD_HANDLE", exit_code=code, forced_cleanup=False))
        if writer.write(raw) != len(raw):
            raise Hold("PROCESS_RECEIPT_WRITE")
    return code


if __name__=="__main__":
    try:
        if sys.argv[1:] == ["--owned-witness-child"]:
            del sys.argv[1:]
            code=main()
        else:
            code=_wait_real_editor_child()
    except Exception:
        code=73
    if code:
        print("DF_W09_JOINT_HOLD_"+str(code),file=sys.stderr,flush=True)
    sys.exit(code)
