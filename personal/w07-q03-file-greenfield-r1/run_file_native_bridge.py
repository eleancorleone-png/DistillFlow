"""Only build the disabled R3 call site. Run a separate ordinary-file ABI fixture."""
import ctypes as c
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CP = HERE.parents[1] / ".handoff" / "checkpoints"
SOURCE = CP / "DF6-W07-Q03-FILE-WRITER-DIAGNOSTIC-R3" / "q03_file_seq_writer_r3.cpp"
BASE = "f781c13b83684e5725af9d6dc647ec7ed62aa4440b63539f9540db1940d5257e"
LIB = "ordinary.dll" if os.name == "nt" else "ordinary.so"


def probe():
    # Child process ensures the test-only DLL unloads before directory cleanup.
    sys.path.insert(0, str(HERE))
    from test_file_original_custody import OriginalCustody, Hold, p, patch, nullcontext
    from file_original_custody import RetainedStop, HeldOriginal
    from file_r3_bridge import ControllerTransfer, Sink
    from test_file_terminal_r1 import TerminalTest, Ports, Cut, Role
    from dataclasses import replace

    lib = c.CDLL(str(Path.cwd() / LIB))
    invoke = lib.df_r3_fixture
    invoke.restype = c.c_int
    invoke.argtypes = [Sink, c.c_size_t, c.c_void_p, c.c_uint32]
    case = OriginalCustody()
    try:
        case.setUp()
        enrolled = case.enrollment()
        original = case.ref.original
        expected = HeldOriginal(original.volume, original.file_id, original.size, original.digest)
        # Derived from the independent FIXTURE inputs only, not from the DLL.
        recorded = RetainedStop(enrolled, case.query, case.stopped, case.header).returned_pin()

        def call(port, variant):
            with case.holder_port():
                return invoke(port.sink, case.anchor(), c.create_string_buffer(original.digest), variant)

        denials = 0
        for variant, kind in [(1, "identity"), (2, "mixed_rt"), (3, "session"),
                              (4, "stop_error"), (5, "unconfirmed_close"), (6, "bad_exit"),
                              (0, "refusal"), (0, "exception"), (0, "nested"),
                              (0, "missing_enrollment"), (0, "early_take")]:
            calls = []

            def dry(h, note, held):
                calls.append(1)
                if kind == "exception":
                    raise OSError("fixture")
                if kind == "nested":
                    port.sink(4, 0, None, 0)
                if kind == "early_take":
                    with case.assertRaises(Hold):
                        port.take_closed_once(0, original)
                return kind != "refusal"

            port = ControllerTransfer(lambda: None if kind == "missing_enrollment" else enrolled, dry)
            rc = call(port, variant)
            case.assertNotEqual(rc, 0, kind)
            case.assertEqual(len(calls), int(kind not in {
                "identity", "mixed_rt", "session", "stop_error", "missing_enrollment"}), kind)
            with case.assertRaises(Hold):
                port.take_closed_once(rc, original)
            denials += 1

        # Matching native closure alone must not override an independently
        # mismatched terminal content pin.
        port = ControllerTransfer(lambda: enrolled, lambda *_: True)
        case.assertEqual(call(port, 0), 0)
        with case.assertRaises(Hold):
            port.take_closed_once(0, replace(original, digest=p(44)))
        with case.assertRaises(Hold):
            port.take_closed_once(0, original)
        denials += 1

        assembly_reader = case.held_reader()
        values = []
        lent = []

        def deliver(h, note, held):
            case.assertEqual(held, expected)
            case.assertEqual(note.returned_pin(), recorded)
            case.assertEqual(note.header, case.header)  # both native pointers scrubbed
            case.assertNotEqual(h, case.anchor())
            if os.name == "nt":
                import native_original_handoff as native
                lend = native.lend_original_readonly

                def from_borrowed(_test_parent, process, expected_id):
                    # Use the actual metadata-only anchor still live in C++.
                    transferred = lend(h, process, expected_id)
                    lent.append(True)
                    return transferred

                route = patch.object(native, "lend_original_readonly", from_borrowed)
            else:
                route = nullcontext()  # POSIX child descriptor is not a Windows loan.
            with route:
                values.append(case.transact(separate_receiver=True))
            return True

        port = ControllerTransfer(case.enrollment, deliver)
        rc = call(port, 0)
        case.assertEqual(rc, 0)
        case.assertEqual(len(values), 1)
        case.assertEqual(len(lent), int(os.name == "nt"))
        retained = port.take_closed_once(rc, original)
        with case.assertRaises(Hold):
            port.take_closed_once(rc, original)
        result = case.assemble(assembly_reader, values[0], admitted=enrolled, retained=retained,
                               holder_pin=recorded)
        case.assertEqual(result.bundle, case.expected_bundle)
        case.assertTrue(assembly_reader.closed)
        # Reuse the isolated test ports; never load a real signer, verifier
        # install, enrollment or proof source. R1 still refuses settlement.
        verifier = TerminalTest()
        verifier.cut = Cut(p(50), p(51), Role(p(52), p(53), p(54), p(55)),
                           Role(p(56), p(57), p(58), p(59)))
        verifier.ports = Ports(result, verifier.cut)
        envelope = verifier.make().verify_once(result)
        case.assertEqual(verifier.ports.log, ["current", "terminal", "readback", "current"])
        verifier.ports.log.clear()
        case.assertIs(verifier.make().confirm_once(result, envelope), True)
        case.assertEqual(verifier.ports.log, ["current", "terminal", "readback", "current"])
    finally:
        if not case.doCleanups():
            raise RuntimeError("ordinary-file cleanup failed")
    print(json.dumps({"evidence": envelope, "denials": denials, "lent": bool(lent)}))


# The real R1 code holds a disposable synthetic journal over native execution.
# The terminal verifier MUST REFUSE even a well-formed local bundle.
R1 = r"""
param([string]$LaneRoot,[string]$Interpreter)
$ErrorActionPreference='Stop'
. (Join-Path $LaneRoot '../../.handoff/checkpoints/DF6-W07-SHARED-CAPTURE-SLOT-NATIVE-R1/Shared-CaptureSlot.ps1')
. (Join-Path $LaneRoot 'Invoke-W07FileWithBrokerLease.ps1')
$labels=[ordered]@{lane='Q03_FILE';anchor='1'*32;boot='2'*32;attempt='3'*32;
 history='A'*64;route_digest='A'*64;candidate_ticket='A'*64;image_digest='A'*64;coordination_window='A'*64}
$slot=Join-Path $PSScriptRoot 'w07-etw.slot'
$fs=[IO.FileStream]::new($slot,[IO.FileMode]::CreateNew,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
try{
 Add-W07SlotJournalLine $fs ('DF-W07-LOCAL-SLOT-V1 '+$labels.anchor)
 Add-W07SlotJournalLine $fs ('HELD Q03_FILE '+$labels.boot+' '+$labels.attempt)
 $lease=[pscustomobject]@{lane='Q03_FILE';stream=$fs;anchor_id=$labels.anchor;boot_binding=$labels.boot;attempt=$labels.attempt;settled=$false}
 $check=@{verified=0;ran=0}
 $ports=@{
  Lease=$lease;Scope=$labels.AsReadOnly();AnchorPath=$slot;ExpectedStream=$fs
  InvokeBorrower={
   $check.ran++
   $out=@(& $Interpreter -B -I -S -c 'import runpy,sys;runpy.run_path(sys.argv[1],run_name="__ordinary_probe__")' (Join-Path $LaneRoot 'run_file_native_bridge.py'))
   if($LASTEXITCODE -ne 0 -or $out.Count -ne 1){throw 'ABI_FIXTURE_FAILED'}
   $check.data=$out[0]|ConvertFrom-Json -AsHashtable
   # Synthetic wrapper shape only. No writer binary runs.
   '{"status":"CAPTURE_EXIT_ZERO_EVIDENCE_PENDING","sibling_write_event_count":1,"native_started":true,"native_exit":0,"etl_write_events":null,"process_corroborated_write_events":null,"writer_attribution":"UNVERIFIED","audit_restored":true,"sacl_restored":true,"qualification":false}'
  }
  ReadIndependentTerminal={ $check.data.evidence }
  VerifyProtectedSameRunTerminal={ $check.verified++; $false }
 }
 try{Invoke-W07RetainedLane @ports;throw 'UNEXPECTED_SETTLEMENT'}
 catch{if($_.Exception.Message -cne 'TERMINAL_UNVERIFIED'){throw}}
 $remaining=Read-W07SlotJournal $fs $labels.anchor
 if($check.verified -ne 1 -or $check.ran -ne 1 -or $lease.settled -or
    $remaining.active.attempt -cne $labels.attempt){throw 'HOLD_NOT_RETAINED'}
 @{r1_held=$true;denials=$check.data.denials;lent=$check.data.lent}|ConvertTo-Json -Compress
}finally{$fs.Dispose()}
"""


def build(work):
    raw = SOURCE.read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != BASE:
        raise RuntimeError("historical source mismatch")
    candidate = work / SOURCE.name
    candidate.write_bytes(raw)
    diff = (HERE / "r3-held-callsite.patch").read_bytes().replace(b"\r\n", b"\n")
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--unidiff-zero", "--whitespace=error-all", "-"],
                   input=diff, cwd=work, check=True, timeout=10)
    changed = hashlib.sha256(candidate.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if changed != "bae9170188cf3847d1ee385055b3dfea9e2a9a2848db91d6fc96b2e1cf74d02f":
        raise RuntimeError("staged source mismatch")
    code = candidate.read_text()
    if not (code.count("int wmain(int,wchar_t**) { return 29; }") == 1
            and code.index("retained.before(") < code.index("const ULONG stopped=ControlTraceW(")
            < code.index("retained.after(") < code.index("const bool fileClosed=etl.close()")
            < code.index("retained.confirm_closed(")):
        raise RuntimeError("wrong candidate call site order")
    fixture = HERE / "file_r3_bridge_fixture.cpp"

    def compile_one(args):
        p = subprocess.run(args, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
        if p.returncode:
            sys.stderr.buffer.write(p.stdout[-5000:])
            raise RuntimeError("native build failed")

    if os.name == "nt":
        flags = ["cl.exe", "/nologo", "/std:c++17", "/EHsc", "/MD", "/W4"]
        # NEVER launch the diagnostic. Keep its disabled call site in the image.
        compile_one(flags + ["/I"+str(HERE), "/I"+str(SOURCE.parent), str(candidate),
                             "/Fe:build-only.exe", "advapi32.lib", "bcrypt.lib", "ole32.lib",
                             "/link", "/INCREMENTAL:NO", "/OPT:NOREF"])
        if not (work / "build-only.exe").is_file():
            raise RuntimeError("diagnostic not linked")
        compile_one(flags + ["/WX", "/LD", str(fixture), "/link", "/OUT:"+LIB])
    else:
        compile_one(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-fPIC",
                     "-shared", str(fixture), "-o", LIB])
    return changed


def main():
    if sys.argv[1:] or c.sizeof(c.c_void_p) != 8 or sys.platform not in ("linux", "win32"):
        raise SystemExit("fixed isolated x64 test only")
    with tempfile.TemporaryDirectory(prefix="df8-bridge-") as tmp:
        work = Path(tmp)
        changed = build(work)
        runner = work / "held.ps1"
        runner.write_text(R1, encoding="ascii")
        result = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(runner),
                                 str(HERE), sys.executable], cwd=work, stdout=subprocess.PIPE,
                                check=True, timeout=90, encoding="utf-8-sig")
        report = json.loads(result.stdout)
        if (report["r1_held"] is not True or report["denials"] != 12
                or report["lent"] is not (os.name == "nt")):
            raise RuntimeError("fixture did not traverse required path")
    report.update(source_sha256=BASE, candidate_sha256=changed, platform=sys.platform,
                  writer_linked=os.name=="nt", writer_started=False, ordinary_only=True,
                  e2_assembled=True, synthetic_terminal_compared=True, protected_provider_bound=False,
                  etw_started=False, acceptance=False)
    print(json.dumps(report, sort_keys=True))


if __name__ == "__ordinary_probe__":
    probe()
elif __name__ == "__main__":
    main()
