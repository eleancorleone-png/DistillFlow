"""Actual same-account refusal and isolated error cases. No OS account edits."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_file_terminal_r1 import TerminalTest
import file_role_identity as identity
import file_supervisor_r10 as role


def assembly():
    case = TerminalTest()
    case.setUp()
    return case.assembly


def run_once():
    s = role.FileSupervisor(assembly())
    with_refusal = False
    try:
        with s:
            raise AssertionError("unexpected independent role admission")
    except role.Hold as exc:
        with_refusal = str(exc) == "FILE_ROLE_SAME_PRINCIPAL"
    status = s.status()
    if not (with_refusal and status["state"] == "HELD" and status["reaped"]
            and not status["alive"] and status["verified_signatures"] == 0
            and status["same_principal"] is True and status["identity_checks"] == 1
            and status["identity_backend"] == ("win32_token_user" if sys.platform == "win32" else "linux_uid")
            and status["compare_requests"] == 0):
        raise AssertionError("missing same-principal denial")
    return {key:status[key] for key in ("identity_backend", "same_principal",
            "identity_checks", "compare_requests", "reaped")} | {
        "scope":"synthetic_only", "status":"HOLD_UNCOMMISSIONED", "passed":1,
        "protected_provider_bound":False, "retry":False, "accepted":False}


class IdentityTests(unittest.TestCase):
    def test_actual_os_same_account_before_comparison(self):
        self.assertTrue(run_once()["same_principal"])

    def test_unknown_worker_observation_disposes_child(self):
        s = role.FileSupervisor(assembly())
        with patch.object(role, "observe", side_effect=OSError):
            with self.assertRaises(role.Hold):
                s.start()
        self.assertEqual(s.status()["state"], "HELD")
        self.assertTrue(s.status()["reaped"])
        self.assertIsNone(s.status()["same_principal"])
        self.assertEqual(s.status()["compare_requests"], 0)

    def test_distinct_subject_unconfigured_and_not_a_fixture(self):
        owner = identity._Principal(b"a"*32, (1,))
        other = identity._Principal(b"b"*32, (2,))
        different = identity.WorkerPair("fixture", owner, other)
        with patch.object(role, "observe", return_value=different):
            for cls, why in ((role.FileSupervisor,"ENROLLMENT_UNCONFIGURED"),
                             (role.SyntheticFileSupervisor,"FIXTURE_IDENTITY_CHANGED")):
                s = cls(assembly())
                with self.assertRaisesRegex(role.Hold, why):
                    s.start()
                self.assertEqual(s.status()["compare_requests"], 0)
                self.assertTrue(s.status()["reaped"])

    def test_replacement_before_dispatch_blocks_labels(self):
        with role.SyntheticFileSupervisor(assembly()) as s:
            s.health()
            drift = replace(s._observed.worker, instance=("changed",))
            with patch.object(role, "observe", return_value=replace(s._observed, worker=drift)):
                with self.assertRaisesRegex(role.Hold, "ASSOCIATION_CHANGED"):
                    s.compare_once()
        self.assertEqual(s.status()["compare_requests"], 0)
        self.assertEqual(s.status()["verified_signatures"], 0)
        self.assertTrue(s.status()["reaped"])

    def test_post_compare_drift_suppresses_evidence(self):
        with role.SyntheticFileSupervisor(assembly()) as s:
            s.health()
            drift = replace(s._observed.owner, instance=("changed",))
            with patch.object(role, "observe", side_effect=[s._observed,replace(s._observed, owner=drift)]):
                with self.assertRaisesRegex(role.Hold, "ASSOCIATION_CHANGED"):
                    s.compare_once()
        self.assertEqual(s.status()["compare_requests"], 1)
        self.assertEqual(s.status()["verified_signatures"], 0)
        self.assertTrue(s.status()["reaped"])
        with self.assertRaisesRegex(role.Hold, "WRONG_STATE"):
            s.compare_once()

    def test_ambiguous_windows_sample_and_close_never_accepted(self):
        self.assertEqual(identity._probe().TOKEN_QUERY, 8)
        class Fixture:
            def __init__(self, fault):
                self.fault = fault
                self.closed = []
                self.ids = iter((51,52))
            def process(self, h):
                return 7,8
            def open(self, h, query):
                return next(self.ids)
            def same(self, a, b):
                return self.fault != "alias"
            def sample(self, h):
                kind = 2 if self.fault == "not-primary" else 1
                key = kind, ("token",), ("logon",), (h if self.fault == "drift" else 2,)
                return key, b"fixture", 0, 1, 0x3000
            def close(self, h):
                self.closed.append(h)
                if h == 52 and self.fault == "close":
                    raise OSError("injected missing ACK")
        for fault in ("not-primary", "drift", "alias", "close"):
            api = Fixture(fault)
            with self.assertRaises((role.Hold,OSError)):
                identity._win_measure(api, 9, 7, 8)
            self.assertEqual(api.closed, [52,51])

    def test_caller_supplied_pid_cannot_replace_owned_process(self):
        with self.assertRaisesRegex(role.Hold, "PROCESS_UNKNOWN"):
            identity.observe(12345)


if __name__ == "__main__":
    if sys.argv[1:] == ["--run-once"]:
        print(json.dumps(run_once()))
    elif sys.argv[1:]:
        raise SystemExit(2)
    else:
        outcome = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(IdentityTests))
        if not outcome.wasSuccessful() or outcome.skipped or outcome.expectedFailures:
            raise SystemExit(1)
        print(json.dumps({"scope":"synthetic_only", "status":"HOLD_UNCOMMISSIONED",
                          "passed":outcome.testsRun, "protected_provider_bound":False,
                          "retry":False, "accepted":False}))
