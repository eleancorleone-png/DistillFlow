"""Hosted x64 Windows only; Q02 R1 lifecycle, R2 metadata and R3 short read.

No parameters, original evidence, provider, trace, elevation request or service.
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
        "1b462d7ac89b1e944930f04fa49da295d65c2ca1da36d26a8d6721fed2e20b2b",
}
DRIVER = b"""#include <windows.h>
#ifndef _M_X64
#error Windows x64 required
#endif
static_assert(sizeof(FILE_ID_INFO) == 24);
int q02_synthetic_range_r3(const wchar_t*, unsigned char (&)[8192]) noexcept;
int main() {
    const auto name=L"q02-owned-synthetic.bin";
    unsigned char output[8192]{};
    int rc=q02_synthetic_range_r3(name,output);
    if(rc) return rc;
    if(GetFileAttributesW(name)!=INVALID_FILE_ATTRIBUTES ||
       GetLastError()!=ERROR_FILE_NOT_FOUND) return 17;
    HANDLE channel=GetStdHandle(STD_OUTPUT_HANDLE);
    DWORD sent=0;
    if(GetFileType(channel)!=FILE_TYPE_PIPE||
       !WriteFile(channel,output,1024,&sent,nullptr)||sent!=1024) return 34;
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


# Exact FIXTURE, need and bind_range subset of q02-range-adapter-r1/range_adapter.py
# at 5bfeeab32aaeb9bc3cc8ec16f0706c16b236052f (source SHA-256
# 879a66e7e4d256c9a166d3b657510fce2c278ff5baf7866cf433cadd7dc6cf94).
# This new invocation does not reconstruct any prior attempt, marker or ETL.
FIXTURE=bytes((i*13+(i>>8))&255 for i in range(4096))

def need(ok,why):
    if not ok: raise ValueError(why)

def bind_range(source,returned_data,offset,requested,returned,digest):
    """All offsets are byte offsets; result interval is half open and diagnostic."""
    need(type(source) is bytes and source==FIXTURE,"fixture")
    need(all(type(x) is int for x in (offset,requested,returned)) and
         (offset,requested,returned)==(3072,8192,1024),"shape")
    end=offset+returned
    need(returned<requested and end==len(source),"not_short_eof")
    need(type(returned_data) is bytes and len(returned_data)==returned and
         source[offset:end]==returned_data,"read_range")
    need(type(digest) is bytes and sha256(returned_data).digest()==digest,"digest")
    return dict(returned_interval=[offset,end],observed_bytes=returned,
                unreturned_requested_bytes=requested-returned,returned_sha256=digest.hex())

def check_pipe(data):
    # The native call already checks the actual start, returned count and
    # shared final cursor; only the returned bytes cross the private pipe.
    expected = bytes.fromhex("038943d86a76c5d1eb5c21082cba5b650913b270560565a5900c6673ddaea068")
    return bind_range(FIXTURE, data, 3072, 8192, len(data), expected)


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
        data = call("owned_range_fixture", [image], d, env)
        observation = check_pipe(data)
        # Real bytes from this one disposable ReadFile; *not* real event data.
        sys.path.insert(0, str(HERE.parents[1] / "DF6-W07-CONTROLLED-PROGRESS-002/C/Q02"))
        from test_source_join import verify_pipe_projection
        from test_buffer_stream import verify_stream_projection
        from test_etl_container import verify_container_projection
        from test_signed_source import verify_signed_projection
        from test_process_lifetime import verify_process_projection
        joined = verify_pipe_projection(data)
        streamed = verify_stream_projection(data)
        plain = verify_container_projection(data, False)
        xpress = verify_container_projection(data, True)
        signed = verify_signed_projection(data)
        process = verify_process_projection(data, check_xpress=True)
        if signed["signature_backend"] != "CNG" or process["signature_backend"] != "CNG":
            raise ValueError("native_source_verification")
        if any(x[k] != v for x in (joined, streamed, plain, xpress, signed, process) for k, v in observation.items()):
            raise ValueError("returned_data_mismatch")
        if (plain["stream"], plain["event_stream"]) != (xpress["stream"], xpress["event_stream"]):
            raise ValueError("projection_difference")
    print(json.dumps(dict(scope="Q02_SYNTHETIC_WINDOWS_METADATA_AND_SHORT_READ", accepted=False,
                          etw_started=False, original_host=False, same_object=True,
                          same_handle_rejected=True, wrong_id_rejected=True,
                          file_removed=True, image_sha256=image_pin,
                          short_read=observation, source_join=joined, buffer_stream=streamed,
                          etl_projection=plain, xpress_projection=xpress,
                          signed_source=signed, process_lifetime=process,
                          read_calls=1, shared_cursor_at_eof=True,
                          gate="HOLD_SOURCE_SCOPE", qualified=False, kernel_capture=False,
                          source_sha256={p.name: v for p,v in SOURCES.items()})))


if __name__ == "__main__":
    try:
        run()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(json.dumps(dict(scope="Q02_SYNTHETIC_WINDOWS_METADATA_AND_SHORT_READ",
                              error=type(exc).__name__, accepted=False)))
        raise SystemExit(1)
