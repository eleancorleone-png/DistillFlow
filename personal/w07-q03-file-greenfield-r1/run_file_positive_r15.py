"""No ETW: build two disabled call sites, run only an ordinary-file ABI fixture."""
import ctypes as c
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_file_native_bridge import BASE, LIB, SOURCE, build

STAGED = "2a2c7cdab820f70dbc45a6cdde34b12da02008c0aa3b0b1c6ba264df8f66f934"


def build_only(work):
    legacy = build(work)  # historical disabled R3 and ordinary DLL
    patch = (HERE/"r3-positive-callsite.patch").read_bytes().replace(b"\r\n", b"\n")
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--unidiff-zero",
                    "--whitespace=error-all", "-"], cwd=work, input=patch, timeout=10, check=True)
    candidate = work/SOURCE.name
    code = candidate.read_bytes().replace(b"\r\n", b"\n")
    if (sha256(code).hexdigest() != STAGED
            or code.count(b"int wmain(int,wchar_t**) { return 29; }") != 1
            or not code.index(b"retained.before(") < code.index(b"const ULONG stopped=ControlTraceW(")
            < code.index(b"retained.after(") < code.index(b"const bool fileClosed=etl.close()")
            < code.index(b"join.take_stop_result(") < code.index(b"return 13;", code.index(b"join.take_stop_result("))
            < code.index(b"if(p.LogBuffersLost)\n    return df::file_positive::publish(")
            < code.index(b"if(p.EventsLost || p.LogBuffersLost) return 22;")):
        raise RuntimeError("positive call site missing or unreachable")
    if os.name == "nt":
        subprocess.run(["cl.exe", "/nologo", "/std:c++17", "/EHsc", "/MD", "/W4",
                        "/I"+str(HERE), "/I"+str(SOURCE.parent), str(candidate),
                        "/Fe:positive-build-only.exe", "advapi32.lib", "bcrypt.lib", "ole32.lib",
                        "/link", "/INCREMENTAL:NO", "/OPT:NOREF"], cwd=work,
                       timeout=90, check=True, stdout=sys.stderr)
        if not (work/"positive-build-only.exe").is_file():
            raise RuntimeError("missing build-only image")
    return legacy


def probe():
    from test_file_original_custody import OriginalCustody, Hold, p, patch, nullcontext
    from test_file_authority_snapshot import crypto
    from test_file_custody_readback import isolated_comparison
    from file_original_custody import RetainedStop, HeldOriginal
    from file_positive_r15 import PositiveTransfer, scope_pin
    from file_r3_bridge import Sink

    def test_keys():
        def pair(seed):
            key = bytes.fromhex(crypto(seed=seed, body=b"public-test")[0])
            return key, lambda body: bytes.fromhex(crypto(seed=seed, body=body)[1])
        return lambda body, sig, key: crypto(body=body, sig=sig, key=key), pair

    dll = c.CDLL(str(Path.cwd()/LIB))
    native = dll.df_positive_fixture
    native.restype = c.c_int
    native.argtypes = [Sink, c.c_size_t, c.c_void_p, c.c_uint32, c.c_uint32, c.c_void_p]
    lost = 0xffffffff  # synthetic unsigned boundary, never a native observation
    case = OriginalCustody()
    case.synthetic_file_lost = lost
    case.ports = test_keys
    try:
        case.setUp()
        e, original = case.enrollment(), case.ref.original
        expected = HeldOriginal(original.volume, original.file_id, original.size, original.digest)
        recorded = RetainedStop(e, case.query, case.stopped, case.header).returned_pin()

        def call(port, variant, count):
            reply = c.create_string_buffer(440)
            with case.holder_port():
                rc = native(port.sink, case.anchor(), c.create_string_buffer(original.digest),
                            variant, count, reply)
            return rc, reply.raw

        checks = []
        for variant, label in enumerate(("zero", "identity", "rt", "session", "stop_failed",
                                         "close_unknown", "exit22", "header", "events_only",
                                         "baseline", "clock", "raw_mode", "after_hold_drift")):
            spent = []
            port = PositiveTransfer(case.enrollment, lambda *_: spent.append(1) is None)
            rc, raw = call(port, variant, 0 if variant in (0,8) else lost)
            case.assertEqual(bool(spent), variant in (5,6,12), label)
            if variant == 6:
                case.assertEqual(rc, 22)
                case.assertTrue(any(raw))
            with case.assertRaises(Hold):
                port.take_positive_once(rc, raw, original, authenticated_returned_pin=recorded)
            with case.assertRaises(Hold):
                port.take_positive_once(rc, raw, original, authenticated_returned_pin=recorded)
            checks.append(label)

        for label in ("zero_exit", "unknown", "short", "wrong_clock", "wrong_count",
                      "wrong_pin", "other_attempt", "legacy_route"):
            port = PositiveTransfer(case.enrollment, lambda *_: True)
            rc, raw = call(port, 0, lost)
            if label == "zero_exit":
                rc = 0
            elif label == "unknown":
                rc = None
            elif label == "short":
                raw = raw[:-1]
            elif label in ("wrong_clock", "wrong_count"):
                pos = 8 if label == "wrong_clock" else 4
                raw = raw[:pos] + bytes([raw[pos]^1]) + raw[pos+1:]
            with case.assertRaises(Hold):
                if label == "legacy_route":
                    port.take_closed_once(0, original)
                else:
                    port.take_positive_once(rc, raw, replace(original,attempt=p(88))
                                            if label == "other_attempt" else original,
                                            authenticated_returned_pin=p(89) if label == "wrong_pin" else recorded)
            checks.append(label)

        values, lent = [], []
        stream = case.held_reader()

        def retain(h, note, held):
            case.assertEqual(held, expected)
            case.assertEqual(note.returned_pin(), recorded)
            case.assertEqual(note.stop.properties, case.stop)
            if os.name == "nt":
                import native_original_handoff as loan
                original_lend = loan.lend_original_readonly

                def forward(_, process, expected_id):
                    transfer = original_lend(h, process, expected_id)
                    lent.append(True)
                    return transfer

                route = patch.object(loan, "lend_original_readonly", forward)
            else:
                route = nullcontext()
            with route:
                values.append(case.transact(separate_receiver=True))
            return True

        port = PositiveTransfer(case.enrollment, retain)
        rc, raw = call(port, 0, lost)
        case.assertEqual(len(lent), int(os.name == "nt"))
        note = port.take_positive_once(rc, raw, original, authenticated_returned_pin=recorded)
        case.assertEqual(len(values), 1)
        case.assertEqual(int.from_bytes(note.retained.stop.properties[96:100], "little"), lost)
        with case.assertRaises(Hold):
            port.take_positive_once(rc, raw, original, authenticated_returned_pin=recorded)
        assembled = case.assemble(stream, values[0], admitted=e, retained=note.retained, holder_pin=recorded)
        case.assertTrue(stream.closed)
        envelope = isolated_comparison(assembled)
        carrier = note.carrier(assembled, authenticated_returned_pin=recorded)
        for drift in (replace(assembled, returned_pin=p(77)), replace(assembled, original_binding=p(78)),
                      replace(assembled, enrollment=replace(e, run=p(79)))):
            with case.assertRaises(Hold):
                note.carrier(drift, authenticated_returned_pin=recorded)
        expected = ("DF.W07.Q03.FILE.POSITIVE.R15:ffffffff" + scope_pin(e).hex()
                    + (e.attempt+e.generation+e.lease+e.run+recorded+original.binding()+case.expected_bundle).hex())
        case.assertEqual(carrier, expected)
        print(json.dumps(dict(carrier=carrier, expected=expected, scope=scope_pin(e).hex(),
                              evidence=envelope, denials=checks)))
    finally:
        if not case.doCleanups():
            raise RuntimeError("ordinary test cleanup")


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
 $state15=@{terminal=0;e1=0;ran=0}
 $ports=@{
  Lease=$lease;Scope=$labels.AsReadOnly();AnchorPath=$slot;ExpectedStream=$fs
  InvokeBorrower={
   $state15.ran++
   $out=@(& $Interpreter -B -I -S -c 'import runpy,sys;runpy.run_path(sys.argv[1],run_name="__probe_r15__")' (Join-Path $LaneRoot 'run_file_positive_r15.py'))
   if($LASTEXITCODE -ne 0 -or $out.Count -ne 1){throw 'ABI_FIXTURE_FAILED'}
   $state15.data=$out[0]|ConvertFrom-Json -AsHashtable
   # No policy or SACL changes in this fixture.
   $row=[ordered]@{status='POSITIVE_CANDIDATE_ONLY';audit_restored=$true;sacl_restored=$true;
                     qualification=$false;carrier=$state15.data.carrier}
   foreach($key in @('audit_restored','sacl_restored','qualification','status','carrier','native_exit','nul_status','nul_key')){
    $bad=[ordered]@{};foreach($k in $row.Keys){$bad[$k]=$row[$k]}
    switch($key){
     status {$bad.status='CANDIDATE_HOLD_NO_RETRY'}
     nul_status {$bad.status+=[char]0}
     nul_key {$bad.Remove('status');$bad['status'+[char]0]='POSITIVE_CANDIDATE_ONLY'}
     carrier {$bad.carrier=$bad.carrier.Replace(':ffffffff',':00000000')}
     native_exit {$bad.native_exit=22}
     default {$bad[$key]=!$bad[$key]}
    }
    try{$null=Get-W07PositiveCarrier -Rows @($bad.AsReadOnly());throw 'BAD_OUTCOME_ALLOWED'}
    catch{if($_.Exception.Message -cne 'FILE_POSITIVE_CARRIER_INVALID'){throw}}
   }
   $row.AsReadOnly()
  }
  ReadIndependentTerminal={ $state15.data.evidence }
  VerifyPositiveHandoff={
   param($scope15,$carrier15)
   if($scope15.attempt -cne $labels.attempt){throw 'CROSS_RUN'}
   $joined=@(& node (Join-Path $LaneRoot 'test_file_positive_e1_r15.cjs') $carrier15 $state15.data.expected $state15.data.scope)
   if($LASTEXITCODE -ne 0 -or $joined.Count -ne 1 -or $joined[0] -cne 'E1_COMPARISON_ONLY'){throw 'E1_FAILED'}
   $state15.e1++
   $true
  }
  # All sources are synthetic. Never claim a commissioned settlement.
  VerifyProtectedSameRunTerminal={ $state15.terminal++; $false }
 }
 try{Invoke-W07RetainedLane @ports;throw 'UNEXPECTED_SETTLEMENT'}
 catch{if($_.Exception.Message -cne 'TERMINAL_UNVERIFIED'){throw}}
 $remaining=Read-W07SlotJournal $fs $labels.anchor
 if($state15.e1 -ne 1 -or $state15.terminal -ne 1 -or $state15.ran -ne 1 -or $lease.settled -or
    $remaining.active.attempt -cne $labels.attempt){throw 'HOLD_NOT_RETAINED'}
 @{r1_held=$true;denials=$state15.data.denials;e1_comparison=$true}|ConvertTo-Json -Compress
}finally{$fs.Dispose()}
"""


def main():
    if sys.argv[1:] or c.sizeof(c.c_void_p)!=8 or sys.platform not in ("linux", "win32"):
        raise SystemExit("isolated x64 only")
    with tempfile.TemporaryDirectory(prefix="df15-file-") as tmp:
        work = Path(tmp)
        legacy = build_only(work)
        ps = work/"test.ps1"
        ps.write_text(R1, encoding="ascii")
        test = subprocess.run(["pwsh", "-NoProfile", "-NonInteractive", "-File", str(ps),
                               str(HERE), sys.executable], cwd=work, timeout=120, check=True,
                              stdout=subprocess.PIPE, encoding="utf-8-sig")
        report = json.loads(test.stdout)
        if report["r1_held"] is not True or len(report["denials"]) != 21:
            raise RuntimeError("incomplete test")
        report.update(original_sha256=BASE, legacy_sha256=legacy, staged_sha256=STAGED,
                      platform=sys.platform, synthetic_LogBuffersLost=0xffffffff, synthetic_only=True,
                      disabled_writer_linked=os.name=="nt", etw=False, capture=False, accepted=False,
                      native_fixture=True, signed_custody=True, protected_provider_bound=False)
        print(json.dumps(report, sort_keys=True))


if __name__ == "__probe_r15__":
    probe()
elif __name__ == "__main__":
    main()
