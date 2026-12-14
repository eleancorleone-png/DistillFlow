"""Foreground refusal and injected negatives only: not a LocalService run."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_file_localservice as entry
from file_role_identity import _Principal, WorkerPair
import file_supervisor_r10 as role
from test_file_terminal_r1 import TerminalTest


class ServiceTests(unittest.TestCase):
    def test_foreground_refusal_has_no_partial_receipt_or_scratch(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, TEMP=tmp, TMP=tmp, TMPDIR=tmp)
            for args, code in (([], 3), (["--unexpected"], 2)):
                result = subprocess.run([sys.executable, "-B", "-I", "-S", entry.__file__, *args],
                                        env=env, cwd=tmp, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15)
                self.assertEqual(result.returncode, code)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_unconfirmed_owner_never_enters_fixture(self):
        with patch.object(entry, "current_owner", side_effect=role.Hold), \
                patch.object(entry, "run_once") as start:
            with self.assertRaises(role.Hold):
                entry.execute()
            start.assert_not_called()

    def test_system_networkservice_and_nonzero_session_refused(self):
        for rid, session in ((18,0),(20,0),(19,1)):
            sid = bytes.fromhex("0101000000000005") + rid.to_bytes(4,"little")
            owner = _Principal(sha256(sid).digest(), (None,None,session))
            with self.assertRaisesRegex(role.Hold, "NOT_LOCALSERVICE"):
                entry._require_service(owner)

    def test_scratch_fallback_rejected(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, TEMP=tmp, TMP=tmp):
            with self.assertRaisesRegex(role.Hold, "SCRATCH"):
                entry._scratch()

    def test_wrong_owner_or_child_session_never_receives_assembly(self):
        case = TerminalTest()
        case.setUp()
        first = _Principal(b"fixture", (None,None,0))
        changed = replace(first, instance=(None,None,2))
        for actual, worker in ((changed,changed),(first,changed)):
            pair = WorkerPair("win32_token_user",actual,worker)
            s = role.SyntheticFileSupervisor(case.assembly, expected_owner=first)
            with patch.object(role,"observe",return_value=pair):
                with self.assertRaisesRegex(role.Hold, "SERVICE_OWNER_CHANGED"):
                    s.start()
            self.assertTrue(s.status()["reaped"])
            self.assertEqual(s.status()["compare_requests"], 0)

    def test_final_owner_change_suppresses_receipt(self):
        with patch.object(entry, "current_owner", side_effect=[object(),object()]), \
                patch.object(entry, "_scratch"), patch.object(entry, "run_once", return_value={}):
            with self.assertRaisesRegex(role.Hold, "ASSOCIATION"):
                entry.execute()


if __name__ == "__main__":
    if sys.argv[1:]:
        raise SystemExit(2)
    outcome = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(ServiceTests))
    if not outcome.wasSuccessful() or outcome.skipped or outcome.expectedFailures:
        raise SystemExit(1)
    print(json.dumps({"passed":outcome.testsRun,"scope":"synthetic_only","status":"HOLD_UNCOMMISSIONED",
                      "accepted":False,"protected_provider_bound":False,"retry":False,
                      "localservice":False,"foreground_refused":True}))
