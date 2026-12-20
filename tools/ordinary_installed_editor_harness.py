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


BRANCH = "refs/heads/work/v1-offline-cp314-sdk-abi-once"
SOURCE_TREE = "b20cee936a83f0686f36b775f03f07a7654ec72e"
LABEL = "distillflow-personal-cloud@0.92.0"
LAUNCHER_PIN = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
PINS = {'bundle_installer.py': (24820, '6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba'), 'release_integrity.py': (7733, 'b5dc02ce6d1df77b672dd47f6aa523929f61693ed36a04334f8f5eb800a9472f')}
WITNESS_PINS = {'check_installed_local_confirmed_intent_preview_120.py': '85b216e69273122aed302594a1ca2cec3e99771d1bcfffd19a171b269b231b9c', 'private_job.py': 'e168f82fe6f93de738caa81a8ab3afbb94158faad185adcbf7c90474f145235d'}
ENV_KEYS = frozenset("SYSTEMROOT WINDIR SYSTEMDRIVE PATH TEMP TMP USERPROFILE LOCALAPPDATA APPDATA "
                     "RUNNER_ENVIRONMENT GITHUB_ACTIONS GITHUB_REPOSITORY GITHUB_EVENT_NAME GITHUB_REF "
                     "GITHUB_SHA GITHUB_RUN_ATTEMPT".split())
CHILD = "_DF_W09_INSTALL_EDITOR_CHILD"
WORKER_STAGES = ('DF_ABI_ORDINARY_INPUTS', 'DF_ABI_OFFICIAL_VENDOR_BYTES_ADMITTED', 'DF_ABI_SDK_ARCHIVE_ADMITTED', 'DF_ABI_ALL_NATIVE_HOLDS_OPEN', 'DF_ABI_RUNTIME_AND_SDK_FILES_MATCH', 'DF_ABI_NATIVE_MODULE_ORIGINS_AND_RECHECK_OK')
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
    # Use exact release-disabled bytes; this fixture never enables the user path.
    exec(compile(raw,entry.__file__,"exec"),entry.__dict__)
    need(entry._WINDOWS_START_WITNESSED is False and sys.version_info[:3]==(3,11,9))
    installer=entry.load_installer(stage)
    import json
    from zipfile import ZipFile
    inputs=Path(__file__).resolve(strict=True).parents[1]
    need(inputs==stage.parents[1]/"inputs")
    name="python-3.14.11-embed-amd64.zip"
    vendor=inputs/name
    runtime=inputs/"python314"
    vendor_hash="52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
    vendor_raw=file_bytes(vendor,vendor_hash,12663205,limit=12663205)
    with ZipFile(io.BytesIO(vendor_raw)) as package:
        names=package.namelist()
        need(len(names)==len({x.casefold() for x in names})==37 and
             all(re.fullmatch(r"[A-Za-z0-9._-]+",x) and not x.endswith((".", " ")) for x in names)
             and {"python.exe","python314.dll","python314.zip","python314._pth","LICENSE.txt"}<=set(names)
             and package.testzip() is None)
        leaves={x:package.read(x) for x in names}
    mark(stage,1)
    sdk=inputs/"sdk314"; sdkzip=inputs/"mcp-1.30.0-cp314-win-amd64.zip"
    sdsha="4f406c5357a9e1ceba626a5d45fe03f574feca555c0cb1833693d30e945f4329"
    sdbytes=file_bytes(sdkzip,sdsha,42614059,limit=42614059)
    with ZipFile(io.BytesIO(sdbytes)) as pkg:
        sn=pkg.namelist()
        need(len(sn)==len({n.casefold() for n in sn})==1177 and pkg.testzip() is None)
        need(all(re.fullmatch(r"[A-Za-z0-9._+ -]+",c) and not c.endswith((".", " "))
                 for n in sn for c in n.split("/")))
        sf={n:pkg.read(n) for n in sn}
    pro=inputs/"abi_probe.py"
    expected_probe=(2174, '1b4a86a87bb53ac184937d31fc5ea4dbe32b731bab2b815285efa05c19c8cebd')
    need(file_bytes(pro,expected_probe[1],expected_probe[0])!=b"")
    mark(stage,2)
    fs=installer._ReadOnlyTree()
    def exact_runtime_exe(path, expected):
        import msvcrt
        need(path.name in {"python.exe","pythonw.exe"} and type(expected) is bytes)
        def sig(st, mode):
            need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_ino and
                 not (st.st_file_attributes & 0x400))
            return (st.st_dev,st.st_ino,mode,st.st_nlink,st.st_size,
                    st.st_mtime_ns,st.st_ctime_ns,st.st_file_attributes)
        with fs.absolute_parent(path) as (leaf,_):
            need(leaf==path)
            p0=leaf.lstat()
            t0=sig(p0,p0.st_mode)
            need(p0.st_size==len(expected) and p0.st_mode & 0o111==0o111)
            h=fs._win_open(leaf,False)
            try:
                need(fs._win_id(h,False)==p0.st_ino)
                fd=msvcrt.open_osfhandle(h,os.O_RDONLY|os.O_BINARY)
            except BaseException:
                fs.close(h)
                raise
            try:
                f0=os.fstat(fd)
                h0=sig(f0,f0.st_mode)
                # Only CPython 3.11.9's path-synthesized executable bits differ;
                # both same-origin comparisons retain the complete mode and fields.
                need(h0==sig(p0,p0.st_mode & ~0o111))
                with os.fdopen(fd,'rb',closefd=False) as stream:
                    need(stream.read(len(expected)+1)==expected)
                f1=os.fstat(fd);p1=leaf.lstat()
                need(sig(f1,f1.st_mode)==h0 and sig(p1,p1.st_mode)==t0 and
                     fs._win_id(h,False)==p0.st_ino)
            finally:
                os.close(fd)
    def match_runtime():
        need(fs.names(runtime,set(leaves))==set(leaves))
        for lname,value in leaves.items():
            f=runtime/lname
            if lname in {"python.exe","pythonw.exe"}:
                exact_runtime_exe(f,value)
                continue
            with fs.absolute_parent(f) as (leaf,parent):
                need(leaf==f and fs.read(leaf,parent,len(value))[0]==value)
    def match_sdk():
        dirs={sdk:set()}
        for n,value in sf.items():
            leaf=sdk/n
            with fs.absolute_parent(leaf) as (exact,parent):
                need(exact==leaf and fs.read(leaf,parent,len(value))[0]==value)
            while leaf!=sdk:
                dirs.setdefault(leaf.parent,set()).add(leaf.name)
                leaf=leaf.parent
        for d,names in dirs.items(): need(fs.names(d,names)==names)
    osdir=k.GetSystemWindowsDirectoryW
    buf=ctypes.create_unicode_buffer(260)
    osdir.argtypes=(wintypes.LPWSTR,wintypes.UINT)
    osdir.restype=wintypes.UINT
    need(0<osdir(buf,len(buf))<len(buf) and Path(buf.value).is_absolute())
    with contextlib.ExitStack() as hold:
        hold.enter_context(entry.held_windows_source(installer,inputs,[name,sdkzip.name,pro.name]))
        hold.enter_context(entry.held_windows_source(installer,runtime,leaves))
        hold.enter_context(entry.held_windows_source(installer,sdk,sf))
        mark(stage,3)
        match_runtime()
        match_sdk()
        need(file_bytes(vendor,vendor_hash,12663205,limit=12663205)==vendor_raw
             and file_bytes(sdkzip,sdsha,42614059,limit=42614059)==sdbytes
             and file_bytes(pro,expected_probe[1],expected_probe[0])!=b"")
        mark(stage,4)
        run=subprocess.run([str(runtime/"python.exe"),"-I","-B","-S",str(pro),str(sdk),str(runtime)],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
            cwd=runtime,env={"SYSTEMROOT":buf.value},timeout=40,check=False)
        need(run.returncode==0 and not run.stderr and 0<len(run.stdout)<4096 and
             json.loads(run.stdout)=={"status":"CP314_MCP_NATIVE_ABI_ORIGINS_MATCH","scope":"LOCAL_IMPORT_AND_SYNTHETIC_ABI_ONLY"})
        match_runtime()
        match_sdk()
    need(entry._WINDOWS_START_WITNESSED is False and legacy.current_windows_sid(stage)==a.expected_sid)
    check_package(stage)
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
        print(f"DF_ABI_CHECKPOINTS={len(observed)}", flush=True)
        return 74
    for label in observed:
        print(label, flush=True)
    print("DF_ABI_NATURAL_JOB_ACTIVE_ZERO", flush=True)
    return 0


if __name__ == "__main__":
    try:
        result = main()
    except (Exception, KeyboardInterrupt):
        if os.environ.get(CHILD) != "1":
            print("DF_W09_ORDINARY_HARNESS_HOLD", file=sys.stderr, flush=True)
        result = 74
    sys.exit(result)

