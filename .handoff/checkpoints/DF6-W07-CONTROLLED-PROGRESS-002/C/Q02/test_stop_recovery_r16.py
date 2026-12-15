"""Fresh synthetic, ordinary-file directories only. No ETW / no live slots."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
from test_bounded_producer import bp, fixture, observed, expectation
from stop_recovery_r16 import Reply, reconcile_after_exit

ROUTER = HERE.parents[3] / "W07-Q02-CAL-ROUTE-01-20261212" / "route.cjs"
LIMIT = 8192 + 5*33 + 8
CUTS = {"before_open": (71, "NO_DURABLE_BINDING"),
        "before_binding": (72, "NO_DURABLE_BINDING"),
        "after_binding": (73, "BOUND_NO_STOP_RECORD"),
        "before_close": (74, "STOP_INTENT_EFFECT_UNKNOWN"),
        "after_close": (75, "STOP_INTENT_EFFECT_UNKNOWN"),
        "after_ack": (76, "LOCAL_CLOSE_NO_TERMINAL"),
        "after_terminal": (77, "LOCAL_TERMINAL")}


def inputs():
    return fixture() | {"limit": LIMIT}


def reply_for(root, code=0):
    # Ordinary test object from this specific attempt; no independent trust.
    inf = (bp._evidence(root) / "capture.bin").stat()
    t = expectation()
    return Reply(t.refs_sha256, t.generation, t.stop_ref, 1, code, inf.st_dev, inf.st_ino)


def child(mode, root):
    if mode == "inspect":
        reply = None if not (bp._evidence(root) / "capture.bin").exists() else reply_for(root)
        return reconcile_after_exit(root, reply=reply, terminal=expectation(), **inputs())
    code = CUTS[mode][0]
    save, close = bp._record, bp._manual_close

    def record(folder, name, value):
        if mode == "before_binding" and name == "opened":
            os._exit(code)
        save(folder, name, value)
        if mode == {"intent": "before_open", "opened": "after_binding",
                    "closed": "after_ack", "terminal": "after_terminal"}.get(name):
            os._exit(code)

    def stop(fp):
        if mode == "before_close":
            os._exit(code)
        close(fp)
        if mode == "after_close":
            os._exit(code)

    bp._record, bp._manual_close = record, stop
    return bp.produce(root, recovery=True, observe_read=observed, **inputs())


def spawn(mode, root):
    return subprocess.run([sys.executable, "-B", "-I", "-S", str(HERE), mode, str(root)],
                          capture_output=True, timeout=25)


class Recovery(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root = Path(d.name)
        self.folder = bp._evidence(self.root)
        self.f = inputs()

    def make(self):
        result = bp.produce(self.root, recovery=True, observe_read=observed, **self.f)
        self.assertEqual(result["reason"], "CLOSED_SYNTHETIC")
        self.assertEqual(result["reserved_bytes"], LIMIT)
        return reply_for(self.root)

    def inspect(self, **changes):
        return reconcile_after_exit(self.root, **(self.f | {"terminal": expectation(),
                                                             "reply": reply_for(self.root)} | changes))

    def check(self, value, reason="UNKNOWN_RETAIN"):
        self.assertEqual(value["reason"], reason)
        self.assertEqual(value["status"], "HOLD_NOT_ARMABLE")
        self.assertEqual(value["etw_action"], "NONE")
        self.assertEqual(value["stopEffect"], "UNVERIFIED")
        for k in ("accepted", "qualified", "retry", "arm", "release", "native_bound_proven",
                  "actual_etl_read", "source_proven", "authenticated"):
            self.assertIs(value[k], False)
        if reason != "MATCHED_SYNTHETIC_ONLY":
            self.assertNotIn("observed_bytes", value)

    def test_seven_actual_owner_exits_fresh_reader_and_no_reentry(self):
        for cut, (code, prefix) in CUTS.items():
            with self.subTest(cut=cut):
                root = self.root / cut
                root.mkdir()
                producer = spawn(cut, root)
                self.assertEqual(producer.returncode, code, producer.stderr)
                tree = bp._evidence(root)

                def retained():
                    return {f.name: f.read_bytes() for f in tree.iterdir()}

                before = retained()
                reader = spawn("inspect", root)
                self.assertEqual(reader.returncode, 0, reader.stderr)
                result = json.loads(reader.stdout)
                self.assertEqual(result["retained_prefix"], prefix)
                self.check(result, "MATCHED_SYNTHETIC_ONLY" if cut == "after_terminal"
                           else "UNKNOWN_RETAIN")
                with patch.object(bp, "_manual_close") as stop:
                    for profile in (False, True):
                        self.assertEqual(bp.produce(root, recovery=profile, observe_read=observed,
                                                    **self.f)["reason"], "RETAIN_OR_UNAVAILABLE")
                    stop.assert_not_called()
                self.assertEqual(before, retained())

    def test_prepaid_and_no_profile_downgrade(self):
        for changes in ({"limit": LIMIT-1}, {"recovery": 1}, {"native_writer": object()}):
            v = bp.produce(self.root, observe_read=observed,
                           **(self.f | {"recovery": True} | changes))
            self.assertEqual(v["reason"], "PREFLIGHT_REFUSED")
            self.assertFalse(self.folder.exists())
        self.make()
        self.assertEqual(sum(p.stat().st_size for p in self.folder.iterdir()), LIMIT)
        self.assertEqual(bp.inspect_closed(self.root, terminal=expectation(),
                                           **self.f)["reason"], "UNKNOWN_RETAIN")
        self.check(self.inspect(), "MATCHED_SYNTHETIC_ONLY")

    def test_raw_reply_to_existing_cal_router_does_not_grant(self):
        self.make()
        routes = {0: "NEED_GENERATION_CUSTODY_AND_CLEANUP_PROOF",
                  5: "NO_CONTROL_PROOF_NO_ELEVATION",
                  234: "STOPPED_INCOMPLETE_STATS_RECONCILE",
                  2402: "STOPPING_NOT_TERMINAL",
                  4201: "ABSENCE_NOT_SAME_GENERATION_PROOF",
                  0xffffffff: "EFFECT_UNKNOWN_RECONCILE"}
        for code, reason in routes.items():
            r = self.inspect(reply=reply_for(self.root, code))
            self.check(r, "MATCHED_SYNTHETIC_ONLY" if code == 0 else "UNKNOWN_RETAIN")
            self.assertEqual(r["raw_code"], code)
            # Existing CAL-ROUTE receives the exact inert projection, never
            # a live handle. Reuse its decision table, including ERROR_MORE_DATA.
            node = shutil.which("node")
            self.assertTrue(node)
            raw = subprocess.check_output([node, "-e",
                "console.log(JSON.stringify(require(process.argv[1]).route(JSON.parse(process.argv[2]))))",
                str(ROUTER), json.dumps(r["route_input"])], timeout=15)
            verdict = json.loads(raw)
            self.assertEqual(verdict["reason"], reason)
            self.assertEqual(verdict["decision"], "HOLD")
            self.assertEqual(verdict["etw_action"], "NONE")
            for k in ("acquire", "retry", "release_resource", "formal_acceptance"):
                self.assertIs(verdict[k], False)
        self.check(self.inspect(terminal=None))
        self.check(self.inspect(reply=None))

    def test_wrong_reply_or_aliased_ordinary_object_never_matches(self):
        reply = self.make()
        for k, wrong in (("refs_sha256", reply.stop_ref), ("generation", 6),
                         ("stop_ref", reply.refs_sha256), ("calls", True), ("calls", 2),
                         ("file_id", reply.file_id+1), ("device", reply.device+1),
                         ("code", False), ("code", -1), ("code", 2**32)):
            self.check(self.inspect(reply=reply._replace(**{k: wrong})))
        self.check(self.inspect(terminal=expectation()._replace(manual_close_count=True)))
        old = self.folder / "capture.bin"
        saved = self.root / "retained"
        old.rename(saved)
        old.write_bytes(saved.read_bytes())
        self.check(self.inspect())  # identical bytes, newly supplied ID, stale durable binding
        self.check(self.inspect(reply=reply))

    def test_clock_and_revocation_on_restart(self):
        self.make()
        now = self.f["current"]()
        for third in (now._replace(now=149), now._replace(enabled=False),
                      now._replace(revision=now.revision+1), now._replace(now=200)):
            seq = iter((now, now, third))
            self.check(self.inspect(current=seq.__next__))
        # Even a pair of valid samples and valid third sample cannot roll
        # back the retained signed-source clock across the process boundary.
        self.check(self.inspect(current=lambda:now._replace(now=149)))

    def test_malformed_or_torn_prefix(self):
        self.make()
        for path in self.folder.iterdir():
            data = path.read_bytes()
            path.write_bytes(data[:-1])
            self.check(self.inspect())
            path.write_bytes(data)
        extra = self.folder / "unrecognized"
        extra.write_bytes(b"x")
        self.check(self.inspect())
        extra.unlink()
        (self.folder / "closed").unlink()
        self.check(self.inspect())

    def test_failed_peer_does_not_become_normal_terminal(self):
        bad = observed()._replace(returned_data=b"")
        self.assertEqual(bp.produce(self.root, recovery=True, observe_read=lambda: bad,
                                    **self.f)["reason"], "PEER_FAILED_RETAIN")
        self.check(self.inspect(terminal=None, reply=None), "PEER_FAILED_RETAIN")
        self.check(self.inspect())


if __name__ == "__main__":
    if len(sys.argv) == 3:
        print(json.dumps(child(*sys.argv[1:])))
    elif len(sys.argv) == 1:
        run = unittest.main(exit=False).result
        if not run.wasSuccessful() or run.skipped:
            raise SystemExit(1)
        print(json.dumps(dict(passed=run.testsRun, synthetic=True, status="HOLD_NOT_ARMABLE",
                              accepted=False, retry=False, etw_started=False, native_bound_proven=False,
                              stopEffect="UNVERIFIED", reserved_bytes=LIMIT, crash_cuts=len(CUTS))))
    else:
        raise SystemExit(2)
