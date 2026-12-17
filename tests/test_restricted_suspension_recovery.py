"""Focused fixed W02/W09 suspension recovery checks (not hosted install proof)."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from distillflow import handoff_review_cli as review
from distillflow.state import FixtureAuthority, State, StateError


class RestrictedSuspensionRecovery(unittest.TestCase):
    def test_actual_materialization_and_no_persisted_authority(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            prompts = []
            before = []
            def confirm(_):
                self.assertFalse((work / "recovered.sqlite").exists())
                before.append(hashlib.sha256((work / "fixture.sqlite").read_bytes()).hexdigest())
                return prompts[0]["confirm"].encode("ascii")
            result = review._run_restore(work, emit=prompts.append, read=confirm)
            copy = work / "recovered.sqlite"
            self.assertTrue(copy.is_file())
            self.assertEqual(result["status"], "RECOVERED_SNAPSHOT")
            self.assertEqual(result["task_original"], review.handoff.PUBLIC_SAMPLE.decode("ascii"))
            self.assertEqual(result["stage_sha256"], prompts[0]["stage_sha256"])
            self.assertFalse(result["execution_eligible"])
            self.assertEqual(before, [hashlib.sha256((work / "fixture.sqlite").read_bytes()).hexdigest()])
            with self.assertRaises(StateError):
                State(copy, FixtureAuthority(), restricted=True)

    def test_cancel_and_wrong_answer_leave_only_source(self):
        for answer in (None, b"CANCEL", b"obsolete"):
            with self.subTest(answer=answer), tempfile.TemporaryDirectory() as directory:
                work = Path(directory).resolve()
                result = review._run_restore(work, emit=lambda _: None, read=lambda _: answer)
                self.assertEqual((result["status"], result["reason"]), ("HOLD", "NOT_CONFIRMED"))
                self.assertEqual({p.name for p in work.iterdir()}, {"fixture.sqlite"})

    def test_occupied_target_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            messages = []
            target = work / "recovered.sqlite"
            def occupy(_):
                target.write_bytes(b"fixed public competing leaf")
                return messages[0]["confirm"].encode("ascii")
            result = review._run_restore(work, emit=messages.append, read=occupy)
            self.assertEqual(result["status"], "HOLD")
            self.assertEqual(target.read_bytes(), b"fixed public competing leaf")
