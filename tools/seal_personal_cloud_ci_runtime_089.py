"""CI 089 only: seal the plain isolated Python core without copying tool extras."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys


ROOT_DLL = re.compile(r"(?:python3(?:\d+)?|vcruntime140(?:_1)?|msvcp140(?:_1|_2)?|ucrtbase)\.dll", re.I)
PRUNE = {"__pycache__", "site-packages", "dist-packages", "test", "tests", "idlelib", "tkinter",
         "turtledemo", "ensurepip", ".git"}
CORE = {"python.exe", f"python{sys.version_info.major}{sys.version_info.minor}.dll"}
DIAG = {"status": "HOLD", "phase": "bootstrap", "files": 0, "bytes": 0, "pruned": 0}


def run(installer_file, dest):
    api = runpy.run_path(installer_file)
    plain, need = api["plain_path"], api["need"]
    DIAG["phase"] = "prefix"
    prefix = Path(sys.base_prefix)
    need(os.name == "nt" and prefix.is_absolute(), "Windows native prefix required")
    prefix = plain(prefix, directory=True)
    need(not os.path.lexists(prefix / "pyvenv.cfg"), "unexpected prefix configuration")
    need(not any(os.path.lexists(prefix / name) for name in
                 ("python._pth", f"python{sys.version_info.major}{sys.version_info.minor}._pth")),
         "unexpected isolated path configuration")

    DIAG["phase"] = "executable"
    exe = plain(prefix / "python.exe", directory=False)
    native = plain(sys._base_executable, directory=False)
    need(exe.samefile(native), "interpreter does not match prefixed native executable")
    DIAG["phase"] = "core-dll"
    for name in CORE - {"python.exe"}:
        plain(prefix / name, directory=False)
    DIAG["phase"] = "stdlib-directory"
    lib = plain(prefix / "Lib", directory=True)
    plain(lib / "os.py", directory=False)
    plain(lib / "encodings" / "__init__.py", directory=False)
    DIAG["phase"] = "extension-directory"
    dlls = plain(prefix / "DLLs", directory=True)
    plain(dlls / "_ctypes.pyd", directory=False)

    DIAG["phase"] = "protected-destination"
    target = Path(dest)
    plain(target.parent, directory=True)
    target.mkdir()

    def copy(leaf):
        leaf = plain(leaf, directory=False)
        destfile = target / leaf.relative_to(prefix)
        body = api["small_file"](leaf, 32 * 1024 * 1024)
        need(DIAG["files"] < 10000 and DIAG["bytes"] + len(body) <= 512 * 1024 * 1024,
             "runtime inventory exceeds limits")
        destfile.parent.mkdir(parents=True, exist_ok=True)
        with destfile.open("xb") as out:
            out.write(body)
        need(hashlib.sha256(body).digest() ==
             hashlib.sha256(api["small_file"](destfile, len(body))).digest(),
             "runtime copy digest differs")
        DIAG["files"] += 1
        DIAG["bytes"] += len(body)

    def walk(folder):
        with os.scandir(folder) as children:
            for node in children:
                # Classify by name before touching optional entries.
                name = node.name.lower()
                if name in PRUNE or name.endswith((".pyc", ".pyo", ".pdb", ".chm")):
                    DIAG["pruned"] += 1
                    continue
                path = Path(node.path)
                if node.is_dir(follow_symlinks=False):
                    walk(plain(path, directory=True))
                else:
                    copy(path)

    DIAG["phase"] = "core-copy"
    copy(exe)
    with os.scandir(prefix) as children:
        for node in children:
            if ROOT_DLL.fullmatch(node.name):
                copy(Path(node.path))
    DIAG["phase"] = "extension-copy"
    walk(dlls)
    DIAG["phase"] = "stdlib-copy"
    walk(lib)

    DIAG["phase"] = "isolated-prefix-check"
    script = (
        "import ctypes, hashlib, json, os, ssl, sqlite3, subprocess, sys, zipfile;"
        "print(json.dumps([sys.version_info[:3], sys.implementation.cache_tag, "
        "sys.flags.isolated, sys.flags.no_site, os.path.normcase(sys.base_prefix),"
        "os.path.normcase(sys.executable)]))"
    )
    env = {name: os.environ[name] for name in ("SystemRoot", "WINDIR", "SystemDrive")
           if name in os.environ}
    result = subprocess.run([str(target / "python.exe"), "-I", "-B", "-S", "-c", script],
                            cwd=target, env=env, capture_output=True, timeout=20, check=True)
    expected = [list(sys.version_info[:3]), sys.implementation.cache_tag, 1, 1,
                os.path.normcase(str(target)), os.path.normcase(str(target / "python.exe"))]
    need(json.loads(result.stdout) == expected, "sealed interpreter identity or prefix mismatch")
    DIAG.update(status="SEALED_NATIVE_ISOLATED_RUNTIME", phase="complete")


if __name__ == "__main__":
    try:
        run(*sys.argv[1:])
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        print(json.dumps(DIAG, sort_keys=True))
        sys.exit(2)
    print(json.dumps(DIAG, sort_keys=True))
