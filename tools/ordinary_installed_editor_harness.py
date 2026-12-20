"""One ordinary-account Windows Actions installed-read witness; no publication."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import time
from types import ModuleType


BRANCH = "refs/heads/work/w09-editor-winpipe-counted-writer"
SOURCE_TREE = "b20cee936a83f0686f36b775f03f07a7654ec72e"
LABEL = "distillflow-personal-cloud@0.92.0"
LAUNCHER_PIN = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
PINS = {'installed_read_launcher.py': (17524, '9f46c9b2243d5b031ad16784a85e65e00c0d15fac1dc1e503a24589ddf24da03'), 'windows_inherited_byte_pipe.py': (6440, '8204fd3a61731d407c0f5f293486827584850a875c1e4fe782b2626de5f16043'), 'production_read_session.py': (11409, '9415f9472831fe213ff12a7ad779d5e5bd7c9bd1326e16c0a89804484a9e4870'), 'windows_pipe_writer.py': (4213, '9d63cb4109904ac6ae2559130fa2432170d3406e4a5b16a2147d55c70fbe8712')}
WITNESS_PINS = {
    "private_job.py": "e168f82fe6f93de738caa81a8ab3afbb94158faad185adcbf7c90474f145235d",
    "check_installed_local_confirmed_intent_preview_120.py":
        "85b216e69273122aed302594a1ca2cec3e99771d1bcfffd19a171b269b231b9c",
    "check_installed_local_result_registration_140.py":
        "112bf9379b22968837bccb0c1406c3af5ad6d5022225e6001f94b131105af9ac",
    "freeze_local_registration_host_140.py": "0f74b3023c16a6a0df196e24e54a81f1f96c48fd7186039345c4856a91480788",
    "ordinary_editor.py": "61fa1a6cbca5e961897e2ad14bc2157f42cd61156152292578a27da1c2d850ff",
}
EXTENSION_PINS = {
    "package.json": "5922867936431dfb893cc2a6ae389e1c05efd6c2cf6ecab0143f59e15565888d",
    "extension.cjs": "15cff780dd7d7eb87205888d7f2bb630b5e618bbb226e4f9ffd2f6d617130402",
    "test.cjs": "507987b8c6a1237990ab18531e1c549c3e49b6775495439ed790895f5aba6686",
}
ENV_KEYS = frozenset("SYSTEMROOT WINDIR SYSTEMDRIVE PATH TEMP TMP USERPROFILE LOCALAPPDATA APPDATA "
                     "RUNNER_ENVIRONMENT GITHUB_ACTIONS GITHUB_REPOSITORY GITHUB_EVENT_NAME GITHUB_REF "
                     "GITHUB_SHA GITHUB_RUN_ATTEMPT".split())
CHILD = "_DF_W09_INSTALL_EDITOR_CHILD"
WORKER_STAGES = (
    "DF_W09_ORDINARY_DESKTOP_READY",
    "DF_W09_NO_PROJECT_INNOCUOUS_HOST",
    "DF_W09_EDITOR_COUNTED_WRITE_AND_STOP_VERIFIED",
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
        stream.write(b"synthetic counted writer, no project\n")
    caller = stage/"caller"
    caller.mkdir()
    for name,(size,pin) in PINS.items():
        editor.write_new(caller/name, file_bytes(stage/name, pin, size))
    mark(stage, 1)
    editor.SETTINGS = dict(editor.SETTINGS,**{"chat.mcp.autostart":"never"})
    observed = editor.run_editor(stage=stage, assets=a.editor_assets, editor_pin=a.editor_exe_sha256,
        extension_pins=EXTENSION_PINS, bridge_pin=PINS["installed_read_launcher.py"][1],
        expected_sid=a.expected_sid, verify_effective_sid=verify_sid)
    need(observed == "EDITOR_COUNTED_WRITE_AND_STOP_VERIFIED_PENDING_OUTER_CLEANUP")
    verify_sid(a.expected_sid, ordinary=True)
    check_package(stage)
    need(not any((stage/name).exists() for name in ("install","projects","inputs","revision-host")))
    mark(stage, 2)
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
        code, _, remaining = job.supervise(script, argv, 600, env)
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
        reason = "UNOBSERVED"
        try:
            from ordinary_editor import file_ as metadata_file
            value = json.loads(metadata_file(a.stage/"caller"/"writer-hold.json", 192)).get("reason")
            reason = value if type(value) is str and value in ('ENV_HOLD', 'SDK_PIN_HOLD', 'CODE_PIN_HOLD', 'SYNTHETIC_SESSION_HOLD', 'NATIVE_OR_SDK_HOLD', 'PUBLIC_WRITE_HOLD', 'PENDING_SLOT_BUSY', 'PENDING_TICKET_HOLD', 'PRE_READ_CONTROL_HOLD', 'PREMATURE_NATIVE_EOF', 'PROTOCOL_PIN_HOLD', 'REQUEST_ORDER_HOLD', 'PRIVATE_CALL_SCOPE_HOLD', 'WRONG_REQUEST_OUTPUT_HOLD', 'FIRST_NOT_COUNTED', 'FIRST_ATTEMPT_MISMATCH', 'FIRST_COUNT_MISMATCH', 'SECOND_ALREADY_WRITTEN', 'SECOND_STOP_UNOBSERVED_OR_UNSAFE', 'POST_STOP_INPUT_HOLD', 'POST_STOP_EOF_UNOBSERVED', 'INBOUND_LIMIT', 'INBOUND_FRAME_LIMIT', 'INBOUND_WIRE_HOLD', 'NATIVE_READ_HOLD', 'WIRE_METHOD_HOLD', 'WRITER_WITNESS_DEADLINE', 'FIXTURE_DIR_HOLD', 'RECEIPT_WRITE_HOLD') else "OTHER_HOLD"
        except Exception:
            pass
        print(f"DF_W09_EDITOR_WORKER_CHECKPOINTS={len(observed)} WRITER_HOLD={reason}", flush=True)
        return 74
    for label in observed:
        print(label, flush=True)
    print("DF_W09_EDITOR_JOB_NATURAL_EXIT=PASS ACTIVE=0 PENDING_OUTER_ACL_CLEANUP", flush=True)
    return 0


if __name__ == "__main__":
    try:
        result = main()
    except (Exception, KeyboardInterrupt):
        if os.environ.get(CHILD) != "1":
            print("DF_W09_ORDINARY_HARNESS_HOLD", file=sys.stderr, flush=True)
        result = 74
    sys.exit(result)
