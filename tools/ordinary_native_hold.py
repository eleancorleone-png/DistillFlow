"""Windows native handle lifetime, synthetic data only; no publication."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import os
from pathlib import Path
import re
import stat
import sys
import time
from types import ModuleType


BRANCH = "refs/heads/work/w09-native-hold-lifetime-once"
PINS = {'bundle_installer.py': (24820, '6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba'), 'release_integrity.py': (7733, 'b5dc02ce6d1df77b672dd47f6aa523929f61693ed36a04334f8f5eb800a9472f')}
WITNESS_PINS = {'check_installed_local_confirmed_intent_preview_120.py': '85b216e69273122aed302594a1ca2cec3e99771d1bcfffd19a171b269b231b9c', 'private_job.py': 'e168f82fe6f93de738caa81a8ab3afbb94158faad185adcbf7c90474f145235d'}
ENV_KEYS = frozenset("SYSTEMROOT WINDIR SYSTEMDRIVE PATH TEMP TMP USERPROFILE LOCALAPPDATA APPDATA "
                     "RUNNER_ENVIRONMENT GITHUB_ACTIONS GITHUB_REPOSITORY GITHUB_EVENT_NAME GITHUB_REF "
                     "GITHUB_SHA GITHUB_RUN_ATTEMPT".split())
CHILD = "_DF_W09_INSTALL_EDITOR_CHILD"
WORKER_STAGES = ("DF_HOLD_ORDINARY_JOB", "DF_HOLD_WRITE_DELETE_BASELINE", "DF_HOLD_CONFLICT_AND_MISMATCH_NO_START", "DF_HOLD_BEFORE_START", "DF_HOLD_LIVE_CHILD", "DF_HOLD_EXIT_ZERO_STILL_LOCKED", "DF_HOLD_RELEASE_REOPEN")
def mark(stage, index):
    data = (WORKER_STAGES[index] + "\n").encode("ascii")
    with (stage/f"worker-stage-{index}").open("xb") as stream:
        need(stream.write(data) == len(data))


def stages_observed(stage):
    got = []
    for index, label in enumerate(WORKER_STAGES):
        data = (label + "\n").encode("ascii")
        try:
            file_bytes(stage/f"worker-stage-{index}", hashlib.sha256(data).hexdigest(), len(data))
        except (OSError, ValueError):
            break
        got.append(label)
    return got



def need(ok):
    if not ok:
        raise ValueError("DF_W09_ORDINARY_HOLD")


class QuietParser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("DF_W09_ARGUMENT_HOLD")


def parser():
    p = QuietParser(allow_abbrev=False)
    for arg in ("stage", "checkout-probe"):
        p.add_argument("--" + arg, required=True, type=Path)
    p.add_argument("--expected-sid", required=True)
    return p


def accept_args(a):
    need(all(x.is_absolute() for x in (a.stage,a.checkout_probe))
         and re.fullmatch(r"df-v1-guard-[a-f0-9]{32}",a.stage.name)
         and not a.stage.is_relative_to(a.checkout_probe) and not a.checkout_probe.is_relative_to(a.stage)
         and re.fullmatch(r"S-1-5-21(?:-[0-9]+){4}",a.expected_sid))


def hosted():
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and sys.version_info[:3] == (3, 11, 9) and ctypes.sizeof(ctypes.c_void_p) == 8
         and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
         and os.environ.get("GITHUB_ACTIONS") == "true"
         and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
         and os.environ.get("GITHUB_EVENT_NAME") == "push"
         and os.environ.get("GITHUB_REF") == BRANCH
         and os.environ.get("GITHUB_RUN_ATTEMPT") == "1"
         and re.fullmatch(r"[a-f0-9]{40}", os.environ.get("GITHUB_SHA", "")))


def file_bytes(path, pin, size=None, limit=262144):
    need(path.is_absolute() and path.resolve(strict=True) == path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not getattr(before, "st_file_attributes", 0) & 0x400
         and before.st_nlink == 1 and 0 < before.st_size <= limit and
         (size is None or before.st_size == size))
    with path.open("rb") as stream:
        held = os.fstat(stream.fileno())
        need(os.path.samestat(before, held))
        raw = stream.read(limit+1)
    after = path.lstat()
    need(os.path.samestat(before, after) and before.st_mtime_ns == after.st_mtime_ns
         and before.st_size == after.st_size == len(raw) and hashlib.sha256(raw).hexdigest() == pin)
    return raw


def admitted_imports(root):
    # Outer caller stages this exact code closure read-only to the ordinary SID.
    need({p.name for p in root.iterdir()} == WITNESS_PINS.keys() | {"ordinary_native_hold.py"})
    for leaf, pin in WITNESS_PINS.items():
        file_bytes(root/leaf, pin)
    sys.path.insert(0, str(root))


def check_package(stage):
    for name, (size, pin) in PINS.items():
        file_bytes(stage/name, pin, size, limit=45_000_000 if name == "assets.zip" else 2_000_000)


# Use the existing ordinary-account supervisor and its external Job deadline.
def worker(a):
    import check_installed_local_confirmed_intent_preview_120 as legacy
    import contextlib

    stage=Path(a.stage)
    need(stage.is_absolute() and stage.resolve(strict=True)==stage
         and {p.name for p in stage.iterdir()}==set(PINS))
    need(legacy.checkout_unavailable(a.checkout_probe)
         and legacy.current_windows_sid(stage)==a.expected_sid
         and not ctypes.WinDLL("shell32",winmode=0x800).IsUserAnAdmin())
    k=ctypes.WinDLL("kernel32",winmode=0x800)
    process,in_job=k.GetCurrentProcess,k.IsProcessInJob
    process.restype,process.argtypes=wintypes.HANDLE,()
    in_job.restype,in_job.argtypes=wintypes.BOOL,(wintypes.HANDLE,wintypes.HANDLE,ctypes.POINTER(wintypes.BOOL))
    inherited=wintypes.BOOL()
    need(in_job(process(),None,ctypes.byref(inherited)) and inherited.value)
    check_package(stage)
    mark(stage,0)

    source=stage/"release_integrity.py"
    raw=file_bytes(source,PINS[source.name][1],PINS[source.name][0])
    entry=ModuleType("_df_ci_only_windows_launch_witness")
    entry.__file__=str(source)
    # Use exact release-disabled bytes; this fixture never enables the user path.
    exec(compile(raw,entry.__file__,"exec"),entry.__dict__)
    need(entry._WINDOWS_START_WITNESSED is False and sys.version_info[:3]==(3,11,9))
    installer=entry.load_installer(stage)
    import subprocess
    root = stage/"synthetic"
    folder = root/"nested"
    folder.mkdir(parents=True)
    payload = folder/"payload.txt"
    data = b"fixed non-executable fixture\n"
    payload.write_bytes(data)
    sentinel = root/"first.txt"
    sentinel.write_bytes(b"first\n")
    pins = {"first.txt":hashlib.sha256(b"first\n").hexdigest(),
            "nested/payload.txt":hashlib.sha256(data).hexdigest()}
    started = stage/"child-started"
    native = ctypes.WinDLL("kernel32", winmode=0x800, use_last_error=True)
    create = native.CreateFileW
    create.argtypes = (wintypes.LPCWSTR,wintypes.DWORD,wintypes.DWORD,
                       wintypes.LPVOID,wintypes.DWORD,wintypes.DWORD,wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    close = native.CloseHandle
    close.argtypes,close.restype = (wintypes.HANDLE,),wintypes.BOOL

    @contextlib.contextmanager
    def access(path, right, blocked):
        # OPEN_EXISTING, share all, no truncation or delete disposition.
        flags = 0x00200000 | (0x02000000 if path.is_dir() else 0)
        ctypes.set_last_error(0)
        handle = create(str(path),right,7,None,3,flags,None)
        error = ctypes.get_last_error()
        if handle == ctypes.c_void_p(-1).value:
            need(blocked and error == 32)
            yield
        else:
            try:
                need(not blocked)
                yield
            finally:
                need(close(handle))

    def controls(blocked):
        for p in (root,folder,sentinel,payload):
            with access(p,0x10000,blocked):
                pass
        for p in (sentinel,payload):
            with access(p,0x40000000,blocked):
                pass
        for name,pin in pins.items():
            file_bytes(root/name,pin)

    controls(False)
    mark(stage,1)
    # Never execute data from the writable test directory.
    child = r"""
from pathlib import Path
import sys
with Path('child-started').open('xb') as stream:
    stream.write(b'once')
p = Path('synthetic/nested/payload.txt')
if p.read_bytes() != b'fixed non-executable fixture\n':
    raise SystemExit(2)
sys.stdout.buffer.write(b'READY\n')
sys.stdout.buffer.flush()
if sys.stdin.buffer.read(2) != b'Y' or p.read_bytes() != b'fixed non-executable fixture\n':
    raise SystemExit(3)
sys.stdout.buffer.write(b'DONE\n')
"""
    attempts = []
    def invoke():
        with entry.held_windows_source(installer,root,pins):
            for name,pin in pins.items():
                file_bytes(root/name,pin)
            controls(True)
            mark(stage,3)
            attempts.append(1)
            with subprocess.Popen([sys.executable,"-I","-B","-S","-c",child],
                    cwd=stage,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE) as proc:
                # Read is bounded by the existing independent Windows Job supervisor.
                try:
                    need(proc.stdout.readline(16)==b"READY\n" and proc.poll() is None)
                    controls(True)
                    need(proc.poll() is None and started.read_bytes()==b"once")
                    mark(stage,4)
                    out,err=proc.communicate(b"Y",timeout=15)
                    need(proc.returncode==0 and out==b"DONE\n" and not err)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=5)
            controls(True)
            mark(stage,5)

    # Second leaf conflicts after the first has been held; partial acquisition
    # must unwind without crossing the common process creation site.
    with access(payload,0x40000000,False):
        try:
            invoke()
        except installer._VerifyInstalledHold:
            pass
        else:
            need(False)
    need(not attempts and not started.exists())
    controls(False)
    payload.write_bytes(b"wrong\n")
    try:
        invoke()
    except ValueError as exc:
        need(str(exc)=="DF_W09_ORDINARY_HOLD")
    else:
        need(False)
    need(not attempts and not started.exists())
    payload.write_bytes(data)
    controls(False)
    mark(stage,2)
    invoke()
    need(attempts==[1] and started.read_bytes()==b"once")
    controls(False)
    need(entry._WINDOWS_START_WITNESSED is False and legacy.current_windows_sid(stage)==a.expected_sid)
    check_package(stage)
    mark(stage,6)
    return 0


def supervise(job, script, argv, env):
    """Use the fixed Job supervisor, distinguishing natural exit from forced cleanup."""
    terminal = []
    original = job.terminate

    def observe_then_terminate(handle, code):
        try:
            deadline = time.monotonic() + 2
            while True:
                stats = job.Accounting()
                if not job.query(handle, 1, ctypes.byref(stats), ctypes.sizeof(stats), None):
                    break
                if stats.active == 0 or time.monotonic() >= deadline:
                    terminal.append(stats.active)
                    break
                time.sleep(.025)
        finally:
            # Always keep old containment fallback and its post-cleanup check.
            fallback = original(handle, code)
        return fallback

    job.terminate = observe_then_terminate
    try:
        code, _, remaining = job.supervise(script, argv, 350, env)
    finally:
        job.terminate = original
    return code, terminal, remaining


def main(argv=None):
    a = parser().parse_args(argv)
    accept_args(a)
    hosted()
    script = Path(__file__).resolve(strict=True)
    need(script.parent == Path.cwd())
    admitted_imports(script.parent)
    if os.environ.get(CHILD) == "1":
        return worker(a)
    import private_job as job
    env = {name: os.environ[name] for name in os.environ if name.upper() in ENV_KEYS}
    env[CHILD] = "1"
    code, prior, after = supervise(job, script, list(sys.argv[1:] if argv is None else argv), env)
    observed = stages_observed(a.stage)
    if code != 0 or prior != [0] or after != 0 or observed != list(WORKER_STAGES):
        print(f"DF_HOLD_CHECKPOINTS={len(observed)}", flush=True)
        return 74
    for label in observed:
        print(label, flush=True)
    print("DF_HOLD_NATURAL_JOB_ZERO", flush=True)
    return 0


if __name__ == "__main__":
    try:
        result = main()
    except (Exception, KeyboardInterrupt):
        if os.environ.get(CHILD) != "1":
            print("DF_W09_ORDINARY_HARNESS_HOLD", file=sys.stderr, flush=True)
        result = 74
    sys.exit(result)

