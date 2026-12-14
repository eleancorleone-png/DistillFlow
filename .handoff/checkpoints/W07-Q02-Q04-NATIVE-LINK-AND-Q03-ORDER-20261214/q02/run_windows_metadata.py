"""Hosted x64 Windows only; invoke the exact Q02 R1 fixture against R2.

No parameters, original evidence, provider, trace, privilege or service.
Build and run inside a fresh per-job temporary directory. The owned test
file is deleted by the R1 handle, then checked absent before cleanup.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SOURCES = {
    HERE.parents[1] / "W07-Q03-DOCS-AND-FOUR-LANE-20261214/q02_fixture_pair_r2.cpp":
        "7ab60e756a1a5d6f5a16ff8de4365029cb131c589a4771f1e33705042088ff86",
    HERE / "q02_synthetic_pair_r1.cpp":
        "e4d4c956b3352cef5977ce83f69e7ed3d35a4bd3cc6a9985c2a05e43aad5f7cf",
}
DRIVER = b"""#include <windows.h>
#ifndef _M_X64
#error Windows x64 required
#endif
static_assert(sizeof(FILE_ID_INFO) == 24);
int q02_synthetic_pair_r1(const wchar_t*) noexcept;
int main() {
    const auto name=L"q02-owned-synthetic.bin";
    int rc=q02_synthetic_pair_r1(name);
    if(rc) return rc;
    if(GetFileAttributesW(name)!=INVALID_FILE_ATTRIBUTES ||
       GetLastError()!=ERROR_FILE_NOT_FOUND) return 17;
    return 0;
}
"""
BUILD = b"""@echo off
call "%DF_VSDEV%" -arch=x64 -host_arch=x64 -no_logo
if errorlevel 1 exit /b 20
cd /d "%~dp0" || exit /b 22
cl.exe /nologo /std:c++17 /W4 /WX /MD /Od /D_WIN32_WINNT=0x0A00 /Feq02.exe driver.cpp q02_fixture_pair_r2.cpp q02_synthetic_pair_r1.cpp /link /incremental:no /MACHINE:X64 OneCore.lib Kernel32.lib
if errorlevel 1 exit /b 21
exit /b 0
"""


def sources():
    files = {}
    for path, pin in SOURCES.items():
        raw = path.read_bytes().replace(b"\r\n", b"\n")
        if sha256(raw).hexdigest() != pin:
            raise ValueError("source_pin")
        files[path.name] = raw
    return files


def call(stage, cmd, cwd, env):
    p = subprocess.run(cmd, cwd=cwd, env=env, timeout=90,
                       capture_output=True, stdin=subprocess.DEVNULL)
    if p.returncode:
        # Preserve diagnostic codes, not host paths, process output or env.
        errors = re.findall(rb"\b(?:C|D|LNK|MSB)\d{4,5}\b", p.stdout + p.stderr)
        print(json.dumps(dict(stage=stage, exit_code=p.returncode,
                              codes=[c.decode() for c in errors[:12]], accepted=False)))
        raise SystemExit(1)
    return p.stdout


def run():
    if (sys.platform != "win32" or sys.argv[1:] or sys.maxsize != 2**63-1
            or os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("RUNNER_ARCH") != "X64"):
        raise ValueError("expected GitHub-hosted Windows x64, no arguments")
    files = sources()
    root = Path(os.environ["RUNNER_TEMP"])
    if not root.is_absolute() or not root.is_dir() or not re.fullmatch(r"[A-Za-z]:", root.drive):
        raise ValueError("runner_scratch")
    for path in (root, *root.parents):
        if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("redirected_scratch")
    locator = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    cmd = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
    with tempfile.TemporaryDirectory(prefix="df-q02-", dir=root) as tmp:
        d = Path(tmp)
        env = os.environ.copy()
        for key in ("CL", "_CL_", "LINK", "_LINK_"):
            env.pop(key, None)
        env.update(TEMP=tmp, TMP=tmp, VSCMD_SKIP_SENDTELEMETRY="1", VSCMD_START_DIR=tmp)
        vs = call("vswhere", [locator, "-latest", "-products", "*", "-requires",
                  "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property",
                  "installationPath", "-utf8"], d, env).decode("utf-8-sig").strip()
        dev = Path(vs) / "Common7/Tools/VsDevCmd.bat"
        if not dev.is_absolute() or not dev.is_file():
            raise ValueError("x64_build_tools_missing")
        env["DF_VSDEV"] = str(dev)
        for name, raw in files.items():
            (d / name).write_bytes(raw)
        (d / "driver.cpp").write_bytes(DRIVER)
        (d / "build.cmd").write_bytes(BUILD.replace(b"\n", b"\r\n"))
        call("compile_link", [cmd, "/d", "/c", "build.cmd"], d, env)
        image = d / "q02.exe"
        image_pin = sha256(image.read_bytes()).hexdigest()
        call("owned_metadata_fixture", [image], d, env)
    print(json.dumps(dict(scope="Q02_SYNTHETIC_WINDOWS_METADATA_ONLY", accepted=False,
                          etw_started=False, original_host=False, same_object=True,
                          same_handle_rejected=True, wrong_id_rejected=True,
                          file_removed=True, image_sha256=image_pin,
                          source_sha256={p.name: v for p,v in SOURCES.items()})))


if __name__ == "__main__":
    try:
        run()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps(dict(scope="Q02_SYNTHETIC_WINDOWS_METADATA_ONLY",
                              error=type(exc).__name__, accepted=False,
                              reason=str(exc) if type(exc) is ValueError else None)))
        raise SystemExit(1)
