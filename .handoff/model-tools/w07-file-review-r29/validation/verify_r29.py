"""Windows CPython black-box runner. The case is an independent, trusted transcript."""

import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


class Failure(Exception):
    pass


def require(condition, message):
    if not condition:
        raise Failure(message)


# Run this additional observation in memory. No helper is installed beside the SKU.
# Fail even if the program would catch an import error and fall back to HOLD.
AUDIT = r"""
import sys, os, atexit
script = sys.argv.pop(1)
sys.argv[0] = script
initial = sys.path[:]
base = os.path.normcase(sys.base_prefix)
canary = os.environ["PYTHONPATH"]

def deny(reason):
    os.write(2, ("AUDIT rejected " + reason + "\n").encode("ascii", "replace"))
    os._exit(125)

def trusted(path):
    p = os.path.normcase(os.path.abspath(os.fsdecode(path)))
    if p == os.path.normcase(script):
        return True
    if not p.startswith(base + os.sep):
        return False
    rel = p[len(base)+1:].split(os.sep)
    return (rel[0] in ("lib", "dlls") and "site-packages" not in rel
            or rel[0] == "python%d%d.zip" % sys.version_info[:2])

def check_path():
    if sys.path != initial or canary in sys.path:
        deny("search path")

def observe(event, args):
    if event == "open":
        path, mode, flags = args
        if isinstance(path, int):
            if path not in (0, 1, 2):
                deny("file descriptor")
        elif flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND) or not trusted(path):
            deny("file access")
    elif event == "import":
        check_path()
        if args[1] and not trusted(args[1]):
            deny("import origin")
    elif event == "exec":
        name = args[0].co_filename
        if not name.startswith("<") and not trusted(name):
            deny("code origin")
    elif event in ("os.listdir", "os.scandir"):
        if not isinstance(args[0], (str, bytes)) or (
                os.path.normcase(os.fsdecode(args[0])) != base and not trusted(args[0])):
            deny(event)
    elif event.startswith(("socket.", "winreg.", "ctypes.", "subprocess.", "shutil.")) or event in (
        "os.system", "os.startfile", "os.spawn", "os.exec", "os.chdir", "os.putenv",
        "os.unsetenv", "os.mkdir", "os.remove", "os.rmdir", "os.rename", "os.link",
        "os.symlink", "os.truncate", "os.utime", "os.chmod", "os.kill"):
        deny(event)

def finish():
    check_path()
    for mod in tuple(sys.modules.values()):
        origin = getattr(mod, "__file__", None)
        if origin and not trusted(origin):
            deny("module origin")
    os.write(2, b"\nAUDIT complete\n")

if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
    deny("flags")
for entry in initial:
    if os.path.normcase(entry) != base and not trusted(entry):
        deny("initial search path")
sys.addaudithook(observe)
atexit.register(finish)
main = type(sys)("__main__")
main.__file__ = script
main.__builtins__ = __builtins__
sys.modules["__main__"] = main
with open(script, "rb") as stream:
    code = compile(stream.read(), script, "exec")
exec(code, vars(main))
"""


def run_watched(root, command, env, data):
    # A latched subtree notification also detects create/delete and write/restore.
    # Exclude last-access time because the interpreter must read its own script.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    first = kernel.FindFirstChangeNotificationW
    first.argtypes = (wintypes.LPCWSTR, wintypes.BOOL, wintypes.DWORD)
    first.restype = wintypes.HANDLE
    wait = kernel.WaitForSingleObject
    wait.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    wait.restype = wintypes.DWORD
    close = kernel.FindCloseChangeNotification
    close.argtypes = (wintypes.HANDLE,)
    handle = first(str(root), True, 0x15F)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        result = subprocess.run(command, cwd=root / "app", env=env, input=data,
                                capture_output=True, timeout=15, shell=False)
        status = wait(handle, 100)
        if status == 0xFFFFFFFF:
            raise ctypes.WinError(ctypes.get_last_error())
        require(status == 258, "filesystem change under temporary root")
        return result
    finally:
        close(handle)


def snapshot(root):
    return {p.relative_to(root): (p.stat().st_mtime_ns, p.stat().st_ino,
                                  p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


def verify(source, case):
    require(sys.platform == "win32" and sys.implementation.name == "cpython",
            "requires Windows CPython")
    require(source.suffix.lower() == ".py" and source.is_file() and not source.is_symlink(),
            "supply one regular .py file")
    require(isinstance(case, dict) and set(case) == {"argv", "stdin", "exit", "stdout", "stderr"}
            and isinstance(case["argv"], list) and all(isinstance(a, str) for a in case["argv"])
            and all(isinstance(case[k], str) for k in ("stdin", "stdout", "stderr"))
            and type(case["exit"]) is int and case["stdin"].strip()
            and (case["stdout"] + case["stderr"]).strip(), "invalid or empty transcript")
    content = source.read_bytes()
    require(content, "empty script")
    with tempfile.TemporaryDirectory(prefix="w07-") as temp:
        root = Path(temp).resolve()
        app, poison, probes = (root / d for d in ("app", "canary", "probes"))
        for directory in (app, poison, probes):
            directory.mkdir()
        script = app / source.name
        script.write_bytes(content)
        require(list(app.iterdir()) == [script] and script.read_bytes() == content,
                "deployment differs from input")
        for name in ("sitecustomize", "argparse", "json", "pathlib", "r26", "r27", "legacy"):
            (poison / (name + ".py")).write_bytes(b"raise RuntimeError('PYTHONPATH canary')\n")
        sentinel = probes / "sentinel"
        sentinel.write_bytes(b"W07 synthetic sentinel\r\n")
        paths = {"@PAYLOAD@": probes / "payload", "@SENTINEL@": sentinel,
                 "@MISSING@": probes / "missing"}

        def expand(text):
            for token, path in paths.items():
                text = text.replace(token, str(path))
            return text

        argv = [expand(a) for a in case["argv"]]
        data = expand(case["stdin"]).encode("utf-8")
        expected = {k: expand(case[k]).encode("utf-8") for k in ("stdout", "stderr")}
        env = {"SystemRoot": os.environ["SystemRoot"], "TEMP": str(probes),
               "TMP": str(probes), "PYTHONPATH": str(poison)}
        before = snapshot(root)
        for label, extra in (("audited", ["-c", AUDIT]), ("direct", [])):
            cmd = [sys.executable, "-I", "-S", "-B", *extra, str(script), *argv]
            result = run_watched(root, cmd, env, data)
            require(snapshot(root) == before, f"{label}: layout or bytes changed")
            err = result.stderr
            if extra:
                marker = b"\nAUDIT complete\n"
                require(err.endswith(marker), f"audit incomplete: {err[-240:]!r}")
                err = err[:-len(marker)]
            require(result.returncode == case["exit"], f"{label}: exit {result.returncode}")
            for key, actual in (("stdout", result.stdout), ("stderr", err)):
                require(actual.replace(b"\r\n", b"\n") == expected[key].replace(b"\r\n", b"\n"),
                        f"{label}: unexpected {key}")
        print("PASS audited + direct; unchanged tree; SHA256", hashlib.sha256(content).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("script", type=Path)
    parser.add_argument("case", type=Path, help="trusted UTF-8 JSON transcript")
    args = parser.parse_args()
    try:
        verify(args.script, json.loads(args.case.read_text(encoding="utf-8-sig")))
    except (Failure, OSError, ValueError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"FAIL {exc}\n")


if __name__ == "__main__":
    main()
