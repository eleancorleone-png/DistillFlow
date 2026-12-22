"""One ordinary-account Windows Actions installed-read witness; no publication."""
import argparse
import base64
import ctypes
from ctypes import wintypes
import hashlib
import json
from importlib.util import spec_from_file_location, module_from_spec
from secrets import token_hex
import os
from pathlib import Path
import re
import stat
import sys
import time
from types import ModuleType


BRANCH = "refs/heads/work/w09-editor-packaged-custody-once"
SOURCE_TREE = "84546b409bb62dfeacf6783c691311d07be33762"
LABEL = "distillflow-personal-cloud@0.92.0"
LAUNCHER_PIN = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
PINS = {
    "bundle_installer.py": (None, "6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba"),
    "product.zip": (1274101, "8d918277e92713ed77c72b86476e5cdd1b3bc2d4909c6dd14ee0472988bfbb45"),
    "assets.zip": (42592865, "7c45e1aff4301a35754d0d86ba5b929b32e8f61df082f6468af0e9f6beffce45"),
    "private_read_companion_141.py": (37871, "c020038ab73a61a5b3bd719ef956d04f92f21dc6ccac6536ce6a59dbcc9a3236"),
    "installed_read_launcher.py": (19503, "befae413c56a701a160b5c63f02e61d2f95d614959691991b969c7a53299c53f"),
}
WITNESS_PINS = {
    "private_job.py": "e168f82fe6f93de738caa81a8ab3afbb94158faad185adcbf7c90474f145235d",
    "check_installed_local_confirmed_intent_preview_120.py":
        "85b216e69273122aed302594a1ca2cec3e99771d1bcfffd19a171b269b231b9c",
    "check_installed_local_result_registration_140.py":
        "112bf9379b22968837bccb0c1406c3af5ad6d5022225e6001f94b131105af9ac",
    "freeze_local_registration_host_140.py": "0f74b3023c16a6a0df196e24e54a81f1f96c48fd7186039345c4856a91480788",
    "ordinary_editor.py": "74081e09910b979f79a2274ed0a89c5d239845a9d3486c9735f51cbc6bf873d6",
}
EXTENSION_PINS = {
    "package.json": "5922867936431dfb893cc2a6ae389e1c05efd6c2cf6ecab0143f59e15565888d",
    "extension.cjs": "15cff780dd7d7eb87205888d7f2bb630b5e618bbb226e4f9ffd2f6d617130402",
    "test.cjs": "6380b779e42135b23f01f27dc011a892d2d8261c91e715ba757d065e68da8def",
}
ENV_KEYS = frozenset("SYSTEMROOT WINDIR SYSTEMDRIVE PATH TEMP TMP USERPROFILE LOCALAPPDATA APPDATA "
                     "RUNNER_ENVIRONMENT GITHUB_ACTIONS GITHUB_REPOSITORY GITHUB_EVENT_NAME GITHUB_REF "
                     "GITHUB_SHA GITHUB_RUN_ATTEMPT".split())
CHILD = "_DF_W09_INSTALL_EDITOR_CHILD"
WORKER_STAGES = (
    "DF_W09_ORDINARY_DESKTOP_READY",
    "DF_W09_FIXED_ORDINARY_INSTALL_OK",
    "DF_W09_ORDINARY_SNAPSHOTS_UNCHANGED",
)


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
    for arg in ("stage", "editor-assets", "checkout-probe"):
        p.add_argument("--" + arg, required=True, type=Path)
    p.add_argument("--private-envelope", action="store_true")
    p.add_argument("--expected-sid", required=True)
    p.add_argument("--editor-exe-sha256", required=True)
    return p


def accept_args(a):
    need(all(x.is_absolute() for x in (a.stage, a.editor_assets, a.checkout_probe))
         and re.fullmatch(r"df-w09-editor-[a-f0-9]{32}", a.stage.name)
         and not any(x.is_relative_to(y) or y.is_relative_to(x)
                     for x, y in ((a.stage, a.editor_assets), (a.stage, a.checkout_probe),
                                  (a.editor_assets, a.checkout_probe)))
         and re.fullmatch(r"S-1-5-21(?:-[0-9]+){4}", a.expected_sid)
         and re.fullmatch(r"[a-f0-9]{64}", a.editor_exe_sha256))


def hosted(private_envelope):
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode
         and sys.version_info[:3] == (3, 11, 9) and ctypes.sizeof(ctypes.c_void_p) == 8
         and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
         and os.environ.get("GITHUB_ACTIONS") == "true"
         and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow"
         and os.environ.get("GITHUB_EVENT_NAME") == "push"
         and os.environ.get("GITHUB_REF") == ("refs/heads/work/w11-native-private-handoff-188" if private_envelope else BRANCH)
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


def desktop_ready():
    # No desktop switch, window dispatch, or access to a different account's UI.
    class Flags(ctypes.Structure):
        _fields_ = [("inherit", wintypes.BOOL), ("reserved", wintypes.BOOL), ("flags", wintypes.DWORD)]
    d = ctypes.WinDLL("user32", winmode=0x800)
    k = ctypes.WinDLL("kernel32", winmode=0x800)

    def api(dll, name, result, *args):
        fn = getattr(dll, name)
        fn.restype, fn.argtypes = result, args
        return fn

    w, c = wintypes, ctypes
    station = api(d, "GetProcessWindowStation", w.HANDLE)()
    info = api(d, "GetUserObjectInformationW", w.BOOL, w.HANDLE, c.c_int,
               c.c_void_p, w.DWORD, c.POINTER(w.DWORD))
    flags, got = Flags(), w.DWORD()
    need(station and info(station, 1, c.byref(flags), c.sizeof(flags), c.byref(got))
         and flags.flags & 1)  # WSF_VISIBLE
    get_desktop = api(d, "GetThreadDesktop", w.HANDLE, w.DWORD)
    current = get_desktop(api(k, "GetCurrentThreadId", w.DWORD)())
    open_input = api(d, "OpenInputDesktop", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
    need(current)
    handle = open_input(0, False, 1)  # DESKTOP_READOBJECTS only
    close = api(d, "CloseDesktop", w.BOOL, w.HANDLE)
    need(handle)

    def desktop_name(subject):
        name = c.create_unicode_buffer(256)
        need(info(subject, 2, name, c.sizeof(name), c.byref(got)) and name.value)
        return name.value

    try:
        need(desktop_name(current) == desktop_name(handle))
    finally:
        need(close(handle))


def check_package(stage):
    for name, (size, pin) in PINS.items():
        file_bytes(stage/name, pin, size, limit=45_000_000 if name == "assets.zip" else 2_000_000)


def worker(a):
    import check_installed_local_confirmed_intent_preview_120 as legacy
    import check_installed_local_result_registration_140 as fixture
    import ordinary_editor as editor

    stage = editor.dir_(a.stage)
    editor.dir_(a.editor_assets)
    need({item.name for item in stage.iterdir()} == PINS.keys()
         and legacy.checkout_unavailable(a.checkout_probe))

    def verify_sid(expected, *, ordinary):
        need(ordinary is True
             and not ctypes.WinDLL("shell32", winmode=0x800).IsUserAnAdmin()
             and legacy.current_windows_sid(stage) == expected)
    verify_sid(a.expected_sid, ordinary=True)
    k = ctypes.WinDLL("kernel32", winmode=0x800)
    process, in_job = k.GetCurrentProcess, k.IsProcessInJob
    process.restype, process.argtypes = wintypes.HANDLE, ()
    in_job.restype, in_job.argtypes = wintypes.BOOL, (wintypes.HANDLE, wintypes.HANDLE,
                                                    ctypes.POINTER(wintypes.BOOL))
    inherited = wintypes.BOOL()
    need(in_job(process(), None, ctypes.byref(inherited)) and inherited.value)
    desktop_ready()
    mark(stage, 0)
    check_package(stage)
    # Exclusivity after all prechecks; a second invocation refuses.
    with (stage/"witness-started").open("xb") as stream:
        stream.write(b"synthetic ordinary install and editor only\n")
    product, installer = stage/"product.zip", stage/"bundle_installer.py"
    package_pin = PINS["product.zip"][1]
    install = stage/"install"
    install.mkdir()
    need(legacy.exact_proc(legacy.launch(installer, "init-workspace", install, cwd=stage), 0)
         ["status"] == "WORKSPACE_READY")
    need(legacy.exact_proc(legacy.launch(installer, "install", product, "--sha256", package_pin,
                                       "--workspace", install, cwd=stage), 0)
         ["status"] == "FILES_INSTALLED_NOT_EXECUTED")
    launcher = install/LABEL/"preview"/"launch.py"
    file_bytes(launcher, LAUNCHER_PIN)
    name = "private_read_companion_141.py"
    raw = file_bytes(stage/name, PINS[name][1], PINS[name][0])
    entry = ModuleType("checked_w09_private_companion")
    entry.__file__ = str(stage/name)
    exec(compile(raw, entry.__file__, "exec"), entry.__dict__)
    need(entry.S == SOURCE_TREE and entry.P == package_pin and entry.I == PINS["bundle_installer.py"][1])
    _, _, installed_root, held_launcher, _ = entry._pinned_installation(installer, install, product)
    need(held_launcher == launcher)
    mark(stage, 1)
    caller, projects, inputs = stage/"caller", stage/"projects", stage/"inputs"
    for path in (caller, projects, inputs):
        path.mkdir()
    name = "installed_read_launcher.py"
    editor.write_new(caller/name, file_bytes(stage/name, PINS[name][1], PINS[name][0]))
    workspace, bridge_stage = projects/"revised", stage/"revision-host"
    for path in (workspace, bridge_stage):
        legacy.private(path, a.expected_sid)
    baseline = legacy.put(inputs/"baseline.txt", legacy.MATERIAL_SOURCE)
    policy = legacy.put(inputs/"policy.json", legacy.canonical(dict(
        schema="DF-INTEGER-REVIEW/1", target="tally", signature=["n"],
        cases=[dict(inputs=[3], expected=5), dict(inputs=[-4], expected=-2)])) + b"\n")
    proposal = legacy.put(inputs/"proposal.json",
                          legacy.canonical(dict(before="n + 7", after="n + 2")) + b"\n")
    old = legacy.put(inputs/"original.txt", fixture.ORIGINAL)
    new = legacy.put(inputs/"revision.txt", fixture.REVISION)
    roles = dict(zip(legacy.ROLES, (baseline, proposal, policy)))
    pins = {role: hashlib.sha256(path.read_bytes()).hexdigest() for role,path in roles.items()}
    project_id, binding, _ = fixture.seed(launcher, caller, workspace, old, new, roles, pins)
    expected = dict(project_id=project_id, current="REVISION", binding_sha256=binding)
    need(entry._read_selected_folder(installed_root, launcher, str(workspace)) == expected)
    reserve=dict(project_id=project_id, current="REVISION", binding=binding, occurrence=token_hex(16),
        expected_body_sha256=hashlib.sha256(legacy.canonical(
            dict(status="LOCAL_PREVIEW_ONLY",current="REVISION",intent=fixture.REVISION_INTENT))+b"\n").hexdigest())
    editor.write_new(caller/"private-reserve.json",editor.canonical(reserve))
    before = [legacy.capture(path) for path in (install, inputs, workspace)]
    # Avoid unrelated background initialization. This changes only the dedicated
    # test profile settings, not Trust, policy, or global editor settings.
    editor.SETTINGS = dict(editor.SETTINGS, **{"chat.mcp.autostart": "never"})
    observed = editor.run_editor(stage=stage, assets=a.editor_assets, editor_pin=a.editor_exe_sha256,
                                 extension_pins=EXTENSION_PINS, bridge_pin=PINS[name][1],
                                 expected_sid=a.expected_sid, verify_effective_sid=verify_sid)
    need(observed == "EDITOR_SIGNALS_VERIFIED_PENDING_OUTER_CLEANUP")
    verify_sid(a.expected_sid, ordinary=True)
    need(entry._read_selected_folder(installed_root, launcher, str(workspace)) == expected)
    need([legacy.capture(path) for path in (install, inputs, workspace)] == before)
    check_package(stage)
    mark(stage, 2)
    return 0


def verify_same_occurrence_after_job(a, active, set_phase):
    # Called after the actual editor/writer-owned process Job reached zero
    # naturally; never infer an exit from the contents of the JSON-RPC response.
    set_phase("INSTALL_BINDING")
    from ordinary_editor import file_, canonical, write_new
    stage=a.stage
    caller, install = stage/"caller", stage/"install"
    installer, product = stage/"bundle_installer.py", stage/"product.zip"
    package_pin=PINS["product.zip"][1]
    entry_path=stage/"private_read_companion_141.py"
    raw=file_bytes(entry_path,PINS[entry_path.name][1],PINS[entry_path.name][0])
    entry=ModuleType("checked_w09_custody_reopen")
    entry.__file__=str(entry_path)
    exec(compile(raw,entry.__file__,"exec"),entry.__dict__)
    need(entry.S==SOURCE_TREE and entry.P==package_pin and entry.I==PINS["bundle_installer.py"][1])
    _,_,root,launcher,_=entry._pinned_installation(installer,install,product)
    # Load W11 only from the independently verified installed product.
    set_phase("WITNESS_LOAD")
    init = root/"distillflow"/"__init__.py"
    spec = spec_from_file_location("distillflow",init,submodule_search_locations=[str(init.parent)])
    installed = module_from_spec(spec)
    need("distillflow" not in sys.modules)
    sys.modules[spec.name] = installed
    spec.loader.exec_module(installed)
    modules = {}
    from importlib import import_module
    installed_pins = {'local_custody_reopen.py': {'bytes': 7790, 'sha256': 'e1ff3ce48ef54d447bd3379e367d61b2c4557becdb645a59eb33c2939d480058'}, 'local_custody_seal.py': {'bytes': 2708, 'sha256': '6c3eb223780a5d280fa89441f45d4b19df1d4ef2a2f41be487eaf0225fab3225'}}
    for leaf, proof in installed_pins.items():
        path = root/"distillflow"/leaf
        file_bytes(path, proof["sha256"], proof["bytes"])
        qualified = "distillflow."+path.stem
        need(qualified not in sys.modules or Path(sys.modules[qualified].__file__).resolve(strict=True) == path)
        module = import_module(qualified)
        need(Path(module.__file__).resolve(strict=True) == path)
        modules[path.stem] = module
    set_phase("CAPTURE_RECEIPTS")
    pair=json.loads(file_(caller/"private-counted-pair.json",66000))
    req,res=bytes.fromhex(pair["request"]),bytes.fromhex(pair["response"])
    reserve=json.loads(file_(caller/"private-reserve.json",768))
    end=json.loads(file_(caller/"writer-terminal.json",256))
    owned=json.loads(file_(caller/"owner-process-exit.json",256))
    need(owned==dict(source="DIRECT_CHILD_HANDLE",exit_code=0,forced_cleanup=False) and
         end.get("native_eof") in ("HANDLE_EOF","BROKEN_PIPE","PIPE_NOT_CONNECTED") and
         end.get("attempts")==1 and end.get("second_attempts")==0 and end.get("replay") is False)
    set_phase("SEAL")
    status,blob=modules["local_custody_seal"].seal_observed_exchange(
      reserve=reserve,request=req,response=res,observed_terminal=dict(occurrence=reserve["occurrence"],
        count=pair["native_bytes"],drained_to_eof=True,natural_exit=True,job_active_after_exit=active,
        sender_exit=0,responder_exit=owned["exit_code"]))
    need(status=="LOCAL_SEALED_CLEAN")
    # Private single-create local version substitute only, no AWS adapter.
    key="synthetic/same-occurrence"
    version="fixture-"+reserve["occurrence"]
    path=caller/"private-retained-fixture-version"
    set_phase("RETAIN")
    write_new(path,blob)
    pin={k:v for k,v in reserve.items() if k!="expected_body_sha256"}
    pin.update(key=key,version=version,version_sha256=hashlib.sha256(version.encode()).hexdigest(),
               size=len(blob),sha256=hashlib.sha256(blob).hexdigest())
    calls=[]
    def get_version(k,v):
        calls.append((k,v))
        need(calls==[(key,version)])
        return version,file_(path,32768)
    # Preserve the exact nonce-bearing row already verified by the existing
    # select-folder-v1 validator. Do not synthesize a nonce or relax its check.
    original_metadata=entry._folder_selection_metadata
    def guarded_reopen():
        rows=[]
        def remember(row,nonce):
            meta=original_metadata(row,nonce)
            rows.append(dict(row))
            return meta
        entry._folder_selection_metadata=remember
        try:
            result=entry._read_selected_folder(root,launcher,str(stage/"projects"/"revised"))
        finally:
            entry._folder_selection_metadata=original_metadata
        need(len(rows)==1 and result=={k:rows[0][k] for k in
                                        ("project_id","current","binding_sha256")})
        return rows[0]
    set_phase("REOPEN")
    reread=modules["local_custody_reopen"].verify_reopened_evidence(
        pin=pin,reserve=reserve,open_current=guarded_reopen,get_exact_version=get_version)
    need(reread=="LOCAL_EXACT_VERSION_MATCH" and len(calls)==1)
    return blob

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
        code, _, remaining = job.supervise(script, argv, 600, env)
    finally:
        job.terminate = original
    return code, terminal, remaining


def main(argv=None):
    a = parser().parse_args(argv)
    accept_args(a)
    need(a.private_envelope)
    hosted(a.private_envelope)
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
        print(f"DF_W09_EDITOR_WORKER_CHECKPOINTS={len(observed)}", flush=True)
        return 74
    phase = "INSTALL_BINDING"
    def set_phase(label):
        nonlocal phase
        phase = label
    try:
        blob = verify_same_occurrence_after_job(a, prior[0], set_phase)
        need(type(blob) is bytes and 0 < len(blob) <= 32768)
    except (Exception, KeyboardInterrupt):
        # An exit and Job boundary were observed; no raw exception or data goes to CI.
        print(f"DF_W09_POST_EXIT_HOLD={phase}", flush=True)
        return 74
    for label in observed:
        print(label, flush=True)
    print("DF_W09_EDITOR_PRIVATE_COUNTED_PAIR_OK", flush=True)
    print("DF_W09_PACKAGED_CUSTODY_MODULES_OK", flush=True)
    print("DF_W09_SAME_OCCURRENCE_LOCAL_VERSION_REOPEN_OK", flush=True)
    print("DF_W09_EDITOR_MCP_CHILD_HANDLE_EXIT_ZERO", flush=True)
    print("DF_W09_EDITOR_JOB_NATURAL_EXIT=PASS ACTIVE=0 PENDING_OUTER_ACL_CLEANUP", flush=True)
    if a.private_envelope:
        # The privileged runner consumes its existing private stdout pipe; never log this field.
        print("DF188_PRIVATE_ENVELOPE=" + base64.b64encode(blob).decode("ascii"), flush=True)
    return 0


if __name__ == "__main__":
    try:
        result = main()
    except (Exception, KeyboardInterrupt):
        if os.environ.get(CHILD) != "1":
            print("DF_W09_ORDINARY_HARNESS_HOLD", file=sys.stderr, flush=True)
        result = 74
    sys.exit(result)
