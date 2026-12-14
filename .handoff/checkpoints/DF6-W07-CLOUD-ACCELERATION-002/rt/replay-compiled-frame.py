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
LIFECYCLE_PINS = {'test-passive-lifecycle.cxx': '6c3bcf65bbde9dd25467eff800d85b70d56cad6ebca81ec6c222d113907f0482', 'terminal-lifecycle-win.h': '11129c7e494b394a2ab4c3d76f03bb34483d7f5d721c69e9578a478d59678280'}
TAIL_PINS = {'callback-tail-win.h': '29a88f9eff05a94777180321d7546931f3498fb0d028197fcc6f67be524f1002', 'test-passive-tail.cxx': '682164fca04b66aaaa134aab73aa6a09b38fdf46ba480c70f03a489c7283844a'}
OWNER_PINS = {'owned-listener-win.h': '459efad9553293c9bef5c48bd91fac9affe707e5d34073eaea7c7d2e820ff5e8', 'test-passive-owner.cxx': 'af1b6a3bfaa60888c35bbf9a836363c4831c8b1e39748204f9d08472f0209b5b', 'tail-endpoint.py': '877e145699cab88d5eec409de5ac61bde721cadda1af78d0b562fbb399588310'}
OWNER_TEST = HERE / "test-passive-owner.cxx"
TAIL_TEST = HERE / "test-passive-tail.cxx"
LIFECYCLE_TEST = HERE / "test-passive-lifecycle.cxx"
PASSIVE_CALLBACKS = HERE.parents[1] / "DF6-W07-CONTROLLED-PROGRESS-008" / "q03_rt_passive_008.cpp"
WORKER_PINS = {'test-passive-worker.cxx': '42abd94c604b0471b371a5ef51ac5254292d3c2b5b2786d3ecdd7ce39ab8cbf3', 'joined-passive-export.h': '4d7969fbe8e2755ec3084e4e77281d7814f45bc47b9c1ea48959576e6bc42004', 'q03_rt_passive_008.cpp': '685565cd76e95d2509099f463b5fc22901814aa2aba6821deccea60a4df9cecd'}
TEST = HERE / "test-passive-snapshot.cjs"
FRAME = "42f8f56e3ed5d8638835741343f5ece616207d0983ba788b4f64408d89befe9a"


def verify_inputs(worker=False, lifecycle=False, tail=False, owner=False):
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
        if tail or lifecycle:
            for name, digest in LIFECYCLE_PINS.items():
                checked(HERE / name, digest)
            if tail:
                for name, digest in TAIL_PINS.items():
                    checked(HERE / name, digest)
                if owner:
                    for name, digest in OWNER_PINS.items():
                        checked(HERE / name, digest)
                    return OWNER_PINS[OWNER_TEST.name]
                return TAIL_PINS[TAIL_TEST.name]
            return LIFECYCLE_PINS[LIFECYCLE_TEST.name]
        return WORKER_PINS[WORKER_TEST.name]
    return pins[SOURCE.name]


def main(report):
    win = sys.platform == "win32"
    lifecycle = win and sys.argv[1:] == ["--lifecycle-fixture"]
    supervised = win and sys.argv[1:] == ["--supervised-owner"]
    owner = supervised or (win and sys.argv[1:] == ["--owner-fixture"])
    tail = owner or (win and sys.argv[1:] == ["--tail-fixture"])
    worker = tail or lifecycle or (win and sys.argv[1:] == ["--worker-fixture"])
    if not ((win and (not sys.argv[1:] or worker)) or
            (sys.platform == "linux" and sys.argv[1:] == ["--linux-fixtures"])):
        raise ValueError("platform or arguments")
    if win and os.environ.get("VSCMD_ARG_TGT_ARCH", "").lower() != "x64":
        raise ValueError("use the x64 MSVC developer command prompt")
    report["stage"] = "inputs"
    report["source_lf_sha256"] = verify_inputs(worker, lifecycle, tail, owner)
    compiler = shutil.which("cl.exe" if win else "g++")
    node = shutil.which("node.exe" if win else "node")
    if not compiler or not node:
        raise ValueError("compiler or Node unavailable")
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("NODE_")
           and k.upper() not in {"CL", "_CL_", "LINK", "_LINK_"}}
    with tempfile.TemporaryDirectory(prefix="df-rt-") as tmp:
        if supervised:
            resolved = Path(tmp).resolve(strict=True)
            if not resolved.samefile(tmp):
                raise ValueError("RT scratch identity mismatch")
            tmp = str(resolved)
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
        inputs = [OWNER_TEST if owner else TAIL_TEST if tail else LIFECYCLE_TEST if lifecycle else WORKER_TEST, PASSIVE_CALLBACKS] if worker else [SOURCE]
        run("compile", [compiler, *flags, *map(str, inputs)])
        report["binary_sha256"] = sha256(exe.read_bytes()).hexdigest()
        if supervised:
            # Exercise the same split as the service host: no writable scratch
            # or attempt logs required alongside the prebuilt frame.exe.
            with tempfile.TemporaryDirectory(prefix="df-rt-work-", dir=Path(tmp).parent) as work:
                env.update(TMP=work, TEMP=work, TMPDIR=work)
                status = json.loads(run("supervised-owner", [sys.executable, "-B", "-I", "-S",
                                        str(HERE/"tail-endpoint.py"), "--supervised-owner"],
                                        report["binary_sha256"].encode("ascii")))
                if any(Path(work).iterdir()):
                    raise ValueError("RT isolated scratch not released")
            if not (status["joined"] is True and status["accepted"] is False and
                    status["status"] == "HOLD" and len(status["cases"]) == 7):
                raise ValueError("unexpected RT service coordination result")
            report.update(stage="complete", status="passed_synthetic_only",
                          supervised_cases=7, root_coordination=status, worker_probe=True,
                          production_listener=False, installed_service=False,
                          natural_drain_proven=False, protected_observer=False)
            return
        # No shell pipelines, text decoding, strip(), or newline normalization.
        raw = (run("owner-endpoint", [sys.executable, "-B", "-I", "-S", str(HERE/"tail-endpoint.py")])
               if owner else run("export", [str(exe)]))
        report.update(frame_bytes=len(raw), frame_sha256=sha256(raw).hexdigest())
        if tail:
            expected = {"providerGuid":"12345678-1234-1234-1234-123456789abc",
                        "sessionGuid":"22345678-1234-1234-1234-123456789abc",
                        "generationU64":"18446744073709551615","eventId":1,"eventVersion":1,
                        "matchedEvents":"1","otherEvents":"1","bufferCallbacks":"1","overflow":False}
            if raw != json.dumps(expected,separators=(",",":")).encode("ascii"):
                raise ValueError("unexpected RT tail projection")
            # Reuse the actual Node decoder; do not count the legacy 50 cases
            # a second time for this direct roundtrip.
            node_check = """const a=require(process.argv[1]);const fs=require('node:fs');
const v=a.attachFrame({binding:null,actor:null,streamHandle:null,marker:null,state:null,sampledAt:null},fs.readFileSync(0,'utf8'));
if(!v||v.bufferCallbacks!=='1'||v.matchedEvents!=='1'||v.otherEvents!=='1'||v.overflow)process.exit(7);"""
            run("compare", [node,"-e",node_check,str(HERE/"passive-native-frame.cjs")],raw)
            result = {"crossLanguage":True,"scope":"synthetic","decision":"HOLD","qualified":False}
        else:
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
                  lifecycle_cases=13 if lifecycle else None, tail_cases=8 if tail and not owner else None,
                  owner_cases=9 if owner else None, isolated_pipe_listener=owner,
                  supervisor_cases=8 if owner else None, checked_status_readback=owner,
                  cooperative_fixture_cancel=owner, installed_service=False,
                  independent_fixture_readback=owner, production_listener=False,
                  callback_tail_fixture=tail,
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
            if out["stage"] == "supervised-owner":
                hint = re.fullmatch(rb"RT_FAIL (init|normal|early_cancel|late_cancel|early_eof|late_eof|stale|silent) "
                                    rb"(digest|scratch|start|BOUND|READY|final|exit|check)\r?\n", exc.stderr or b"")
                if hint:
                    out.update(mode=hint[1].decode("ascii"), supervisor_stage=hint[2].decode("ascii"))
            out.update(exit_code=exc.returncode, diagnostics_sha256=sha256(diagnostics).hexdigest(),
                       codes=sorted(set(re.findall(r"\b(?:C|D|LNK)[0-9]{4}\b",
                                                   diagnostics.decode("ascii", "ignore"))))[:12])
        if type(exc) is ValueError:
            out["reason"] = str(exc)
        print(json.dumps(out, sort_keys=True))
        sys.exit(1)
    print(json.dumps(out, sort_keys=True))
