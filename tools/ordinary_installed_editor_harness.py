"""One ordinary-account Windows Actions installed-read witness; no publication."""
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


BRANCH = "refs/heads/work/v1-offline-windows-guarded-start-once"
SOURCE_TREE = "b20cee936a83f0686f36b775f03f07a7654ec72e"
LABEL = "distillflow-personal-cloud@0.92.0"
LAUNCHER_PIN = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
PINS = {'distillflow-personal-cloud-0.92.0.zip': (1259554, 'ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11'), 'bundle_installer.py': (24820, '6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba'), 'release_integrity.py': (7733, 'b5dc02ce6d1df77b672dd47f6aa523929f61693ed36a04334f8f5eb800a9472f')}
WITNESS_PINS = {'check_installed_local_confirmed_intent_preview_120.py': '85b216e69273122aed302594a1ca2cec3e99771d1bcfffd19a171b269b231b9c', 'private_job.py': 'e168f82fe6f93de738caa81a8ab3afbb94158faad185adcbf7c90474f145235d'}
ENV_KEYS = frozenset("SYSTEMROOT WINDIR SYSTEMDRIVE PATH TEMP TMP USERPROFILE LOCALAPPDATA APPDATA "
                     "RUNNER_ENVIRONMENT GITHUB_ACTIONS GITHUB_REPOSITORY GITHUB_EVENT_NAME GITHUB_REF "
                     "GITHUB_SHA GITHUB_RUN_ATTEMPT".split())
CHILD = "_DF_W09_INSTALL_EDITOR_CHILD"
WORKER_STAGES = ('DF_V1_GUARD_ORDINARY_EXACT_INPUTS', 'DF_V1_GUARD_ACTUAL_DOCTOR_NATIVE_HOLDS_AND_RECHECK_OK', 'DF_V1_GUARD_WRONG_PIN_AND_CHANGED_LEAF_NO_CHILD')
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
    need({p.name for p in root.iterdir()} == WITNESS_PINS.keys() | {"ordinary_installed_editor_harness.py"})
    for leaf, pin in WITNESS_PINS.items():
        file_bytes(root/leaf, pin)
    sys.path.insert(0, str(root))


def check_package(stage):
    for name, (size, pin) in PINS.items():
        file_bytes(stage/name, pin, size, limit=45_000_000 if name == "assets.zip" else 2_000_000)


# CI-only worker appended to the ordinary-account supervisor harness.
def worker(a):
    import check_installed_local_confirmed_intent_preview_120 as legacy
    import contextlib
    import io
    import subprocess
    from types import SimpleNamespace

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
    # Execute the EXACT disabled release-reviewed bytes. The private fixture
    # toggles one non-public internal latch ONLY after this child is admitted;
    # nothing writes back to the reviewed files or generates a user launcher.
    exec(compile(raw,entry.__file__,"exec"),entry.__dict__)
    need(entry._WINDOWS_START_WITNESSED is False and sys.version_info[:3]==(3,11,9))
    installer=entry.load_installer(stage)
    workspace=stage/"install"
    workspace.mkdir()
    called=[]
    real_run=subprocess.run

    def probe(launcher, held):
        fs=installer._ReadOnlyTree()
        for access in (0x40000000,0x00010000): # GENERIC_WRITE, DELETE
            handle=fs.create(str(launcher),access,7,None,3,0x00200000,None)
            if handle not in (None,ctypes.c_void_p(-1).value):
                need(fs.close(handle))
                need(not held)
            else:
                need(held and ctypes.get_last_error()==32)

    def only_child(command, **kwargs):
        need(command==[sys.executable,"-I","-B","-S",
            str(workspace/entry.LABEL/"preview"/"launch.py"),"doctor"]
             and not called)
        need(kwargs["cwd"]==workspace/entry.LABEL and kwargs["timeout"]==20 and
             set(kwargs["env"])=={"SYSTEMROOT"})
        called.append("DOCTOR_CHILD")
        # The exact product launcher must already be held no-write/no-delete
        # by this ordinary owner. Ask the OS for handles only (no mutation).
        probe(Path(command[-2]),True)
        return real_run(command,**kwargs)

    entry.subprocess=SimpleNamespace(run=only_child, PIPE=subprocess.PIPE, DEVNULL=subprocess.DEVNULL,
                                     SubprocessError=subprocess.SubprocessError)
    def invoke(verb, digest):
        stdout,stderr=io.StringIO(),io.StringIO()
        old=sys.argv
        try:
            sys.argv=[str(source),verb,"--expected-product-sha256",digest,"--workspace",str(workspace)]
            with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
                rc=entry.main()
        finally:
            sys.argv=old
        return rc,stdout.getvalue(),stderr.getvalue()

    need(invoke("install",entry.PRODUCT)==(0,"INSTALLED_TREE_MATCH_NOT_EXECUTED\n",""))
    probe(workspace/entry.LABEL/"preview"/"launch.py",False)
    entry._WINDOWS_START_WITNESSED=True
    try:
        need(invoke("verify-start",entry.PRODUCT)==(0,"GUARDED_WINDOWS_OFFLINE_DOCTOR_REACHED\n","")
             and called==["DOCTOR_CHILD"])
        mark(stage,1)
        hold=(73,"","CANDIDATE_INTEGRITY_OR_PLATFORM_HOLD\n")
        need(invoke("verify-start","0"*64)==hold and called==["DOCTOR_CHILD"])
        # Scratch-only after handles and successful readback are released.
        # A changed leaf must fail whole installed-tree comparison before Popen.
        site=workspace/entry.LABEL/"preview"/"launch.py"
        before=site.read_bytes()
        with site.open("ab") as stream:
            stream.write(b"\n# deliberate CI-only integrity mismatch\n")
        need(site.read_bytes()!=before and invoke("verify-start",entry.PRODUCT)==hold
             and called==["DOCTOR_CHILD"])
    finally:
        entry._WINDOWS_START_WITNESSED=False
    need(legacy.current_windows_sid(stage)==a.expected_sid)
    check_package(stage)
    mark(stage,2)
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
        code, _, remaining = job.supervise(script, argv, 160, env)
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
        print(f"DF_V1_GUARD_CHECKPOINTS={len(observed)}", flush=True)
        return 74
    for label in observed:
        print(label, flush=True)
    print("DF_V1_GUARD_JOB_NATURAL_EXIT_ACTIVE_ZERO", flush=True)
    return 0


if __name__ == "__main__":
    try:
        result = main()
    except (Exception, KeyboardInterrupt):
        if os.environ.get(CHILD) != "1":
            print("DF_W09_ORDINARY_HARNESS_HOLD", file=sys.stderr, flush=True)
        result = 74
    sys.exit(result)

