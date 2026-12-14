"""Offline-only FILE regression runner. No original, writer, route or grant inputs."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
LANE = Path("personal/w07-q03-file-greenfield-r1")
PINS = HERE / "file-offline-replay.sha256.json"
SHARED = Path(".handoff/checkpoints/DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1/Shared-CaptureSlot.ps1")
CHECKPOINTS = Path(".handoff/checkpoints")
FILES = [SHARED, *(CHECKPOINTS / name for name in (
    "DF6-W07-BLOCKER-RESOLUTION-003/file_workflow_r1.py",
    "DF6-W07-BLOCKER-RESOLUTION-004/native_file_ports_r1.py",
    "DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1/owned_writer_handoff.py",
    "DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1/readback_handoff_r1.py",
    "DF6-W07-Q03-FILE-SPRINT-R1/custody/e2_custody_assembler_r1.py",
)), *(LANE / name for name in (
    "Shared-W07LaneLease.ps1", "Test-W07SharedLaneLease.ps1",
    "file_original_custody.py", "test_file_original_custody.py",
    "Invoke-W07FileTerminalFixture.ps1", "Get-W07SuccessorParkedAdmission.ps1",
    "Invoke-W07FileWithBrokerLease.ps1", "Test-W07FileTerminalSettlement.ps1",
    "Test-W07FileWithBrokerLease.ps1", "file_authority_order.py",
    "test_file_authority_order.py", "test_file_authority_read_effect.py",
    "native_original_handoff.py", "test_native_original_handoff.py",
    "file_original_effect.py", "test_file_original_effect.py",
))]


def inputs():
    # Hash and run exactly the same bytes, accepting Windows Git CRLF checkouts.
    return {p.as_posix(): (HERE.parents[1] / p).read_bytes().replace(b"\r\n", b"\n")
            for p in FILES}


def digest(data):
    return {key: hashlib.sha256(value).hexdigest() for key, value in data.items()}


def run():
    native = sys.platform == "win32"
    if (native and sys.argv[1:]) or (not native and
            (sys.platform != "linux" or sys.argv[1:] != ["--linux-fixtures"])):
        raise RuntimeError("Windows: no options. Linux only: --linux-fixtures.")
    if sys.version_info < (3, 10) or sys.maxsize < 2**63 - 1 or sys.flags.optimize:
        raise RuntimeError("Use 64-bit Python 3.10+ with assertions enabled.")
    if native and platform.machine().upper() not in {"AMD64", "X86_64"}:
        raise RuntimeError("Expected Windows x64.")
    if native and not re.fullmatch(r"[A-Za-z]:\\[A-Za-z0-9_. -]+(?:\\[A-Za-z0-9_. -]+)*",
                                   tempfile.gettempdir()):
        raise RuntimeError("Use an approved, non-redirected ASCII local TEMP directory for R1.")
    shell = shutil.which("pwsh")
    if not shell:
        raise RuntimeError("PowerShell 7.3+ required on PATH.")
    shell = str(Path(shell).resolve())
    data = inputs()
    expected = json.loads(PINS.read_text(encoding="utf-8"))
    if digest(data) != expected:
        raise RuntimeError("Offline fixture digest mismatch. Restore the pinned checkout.")
    result = {"scope": "synthetic_only", "platform": sys.platform,
              "python": platform.python_version(), "acceptance": False,
              "manifest_sha256": hashlib.sha256(PINS.read_bytes().replace(b"\r\n", b"\n")).hexdigest()}
    with tempfile.TemporaryDirectory(prefix="DF-W07-Offline-") as d:
        scratch = Path(d)
        for name, raw in data.items():
            target = scratch / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        env = os.environ.copy()
        env.update(TMP=d, TEMP=d, TMPDIR=d, POWERSHELL_TELEMETRY_OPTOUT="1",
                   DF_W07_FIXTURE_PYTHON=sys.executable)
        for name in list(env):
            if name.upper().startswith("PYTHON"):
                del env[name]

        def call(*args):
            p = subprocess.run(args, cwd=scratch / LANE, env=env, stdout=subprocess.PIPE,
                               check=True, timeout=90, text=True, encoding="utf-8-sig")
            return json.loads(p.stdout)

        pwsh = [shell, "-NoLogo", "-NoProfile", "-NonInteractive"]
        result["pwsh"] = call(*pwsh, "-Command",
            "if ($PSVersionTable.PSVersion -lt [version]'7.3' -or "
            "[Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture.ToString() -ne 'X64') "
            "{exit 1}; $PSVersionTable.PSVersion.ToString() | ConvertTo-Json -Compress")
        py = [sys.executable, "-B", "-E", "-s", "-S"]
        result["unittest"] = call(*py, "-c", """
import json, unittest
suite = unittest.defaultTestLoader.loadTestsFromNames([
    'test_file_authority_order', 'test_file_authority_read_effect', 'test_file_original_effect',
    'test_file_original_custody'])
if any(t.countTestCases() == 0 for t in suite): raise SystemExit(1)
r = unittest.TextTestRunner(verbosity=1).run(suite)
if not r.wasSuccessful() or r.skipped or r.expectedFailures: raise SystemExit(1)
print(json.dumps({'passed': r.testsRun}))
""")
        fixture = pwsh + ["-File", "./Invoke-W07FileTerminalFixture.ps1"]
        shared = pwsh + ["-File", "./Test-W07SharedLaneLease.ps1"]
        if not native:
            fixture.append("-PortableFixture")
            shared.append("-PortableFixture")
        for label, args, required, denied in [
            ("terminal", fixture, ["fixture_only", "r3_e2_bound", "unready_endpoint_prevented_reservation",
             "missing_terminal_preserved_held", "wrong_attempt_preserved_held",
             "verifier_denial_preserved_held", "matching_fixture_appended_settled",
             "immutable_scope_checked_at_three_ports", "lease_drift_refused_before_read",
             "verifier_drift_preserved_held"], ["production_terminal_bound", "actual_etl_read"]),
            ("shared", shared, ["fixture_only", "unresolved_held_preserved"],
             ["real_slot_touched", "acceptance"]),
            ("outer", fixture + ["-OuterLeaseFixture"], ["scoped_fixture_only",
             "unverified_grant_did_not_mutate", "single_borrowed_writer_call", "repeat_rejected",
             "held_preserved", "busy_before_endpoint"], ["production_writer_invoked", "real_slot_touched"]),
            *([("ordinary_handoff", py + ["test_native_original_handoff.py"],
                ["same_object", "fresh_cursor", "read_only", "digest_matches",
                 "different_same_content_object_rejected", "producer_cursor_unchanged",
                 "same_process_rejected", "ordinary_file_only"], ["observer_enrolled"])] if native else []),
        ]:
            value = call(*args)
            if (any(value[k] is not True for k in required) or
                    any(value[k] is not False for k in denied + ["etw_started"])):
                raise RuntimeError("Unexpected fixture verdict: " + label)
            result[label] = value
        if not native:
            result["ordinary_handoff"] = {"status": "not_run_windows_only"}
        matrix = result["shared"]
        if (matrix["lanes"], matrix["cross_process_busy"], matrix["wrong_lane"],
                matrix["stale_scope"], matrix["synthetic_settlements"]) != (3, 9, 6, 9, 2):
            raise RuntimeError("Incomplete cross-process lane matrix")
        if (matrix["retained_lane_matches"], matrix["retained_lane_holds"]) != (2, 26):
            raise RuntimeError("Incomplete retained-lane terminal matrix")
        outer = result["outer"]
        if (outer["parked_reads"], outer["blocked_contenders"],
                outer["invalid_bindings_refused"], outer["wrong_pins_refused"]) != (3, 6, 3, 3):
            raise RuntimeError("Incomplete interlock fixture")
        terminal = result["terminal"]
        if terminal["r3_e2_holds"] != 3:
            raise RuntimeError("Incomplete FILE assembly-to-R1 controls")
        if (terminal["r3_vetoes"], terminal["r3_cross_lane_holds"],
                terminal["r3_observations_not_terminal"]) != (18, 54, 3):
            raise RuntimeError("Incomplete R3 borrower outcome matrix")
        if (terminal["malformed_pins_preserved_held"], terminal["verifier_evidence_drift_held"]) != (5, 3):
            raise RuntimeError("Incomplete terminal fixture")
    # Emit only after all children and disposable-directory cleanup succeeded.
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    run()
