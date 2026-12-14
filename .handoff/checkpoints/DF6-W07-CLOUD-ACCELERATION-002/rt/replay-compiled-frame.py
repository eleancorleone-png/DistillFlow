"""Compile the fixed synthetic RT probe and hand its exact stdout to Node."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "test-passive-export.cxx"
WORKER_TEST = HERE / "test-passive-worker.cxx"
LIFECYCLE_PINS = {'test-passive-lifecycle.cxx': '6c3bcf65bbde9dd25467eff800d85b70d56cad6ebca81ec6c222d113907f0482', 'terminal-lifecycle-win.h': '4175fc7fad7ebfd7913471e910cd70cf1cdb56be081af31070dc0d245b2a0333'}
LIFECYCLE_TEST = HERE / "test-passive-lifecycle.cxx"
PASSIVE_CALLBACKS = HERE.parents[1] / "DF6-W07-CONTROLLED-PROGRESS-008" / "q03_rt_passive_008.cpp"
WORKER_PINS = {'test-passive-worker.cxx': '42abd94c604b0471b371a5ef51ac5254292d3c2b5b2786d3ecdd7ce39ab8cbf3', 'joined-passive-export.h': '4d7969fbe8e2755ec3084e4e77281d7814f45bc47b9c1ea48959576e6bc42004', 'q03_rt_passive_008.cpp': '685565cd76e95d2509099f463b5fc22901814aa2aba6821deccea60a4df9cecd'}
TEST = HERE / "test-passive-snapshot.cjs"
FRAME = "42f8f56e3ed5d8638835741343f5ece616207d0983ba788b4f64408d89befe9a"


def verify_inputs(worker=False, lifecycle=False):
    # Reuse the R3 exporter receipt, not its earlier README or build verdict.
    def checked(path, expected):
        data = path.read_bytes().replace(b"\r\n", b"\n")
        if sha256(data).hexdigest() != expected:
            raise ValueError("RT input hash mismatch: " + path.name)
        return data

    receipt = checked(HERE / "native-frame-r3-receipt.json",
                      "064ad8e3f12f6b8a6122c1262ab04f58a30d5b0cc5bffe5189386a1562ac071f")
    pins = json.loads(receipt)["sha256"]
    for path in (SOURCE, HERE / "passive-native-frame.h", TEST, HERE / "passive-native-frame.cjs"):
        checked(path, pins[path.name])
    checked(HERE.parents[1] / "DF6-W07-CONTROLLED-PROGRESS-008" / "q03_rt_passive_008.h",
            "7bb592c05ccf2e3c11c5280b152a9d43440ae9c597f0cfc99cb30d71b7039a49")
    if worker:
        for path in (WORKER_TEST, HERE / "joined-passive-export.h", PASSIVE_CALLBACKS):
            checked(path, WORKER_PINS[path.name])
        if lifecycle:
            for name, digest in LIFECYCLE_PINS.items():
                checked(HERE / name, digest)
            return LIFECYCLE_PINS[LIFECYCLE_TEST.name]
        return WORKER_PINS[WORKER_TEST.name]
    return pins[SOURCE.name]


def main(report):
    win = sys.platform == "win32"
    lifecycle = win and sys.argv[1:] == ["--lifecycle-fixture"]
    worker = lifecycle or (win and sys.argv[1:] == ["--worker-fixture"])
    if not ((win and (not sys.argv[1:] or worker)) or
            (sys.platform == "linux" and sys.argv[1:] == ["--linux-fixtures"])):
        raise ValueError("platform or arguments")
    if win and os.environ.get("VSCMD_ARG_TGT_ARCH", "").lower() != "x64":
        raise ValueError("use the x64 MSVC developer command prompt")
    report["stage"] = "inputs"
    report["source_lf_sha256"] = verify_inputs(worker, lifecycle)
    compiler = shutil.which("cl.exe" if win else "g++")
    node = shutil.which("node.exe" if win else "node")
    if not compiler or not node:
        raise ValueError("compiler or Node unavailable")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("NODE_")
           and k.upper() not in {"CL", "_CL_", "LINK", "_LINK_"}}
    with tempfile.TemporaryDirectory(prefix="df-rt-") as tmp:
        exe = Path(tmp) / ("frame.exe" if win else "frame")
        if win:
            flags = ["/nologo", "/TP", "/std:c++17", "/EHsc", "/W4", "/WX",
                     "/utf-8", "/Feframe.exe"]
            if not worker:
                flags.append("/DNOMINMAX")
        else:
            flags = ["-std=c++17", "-Wall", "-Wextra", "-Werror", "-pedantic", "-o", "frame"]

        def run(stage, command, data=b""):
            report["stage"] = stage
            return subprocess.run(command, cwd=tmp, env=env, input=data,
                                  capture_output=True, check=True, timeout=90).stdout

        report["compiler"] = "msvc-x64" if win else "g++"
        inputs = [LIFECYCLE_TEST if lifecycle else WORKER_TEST, PASSIVE_CALLBACKS] if worker else [SOURCE]
        run("compile", [compiler, *flags, *map(str, inputs)])
        report["binary_sha256"] = sha256(exe.read_bytes()).hexdigest()
        # No shell pipelines, text decoding, strip(), or newline normalization.
        raw = run("export", [str(exe)])
        report.update(frame_bytes=len(raw), frame_sha256=sha256(raw).hexdigest())
        if len(raw) != 272 or report["frame_sha256"] != FRAME:
            raise ValueError("unexpected frame")
        result = json.loads(run("compare", [node, str(TEST), "--compiled-frame"], raw))
        if not (result["passed"] == 50 and result["crossLanguage"] is True
                and result["scope"] == "synthetic" and result["decision"] == "HOLD"
                and result["qualified"] is False and result["native"] == "not_run"):
            raise ValueError("unexpected RT verdict")
        report["stage"] = "cleanup"
    report.update(stage="complete", status="passed_synthetic_only",
                  windows_context_fixture=win, callback_worker_fixture=worker, terminal_lifecycle_fixture=lifecycle,
                  lifecycle_cases=13 if lifecycle else None,
                  natural_drain_proven=False, protected_observer=False, comparison=result)


if __name__ == "__main__":
    out = dict(platform=sys.platform, scope="synthetic_only", stage="platform",
               status="failed", acceptance=False, etw_started=False)
    try:
        main(out)
    except Exception as exc:
        out["error"] = type(exc).__name__
        if isinstance(exc, subprocess.CalledProcessError):
            diagnostics = (exc.stdout or b"") + (exc.stderr or b"")
            out.update(exit_code=exc.returncode, diagnostics_sha256=sha256(diagnostics).hexdigest(),
                       codes=sorted(set(re.findall(r"\b(?:C|D|LNK)[0-9]{4}\b",
                                                   diagnostics.decode("ascii", "ignore"))))[:12])
        if type(exc) is ValueError:
            out["reason"] = str(exc)
        print(json.dumps(out, sort_keys=True))
        sys.exit(1)
    print(json.dumps(out, sort_keys=True))
