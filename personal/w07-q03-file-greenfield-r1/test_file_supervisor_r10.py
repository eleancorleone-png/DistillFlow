"""Run the R9 comparison under supervision; synthetic inputs, no service or ETW."""
from dataclasses import replace
import json
import os
from pathlib import Path
from queue import Empty
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_file_terminal_r1 import TerminalTest
import file_supervisor_r10 as role


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        seed = TerminalTest()
        seed.setUp()
        self.a = seed.assembly
        self.s = role.SyntheticFileSupervisor(self.a)

    def check_closed(self, state="HELD"):
        status = self.s.status()
        self.assertEqual(status["state"], state)
        self.assertTrue(status["reaped"])
        self.assertFalse(status["alive"])
        self.assertTrue(self.s._process.stdout.closed and self.s._process.stdin.closed)
        self.assertFalse(self.s._reader.is_alive())
        self.assertFalse(Path(self.s._home.name).exists())
        with self.assertRaises(role.Hold):
            self.s.start()
        with self.assertRaises(role.Hold):
            self.s.compare_once()

    def test_real_child_health_compare_stop_join(self):
        with self.s as s:
            initial = s.status()
            self.assertEqual(initial["state"], "STARTED")
            self.assertTrue(initial["alive"])
            self.assertNotEqual(initial["pid"], os.getpid())
            with self.assertRaises(role.Hold):
                s.compare_once()  # cannot skip dependency check
            self.assertTrue(s.health())
            self.assertEqual(s.status()["state"], "READY")
            with self.assertRaises(role.Hold):
                s.start()
            self.assertEqual(s.status()["pid"], initial["pid"])
            evidence = s.compare_once()
            self.assertEqual(evidence, self.a.for_r1(
                bytes.fromhex(evidence["terminal_proof"]),
                bytes.fromhex(evidence["protected_original_readback"])))
            self.assertEqual(s.status()["returncode"], 0)
        self.check_closed("STOPPED")

    def test_cancel_early_and_confirm_exit(self):
        with self.s as s:
            s.stop()
        self.check_closed("STOPPED")

    def test_invalid_attempt_never_creates_worker_or_scratch(self):
        with patch.object(role.subprocess, "Popen") as run, \
                patch.object(role.tempfile, "TemporaryDirectory") as scratch:
            with self.assertRaises(role.Hold):
                role.SyntheticFileSupervisor(replace(self.a, bundle=b"")).start()
            with self.assertRaises(role.Hold):
                role.SyntheticFileSupervisor(replace(self.a, enrollment=replace(
                    self.a.enrollment, begin=self.a.enrollment.end))).start()
            scratch.assert_not_called()
            run.assert_not_called()

    def test_partial_start_failure_disposes_scratch(self):
        with patch.object(role.subprocess, "Popen", side_effect=OSError):
            with self.assertRaises(role.Hold):
                self.s.start()
        self.assertEqual(self.s.status()["state"], "HELD")
        self.assertIsNone(self.s.status()["pid"])
        self.assertFalse(Path(self.s._home.name).exists())

    def test_dependency_absent_blocks_before_comparison(self):
        with patch.dict(os.environ, {"PATH":""}):
            with self.s as s:
                with self.assertRaises(role.Hold):
                    s.health()
        self.check_closed()

    def test_unexpected_exit_latches_no_restart(self):
        with self.s as s:
            s._process.kill()  # this test's own, idle worker
            s._process.wait(timeout=5)
            self.assertEqual(s.status()["state"], "HELD")
        self.check_closed()

    def test_stale_response_latches(self):
        parse = role._parse
        def drift(data):
            row = parse(data)
            row[1] = "not-current"
            return row
        with patch.object(role, "_parse", side_effect=drift):
            with self.assertRaisesRegex(role.Hold, "RESPONSE_MISMATCH"):
                self.s.start()
        self.check_closed()

    def test_injected_timeout_or_unobserved_exit_never_counts_as_stop(self):
        with self.s as s:
            with patch.object(s._mailbox, "get", side_effect=Empty):
                with self.assertRaises(role.Hold):
                    s.stop()
        self.check_closed()

    def test_unexpected_tail_after_stop_denies_clean_exit(self):
        with self.s as s:
            with patch.object(s._mailbox, "get_nowait", return_value=b"extra"):
                with self.assertRaisesRegex(role.Hold, "EXIT_UNCONFIRMED"):
                    s.stop()
        self.check_closed()

    def test_lost_stop_ack_suppresses_completed_comparison_without_replay(self):
        with self.s as s:
            s.health()
            ask = s._ask
            ops = []
            def lost(op, *args):
                value = ask(op, *args)
                ops.append(op)
                return False if op == "stop" else value
            with patch.object(s, "_ask", side_effect=lost):
                with self.assertRaisesRegex(role.Hold, "STOP_UNCONFIRMED"):
                    s.compare_once()
            self.assertEqual(ops, ["compare", "stop"])
        self.check_closed()


def run_once(*, expected_owner=None):
    """Installed candidate: no test suite, injected faults or deliberate kills."""
    seed = TerminalTest()
    seed.setUp()
    with role.SyntheticFileSupervisor(seed.assembly, expected_owner=expected_owner) as supervisor:
        started = supervisor.status()
        health = supervisor.health()
        ready = supervisor.status()
        supervisor.compare_once()
    final = supervisor.status()
    supervised = (started["alive"] and started["state"] == "STARTED"
                  and started["pid"] != os.getpid()
                  and started["pid"] == ready["pid"] == final["pid"])
    healthy = health is True and ready["alive"] and ready["state"] == "READY"
    stopped = final["state"] == "STOPPED" and final["returncode"] == 0 and not final["alive"]
    if not (supervised and healthy and stopped and final["reaped"]
            and final["verified_signatures"] == 12):
        raise role.Hold("FILE_ROLE_CYCLE_INCOMPLETE")
    report = {"passed":1, "scope":"synthetic_only", "status":"HOLD_UNCOMMISSIONED",
            "supervised":supervised, "health":healthy, "stopped":stopped,
            "reaped":final["reaped"], "verified_signatures":final["verified_signatures"],
            "accepted":False, "protected_provider_bound":False, "retry":False}
    if expected_owner is not None:
        report.update({k:final[k] for k in ("identity_backend","same_principal",
                                            "identity_checks","compare_requests")})
    return report


if __name__ == "__main__":
    if sys.argv[1:] == ["--run-once"]:
        print(json.dumps(run_once()))
        raise SystemExit(0)
    if sys.argv[1:]:
        raise SystemExit(2)
    result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(SupervisorTests))
    if not result.wasSuccessful() or result.skipped or result.expectedFailures:
        raise SystemExit(1)
    print(json.dumps({"passed":result.testsRun, "scope":"synthetic_only",
                      "status":"HOLD_UNCOMMISSIONED", "supervised":True,
                      "health":True, "stopped":True, "reaped":True,
                      "verified_signatures":12, "accepted":False,
                      "protected_provider_bound":False, "retry":False}))
