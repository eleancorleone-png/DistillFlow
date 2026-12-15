"""Disposable private directories and the existing signed R13 vector only."""
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import test_manifest_etl as r13
import bounded_producer as bp
from test_source_join import TICK, SOURCE
from q02_intake import digest

LIMIT = 8192 + 3*33
INDEX = (bp.Row(4168, 168, 15, 1, TICK,
                "6a07aced40c623c3a7d9dca3df5dd490eb72083d68c21e888f81ef096f8b8d80"),
         bp.Row(4336, 140, 24, 0, TICK+2,
                "4009bfca70f18ac60e958ed8b94ff52ef013ee6d7ac39d05dec045155afcd1be"))


def fixture():
    v = r13.SignedManifest()
    v.setUp()
    return dict(limit=LIMIT, index=INDEX, current=lambda:v.active, proof=v.proof, **v.f)


def observed():
    read = fixture()["read"]
    with BytesIO(SOURCE) as fp:
        fp.seek(read.offset)
        return read._replace(returned_data=fp.read(read.requested))


def expectation():
    return bp.Terminal(
        "e762cf27e69d178397169636216e3ad363a10d838bb239960b89cf3797cd458a",
        5, digest(b"stop_record"), digest(fixture()["sealed_chunks"][0]),
        "1d3ca32db753f0f4a91b3b30c912e9b2dca9097892936785e549705cd7c0c399",
        digest(observed().returned_data), 3072, 4096, 1, True)


def child(mode, root):
    if mode == "observe":
        return bp.inspect_closed(root, terminal=expectation(), **fixture())
    if mode == "before_intent":
        def stop(writer):
            os._exit(61)
        bp._record = lambda *args: stop(None)
    elif mode in ("before_close", "after_close"):
        def stop(writer):
            if mode == "after_close":
                writer.close()
                os._exit(63)
            os._exit(62)
        bp._manual_close = stop
    elif mode == "during_read":
        return bp.produce(root, observe_read=lambda:os._exit(64), **fixture())
    elif mode != "produce":
        raise SystemExit(2)
    return bp.produce(root, observe_read=observed, **fixture())


def command(mode, root):
    return [sys.executable, "-B", "-I", "-S", str(HERE), mode, str(root)]


class Synthetic(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.f = fixture()
        self.folder = bp._evidence(self.root)

    def check(self, result, reason):
        self.assertEqual(result["reason"], reason)
        self.assertEqual(result["status"], "HOLD_NOT_ARMABLE")
        self.assertEqual(result["stopEffect"], "UNVERIFIED")
        for key in ("accepted", "authenticated", "source_proven", "arm",
                    "retry", "qualified", "actual_etl_read", "native_bound_proven"):
            self.assertIs(result[key], False)
        return result

    def run_peer(self, read=observed, **changes):
        return bp.produce(self.root, observe_read=read, **(self.f | changes))

    def inspect(self, terminal=None, **changes):
        return bp.inspect_closed(self.root, terminal=terminal or expectation(),
                                 **(self.f | changes))

    def test_before_effect_all_payloads_not_closed_size(self):
        for bad in (None, 0, -1, True, 2**64, float(LIMIT), 8192, LIMIT-1):
            self.check(self.run_peer(limit=bad), "PREFLIGHT_REFUSED")
        self.assertEqual(list(self.root.iterdir()), [])
        with patch.object(bp, "_manual_close", wraps=bp._manual_close) as stop:
            r = self.check(self.run_peer(), "CLOSED_SYNTHETIC")
            self.assertEqual(r["reserved_bytes"], LIMIT)
            self.assertEqual(sum(p.stat().st_size for p in self.folder.iterdir()), LIMIT)
            self.check(self.run_peer(), "RETAIN_OR_UNAVAILABLE")
            stop.assert_called_once()
        other = subprocess.run(command("observe", self.root), capture_output=True,
                               timeout=20, check=True)
        report = self.check(json.loads(other.stdout), "MATCHED_SYNTHETIC_ONLY")
        self.assertEqual(report["observed_bytes"], 1024)
        self.assertEqual(report["returned_sha256"], digest(observed().returned_data))

    def test_index_and_v3_must_both_match_before_effect(self):
        a, b = INDEX
        for i in ((a,), (a,b,b), (b,a), (a,b._replace(version=False)),
                  (a._replace(length=167), b), (a,b._replace(sha256=a.sha256)),
                  (a,b._replace(offset=b.offset+8))):
            self.check(self.run_peer(index=i), "PREFLIGHT_REFUSED")
        r = self.f["read"]
        for bad in (dict(read=r._replace(returned_data=b"X"*1024)),
                    dict(read=r._replace(binding=r.binding._replace(generation=6))),
                    dict(readback_chunks=(bytes(8192),)),
                    dict(sealed_chunks=(bytearray(8192),)),
                    dict(sealed_chunks=(bytes(2097153),), limit=2**23),
                    dict(current=lambda:None),
                    dict(proof=self.f["proof"]._replace(signature_rs=bytes(64)))):
            self.check(self.run_peer(**bad), "PREFLIGHT_REFUSED")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_independent_terminal_drift_and_corruption(self):
        self.check(self.run_peer(), "CLOSED_SYNTHETIC")
        t = expectation()
        for field, value in zip(t._fields, [digest(b"x"), 6, t.raw_sha256, t.stop_ref,
                                             t.returned_sha256, t.event_sha256, 0, 8192, True, 1]):
            self.check(self.inspect(t._replace(**{field:value})), "UNKNOWN_RETAIN")
        self.check(self.inspect(limit=LIMIT+1), "UNKNOWN_RETAIN")
        for p in self.folder.iterdir():
            prev = p.read_bytes()
            p.write_bytes(prev[:-1])
            self.check(self.inspect(), "UNKNOWN_RETAIN")
            p.write_bytes(prev)
        self.check(self.inspect(), "MATCHED_SYNTHETIC_ONLY")

    def test_peer_crash_preserves_supervisor_ownership(self):
        def dead_peer():
            return subprocess.run([sys.executable, "-I", "-S", "-c", "import os;os._exit(65)"],
                                  capture_output=True, timeout=15, check=True).stdout
        with patch.object(bp, "_manual_close", wraps=bp._manual_close) as stop:
            self.check(self.run_peer(dead_peer), "PEER_FAILED_RETAIN")
            stop.assert_called_once()
        self.check(self.inspect(), "UNKNOWN_RETAIN")
        self.check(self.run_peer(), "RETAIN_OR_UNAVAILABLE")

    def test_peer_wrong_generation_or_bytes_cannot_publish_match(self):
        seen = observed()
        for i, bad in enumerate((seen.returned_data, seen._replace(returned_data=SOURCE),
                                 seen._replace(binding=seen.binding._replace(generation=6)))):
            root = self.root / str(i)
            root.mkdir()
            self.check(bp.produce(root, observe_read=lambda:bad, **self.f), "PEER_FAILED_RETAIN")
            self.assertEqual((bp._evidence(root)/"capture.bin").stat().st_size, 0)
            self.check(bp.inspect_closed(root, terminal=expectation(), **self.f), "UNKNOWN_RETAIN")

    def test_revoked_at_peer_result_refuses_payload(self):
        active = self.f["current"]()
        states = iter([active, active, active._replace(enabled=False)])
        self.check(self.run_peer(current=states.__next__), "PEER_FAILED_RETAIN")
        self.assertEqual((self.folder/"capture.bin").stat().st_size, 0)
        self.check(self.inspect(), "UNKNOWN_RETAIN")

    def test_clock_rollback_between_two_individually_valid_pairs(self):
        active = self.f["current"]()
        states = iter(active._replace(now=tick) for tick in (150, 151, 120, 130))
        self.check(self.run_peer(current=states.__next__), "PEER_FAILED_RETAIN")
        self.assertEqual((self.folder/"capture.bin").stat().st_size, 0)
        self.check(self.inspect(), "UNKNOWN_RETAIN")

    def test_fragmented_output_and_dropped_close_receipt(self):
        raw = self.f["sealed_chunks"][0]
        parts = (raw[:71], raw[71:4133], raw[4133:])
        def lost(writer):
            writer.close()
            raise OSError("simulated close acknowledgement lost")
        with patch.object(bp, "_manual_close", side_effect=lost) as stop:
            self.check(self.run_peer(sealed_chunks=parts), "INCOMPLETE_RETAIN")
            self.check(self.run_peer(), "RETAIN_OR_UNAVAILABLE")
            stop.assert_called_once()
        self.assertEqual((self.folder/"capture.bin").read_bytes(), raw)
        self.check(self.inspect(), "UNKNOWN_RETAIN")

    def test_crash_cutpoints_survive_restart_no_replay(self):
        for mode, code, names in [
            ("before_intent", 61, []),
            ("during_read", 64, ["intent","capture.bin"]),
            ("before_close", 62, ["intent","capture.bin","stop-intent"]),
            ("after_close", 63, ["intent","capture.bin","stop-intent"])]:
            root = self.root / mode
            root.mkdir()
            p = subprocess.run(command(mode, root), capture_output=True, timeout=20)
            self.assertEqual(p.returncode, code)
            tree = bp._evidence(root)
            retained = {f.name:f.read_bytes() for f in tree.iterdir()}
            self.assertCountEqual(retained.keys(), names)
            self.check(bp.inspect_closed(root, terminal=expectation(), **self.f),
                       "UNKNOWN_RETAIN")
            self.check(bp.produce(root, observe_read=observed, **self.f),
                       "RETAIN_OR_UNAVAILABLE")
            self.assertEqual(retained, {f.name:f.read_bytes() for f in tree.iterdir()})

    def test_process_contenders_same_namespace(self):
        contenders = [subprocess.Popen(command("produce", self.root), stdout=subprocess.PIPE)
                      for _ in range(3)]
        reasons = []
        for child_proc in contenders:
            out, _ = child_proc.communicate(timeout=25)
            self.assertEqual(child_proc.returncode, 0)
            reasons.append(json.loads(out)["reason"])
        self.assertCountEqual(reasons, ["CLOSED_SYNTHETIC"] + ["RETAIN_OR_UNAVAILABLE"]*2)
        self.check(self.inspect(), "MATCHED_SYNTHETIC_ONLY")


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(json.dumps(child(*sys.argv[1:])))
    elif len(sys.argv) == 1:
        run = unittest.main(exit=False).result
        if not run.wasSuccessful() or run.skipped:
            raise SystemExit(1)
        print(json.dumps(dict(passed=run.testsRun, synthetic=True,
                              status="HOLD_NOT_ARMABLE", accepted=False)))
    else:
        raise SystemExit(2)
