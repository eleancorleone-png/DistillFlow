"""Windows ordinary personal offline install and review, synthetic data only; no publication."""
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


BRANCH = "refs/heads/work/w09-personal-outer-kit-once"
PINS = {'bundle_installer.py': (24820, '6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba'), 'release_integrity.py': (7733, 'b5dc02ce6d1df77b672dd47f6aa523929f61693ed36a04334f8f5eb800a9472f')}
WITNESS_PINS = {'check_installed_local_confirmed_intent_preview_120.py': '85b216e69273122aed302594a1ca2cec3e99771d1bcfffd19a171b269b231b9c', 'private_job.py': 'e168f82fe6f93de738caa81a8ab3afbb94158faad185adcbf7c90474f145235d'}
ENV_KEYS = frozenset("SYSTEMROOT WINDIR SYSTEMDRIVE PATH TEMP TMP USERPROFILE LOCALAPPDATA APPDATA "
                     "RUNNER_ENVIRONMENT GITHUB_ACTIONS GITHUB_REPOSITORY GITHUB_EVENT_NAME GITHUB_REF "
                     "GITHUB_SHA GITHUB_RUN_ATTEMPT".split())
CHILD = "_DF_W09_INSTALL_EDITOR_CHILD"
WORKER_STAGES = ("DF_PERSONAL_ORDINARY_JOB", "DF_PERSONAL_OUTER_AND_INNER_PINS_SYSTEM_API_OK", "DF_PERSONAL_INSTALL_AND_NO_OVERWRITE", "DF_PERSONAL_INSTALLED_STATIC_REVIEW", "DF_PERSONAL_VERIFY_START_HOLD_73", "DF_PERSONAL_ALTERED_INSTALL_DENIED")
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
         and not any(stage.iterdir()))
    need(legacy.checkout_unavailable(a.checkout_probe)
         and legacy.current_windows_sid(stage)==a.expected_sid
         and not ctypes.WinDLL("shell32",winmode=0x800).IsUserAnAdmin())
    k=ctypes.WinDLL("kernel32",winmode=0x800)
    process,in_job=k.GetCurrentProcess,k.IsProcessInJob
    process.restype,process.argtypes=wintypes.HANDLE,()
    in_job.restype,in_job.argtypes=wintypes.BOOL,(wintypes.HANDLE,wintypes.HANDLE,ctypes.POINTER(wintypes.BOOL))
    inherited=wintypes.BOOL()
    need(in_job(process(),None,ctypes.byref(inherited)) and inherited.value)
    import subprocess
    inputs = Path(__file__).resolve(strict=True).parents[1]
    check_package(inputs)
    mark(stage,0)
    from zipfile import ZipFile, ZipInfo
    kit = stage/"candidate.zip"
    expected = "260b68da20f3da85c48591f35f8b3e11d89c09ac26f6ce484c9f95fa11a38336"
    with ZipFile(kit,"x") as z:
        for leaf in sorted([*PINS,"personal_offline.py","distillflow-personal-cloud-0.92.0.zip"]):
            info = ZipInfo(leaf)
            info.create_system = 0
            z.writestr(info,(inputs/leaf).read_bytes())
    folder = stage/"Verified Kit"
    extract = "import hashlib, io, pathlib, sys, zipfile\nsource, target, expected = sys.argv[1:]\nwith open(source, \"rb\") as f:\n    raw = f.read(1298047)\nif len(raw) != 1298046 or hashlib.sha256(raw).hexdigest() != expected:\n    sys.exit(73)\ndest = pathlib.Path(target)\nif not dest.is_absolute() or dest.parent.resolve(strict=True) != dest.parent:\n    sys.exit(73)\nwith zipfile.ZipFile(io.BytesIO(raw)) as z:\n    if z.namelist() != [\"bundle_installer.py\", \"distillflow-personal-cloud-0.92.0.zip\", \"personal_offline.py\", \"release_integrity.py\"]:\n        sys.exit(73)\n    dest.mkdir()\n    for name in z.namelist():\n        with (dest/name).open(\"xb\") as out:\n            out.write(z.read(name))"
    for pin, status in (("0"*64,73),(expected,0)):
        unpack = subprocess.run([sys.executable,"-I","-B","-S","-c",extract,str(kit),str(folder),pin],
                                cwd=stage,stdin=subprocess.DEVNULL,capture_output=True,timeout=20)
        need(unpack.returncode==status and not unpack.stdout and not unpack.stderr)
        need(folder.exists()==(status==0))
    script = folder/"personal_offline.py"
    for leaf in folder.iterdir():
        need(leaf.read_bytes()==(inputs/leaf.name).read_bytes())
    # Exercise system directory resolution with no environment override available.
    probe=ModuleType("_verified_personal")
    exec(compile(script.read_bytes(),str(script),"exec"),probe.__dict__)
    saved=os.environ.pop("SYSTEMROOT")
    try:
        need(Path(probe.system_root())==Path(saved))
    finally:
        os.environ["SYSTEMROOT"]=saved
    product = "ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11"
    dest = stage/"Personal Install"
    dest.mkdir()

    def invoke(verb, expected=None, pin=product):
        proc = subprocess.run([sys.executable,"-I","-B","-S",str(script),verb,str(dest),pin],
                              cwd=stage,stdin=subprocess.DEVNULL,capture_output=True,timeout=75)
        if expected is None:
            need(proc.returncode==73 and not proc.stdout and proc.stderr.splitlines()==[b"PERSONAL_OFFLINE_HOLD"])
        else:
            need(proc.returncode==0 and not proc.stderr and proc.stdout.splitlines()==[expected])

    invoke("install",pin="0"*64)
    invoke("first-review")
    need(not list(dest.iterdir()))
    mark(stage,1)
    invoke("install",b"PERSONAL_INSTALLED_NOT_STARTED")
    invoke("install")
    mark(stage,2)
    invoke("first-review",b"PERSONAL_STATIC_REVIEW_OK_NO_DISPATCH")
    need(not list(dest.glob(".df-example-*")))
    mark(stage,3)
    proc = subprocess.run([sys.executable,"-I","-B","-S",str(folder/"release_integrity.py"),
                           "verify-start","--workspace",str(dest),"--expected-product-sha256",product],
                          cwd=stage,stdin=subprocess.DEVNULL,capture_output=True,timeout=45)
    need(proc.returncode==73 and not proc.stdout and
         proc.stderr.splitlines()==[b"CANDIDATE_INTEGRITY_OR_PLATFORM_HOLD"])
    mark(stage,4)
    launch = dest/"distillflow-personal-cloud@0.92.0"/"preview"/"launch.py"
    with launch.open("ab") as f:
        f.write(b"\n# synthetic altered copy\n")
    invoke("first-review")
    check_package(inputs)
    need(legacy.current_windows_sid(stage)==a.expected_sid)
    mark(stage,5)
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
    print("DF_PERSONAL_NATURAL_JOB_ZERO", flush=True)
    return 0


if __name__ == "__main__":
    try:
        result = main()
    except (Exception, KeyboardInterrupt):
        if os.environ.get(CHILD) != "1":
            print("DF_W09_ORDINARY_HARNESS_HOLD", file=sys.stderr, flush=True)
        result = 74
    sys.exit(result)

