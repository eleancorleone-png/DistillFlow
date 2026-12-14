"""Fixed synthetic fixtures only. No path, grant, capture, or credential arguments."""
from hashlib import sha256, sha1
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PINS = HERE / "sources.json"
FILE = "personal/w07-q03-file-greenfield-r1"
CP = ".handoff/checkpoints"
MT = ".handoff/model-tools"
Q01 = MT + "/q01-terminal-intake-r1"
Q02 = CP + "/DF6-W07-CONTROLLED-PROGRESS-002/C/Q02"
Q04 = CP + "/W07-Q04-TRANSPORT-AND-OUTER-R2-20261214/outer-r2"
RT = CP + "/DF6-W07-CLOUD-ACCELERATION-002/rt"
STAGE = "platform"


def group(root, names):
    return [root + "/" + name for name in names.split()]


# Fixed allowlist, never execute or stage files selected by a received manifest.
FILES = {
    "file": group(FILE, """
        replay_file_offline.py file-offline-replay.sha256.json
        Invoke-W07FileTerminalFixture.ps1 Get-W07SuccessorParkedAdmission.ps1
        Invoke-W07FileWithBrokerLease.ps1 Test-W07FileTerminalSettlement.ps1
        Test-W07FileWithBrokerLease.ps1 Shared-W07LaneLease.ps1 Test-W07SharedLaneLease.ps1
        file_authority_order.py test_file_authority_order.py test_file_authority_read_effect.py
        native_original_handoff.py test_native_original_handoff.py
        file_original_effect.py test_file_original_effect.py
        file_original_custody.py test_file_original_custody.py
    """) + group(CP, """
        DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1/Shared-CaptureSlot.ps1
        DF6-W07-BLOCKER-RESOLUTION-003/file_workflow_r1.py
        DF6-W07-BLOCKER-RESOLUTION-004/native_file_ports_r1.py
        DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1/owned_writer_handoff.py
        DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1/readback_handoff_r1.py
        DF6-W07-Q03-FILE-SPRINT-R1/custody/e2_custody_assembler_r1.py
    """),
    "dev": group(Q04, """
        admission_journal.py test_admission_journal.py test_cross_process.py
        test_reconcile_attempt.py reconcile_pair.py test_reconcile_pair.py
    """) + group(MT + "/q04-nc05-native-fixed-entry-r1", "nc05_consume.py test_nc05_consume.py")
    + group(Q01, "terminal_intake.py terminal_pair.py test_terminal_pair.py")
    + group(Q02, "q02_buffer_join.py stream_r1.py pair_join.py test_pair_join.py")
    + [MT + "/w07-offline-parallel-20261212-r1/q02/q02_intake.py"]
    + group(RT, "passive-snapshot.cjs test-passive-snapshot.cjs")
    + group(CP, """
        W07-Q03-EF-Single-Run-H1-20261212/readiness.cjs
        W07-Q03-RT-Ready-F2-20261212/ready.cjs
        W07-Q03-RT-Drain-R1-20261212/drain.cjs
        W07-Shared-ETW-Interlock-R1-20261212/interlock.cjs
        W07-Q03-RT-Joined-Shape-R1-20261212/join.cjs
        W07-Q03-RT-Terminal-Envelope-R1-20261212/terminal.cjs
        W07-Q03-RT-Composed-R1-20261212/compose.cjs
    """),
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def snapshot(stage=None):
    global STAGE
    result = {}
    for label, names in FILES.items():
        STAGE = "identity:" + label
        base = ROOT / label
        require((base / ".git").exists() and base.resolve() == base, "missing checkout")
        def git(*args):
            return sp.check_output(["git", "--no-replace-objects", "-C", str(base), *args],
                                   timeout=15, stderr=sp.PIPE)
        head, tree = git("rev-parse", "HEAD", "HEAD^{tree}").decode("ascii").splitlines()
        require(all(re.fullmatch("[0-9a-f]{40}", s) for s in (head, tree)), "invalid revision")
        digests = {}
        for name in names:
            STAGE = "input:" + label + "/" + name
            source = base / name
            require(source.resolve() == source and source.is_file(), "invalid path")
            raw = source.read_bytes().replace(b"\r\n", b"\n")
            # Read Git tree metadata, never request blobs from remote storage.
            blob = git("rev-parse", head + ":" + name).decode("ascii").strip()
            require(sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == blob,
                    "modified fixture")
            digests[name] = sha256(raw).hexdigest()
            if stage is not None:
                dest = stage / label / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw)
        result[label] = {"commit": head, "tree": tree, "sha256": digests}
    return result


TEST = """
import json,sys,unittest
suite=unittest.defaultTestLoader.loadTestsFromNames(sys.argv[1:])
if any(s.countTestCases()==0 for s in suite): raise SystemExit(2)
r=unittest.TextTestRunner().run(suite)
if not r.wasSuccessful() or r.skipped or r.expectedFailures: raise SystemExit(3)
print(json.dumps(dict(passed=r.testsRun)))
"""


def failure_summary(exc):
    # Never include child commands, local paths, tracebacks or free-form messages.
    stdout = exc.stdout or b""
    stderr = exc.stderr or b""
    text = stderr.decode("utf-8", "replace")
    hints = ("AssertionError", "FileNotFoundError", "PermissionError", "TimeoutExpired",
             "ModuleNotFoundError", "OperationalError", "CalledProcessError", "RuntimeError",
             "SyntaxError", "ImportError", "ValueError", "TypeError", "KeyError")
    names = re.findall(r"^(?:ERROR|FAIL): (test_[A-Za-z0-9_]{1,100})(?= |$)", text, re.M)
    return {"stdout_sha256": sha256(stdout).hexdigest(), "stderr_sha256": sha256(stderr).hexdigest(),
            "stderr_bytes": len(stderr), "stdout_bytes": len(stdout),
            "test_methods": sorted(set(names))[:20], "exception_hints": [n for n in hints if n in text]}


def main(report):
    global STAGE
    native = sys.platform == "win32"
    require((native and not sys.argv[1:]) or
            (sys.platform == "linux" and sys.argv[1:] == ["--linux-fixtures"]), "wrong platform mode")
    require(sys.version_info >= (3, 10) and sys.maxsize == 2**63-1 and
            sqlite3.sqlite_version_info >= (3, 37) and not sys.flags.optimize, "unsupported Python/SQLite")
    for exe in ("git", "node", "pwsh"):
        require(shutil.which(exe), "missing dependency: " + exe)
    STAGE = "manifest"
    pins = json.loads(PINS.read_text(encoding="utf-8"))
    py = [sys.executable, "-B", "-I", "-S"]
    local = [sys.executable, "-B", "-E", "-s", "-S", "-c", TEST]
    with tempfile.TemporaryDirectory(prefix="df2-") as tmp:
        root = Path(tmp)
        observed = snapshot(root)
        STAGE = "manifest"
        require(observed == pins, "source revision or digest mismatch")
        report["sources"] = {k: v["commit"] for k, v in observed.items()}
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith(("PYTHON", "NODE_"))}
        env.update(TMP=tmp, TEMP=tmp, TMPDIR=tmp, POWERSHELL_TELEMETRY_OPTOUT="1")
        def check(lane, cwd, cmd):
            global STAGE
            STAGE = lane
            child = sp.run(cmd, cwd=cwd, env=env, capture_output=True, timeout=240, check=True)
            value = json.loads(child.stdout.decode("utf-8-sig"))
            if lane == "FILE":
                require(value["platform"] == sys.platform and value["scope"] == "synthetic_only"
                        and value["acceptance"] is False, "FILE verdict")
                n = value["unittest"]["passed"]
                shared = value["shared"]
                require(shared["fixture_only"] is True and shared["unresolved_held_preserved"] is True
                        and all(shared[k] is False for k in ("etw_started", "real_slot_touched", "acceptance"))
                        and (shared["lanes"], shared["cross_process_busy"], shared["wrong_lane"],
                             shared["stale_scope"], shared["synthetic_settlements"]) == (3, 9, 6, 9, 2),
                        "shared fixture verdict")
                report["file_detail"] = value
            else:
                n = value["passed"]
                if lane == "RT":
                    require(value["qualified"] is False and value["scope"] == "synthetic"
                            and value["decision"] == "HOLD" and value["native"] == "not_run", "RT verdict")
                if lane in ("Q01", "Q02"):
                    require(value["synthetic"] is True and value["accepted"] is False and
                            value["status"] == {"Q01":"HOLD_NO_LINK", "Q02":"HOLD_NOT_ARMABLE"}[lane],
                            "unexpected lane verdict")
            require(type(n) is int and n > 0, "empty suite")
            report["passed"][lane] = n
        dev = root / "dev"
        file = root / "file" / FILE
        check("FILE", file, py + ["replay_file_offline.py"] + sys.argv[1:])
        check("Q04", dev/Q04, local + ["test_admission_journal", "test_cross_process",
                                      "test_reconcile_attempt", "test_reconcile_pair"])
        check("Q01", dev, py + [Q01 + "/test_terminal_pair.py"])
        check("Q02", dev, py + [Q02 + "/test_pair_join.py"])
        check("RT", dev, ["node", RT + "/test-passive-snapshot.cjs"])
        STAGE = "cleanup"
    report["status"] = "passed_synthetic_only"


if __name__ == "__main__":
    out = {"scope":"synthetic_only", "platform":sys.platform, "acceptance":False,
           "status":"failed", "passed":{}}
    try:
        main(out)
    except Exception as exc:
        out.update(failed_stage=STAGE, error=type(exc).__name__)
        if isinstance(exc, (sp.CalledProcessError, sp.TimeoutExpired)):
            out["diagnostics"] = failure_summary(exc)
        if isinstance(exc, sp.CalledProcessError):
            out["exit_code"] = exc.returncode
        if type(exc) is ValueError:
            out["reason"] = str(exc)
        print(json.dumps(out, sort_keys=True))
        sys.exit(1)
    print(json.dumps(out, sort_keys=True))
