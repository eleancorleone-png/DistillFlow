"""Focused fixed W02/W09 suspension recovery checks (not hosted install proof)."""
from contextlib import closing
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import handoff_review_cli as review
from distillflow.state import FixtureAuthority, Session, State, StateError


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

    def test_revoked_current_authority_refuses_exact_answer(self):
        actor = Session("fixture-owner", "fixture-w09")
        authority = FixtureAuthority()
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            prompts = []
            before = []
            def revoke(_):
                before.append((work / "fixture.sqlite").read_bytes())
                authority.set_grant(actor)
                self.assertFalse(authority.permits(actor, "read"))
                self.assertFalse(authority.permits(actor, "backup"))
                return prompts[0]["confirm"].encode("ascii")
            with patch.object(review, "FixtureAuthority", return_value=authority):
                with patch.object(review.recovery, "restore_backup",
                                  wraps=review.recovery.restore_backup) as restore:
                    result = review._run_restore(work, emit=prompts.append, read=revoke)
            restore.assert_not_called()
            self.assertEqual(result["status"], "HOLD")
            self.assertEqual({p.name for p in work.iterdir()}, {"fixture.sqlite"})
            self.assertEqual(before, [(work / "fixture.sqlite").read_bytes()])

    def test_controlled_non_suspended_reader_results_refuse_before_restore(self):
        # Inject only the reader's observed outcome; these are not real dispatches,
        # simulated W05 results or tests of W09 producing those outcomes.
        for blocked in ("HOLD_NO_REPLAY", "UNKNOWN", "FIXTURE_CONTINUED"):
            with self.subTest(blocked=blocked), tempfile.TemporaryDirectory() as directory:
                work = Path(directory).resolve()
                prompts = []
                actual_progress = review._progress
                count = 0

                def observed(*args, **kwargs):
                    nonlocal count
                    count += 1
                    actual = actual_progress(*args, **kwargs)
                    return actual if count == 1 else {**actual, "status": blocked}

                def confirm(_):
                    return prompts[0]["confirm"].encode("ascii")

                with patch.object(review, "_progress", side_effect=observed):
                    with patch.object(review.recovery, "restore_backup",
                                      wraps=review.recovery.restore_backup) as restore:
                        result = review._run_restore(work, emit=prompts.append, read=confirm)
                self.assertEqual(count, 2)
                restore.assert_not_called()
                self.assertEqual(result["status"], "HOLD")
                self.assertEqual({p.name for p in work.iterdir()}, {"fixture.sqlite"})

    def test_exact_bytes_at_replaced_source_identity_refuse_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            source = work / "fixture.sqlite"
            prompts = []
            def replace_source(_):
                import os
                old = source.lstat()
                content = source.read_bytes()
                replacement = work / "replacement.sqlite"
                replacement.write_bytes(content)
                replacement.replace(source)
                self.assertFalse(os.path.samestat(old, source.lstat()))
                self.assertEqual(source.read_bytes(), content)
                return prompts[0]["confirm"].encode("ascii")
            with patch.object(review.recovery, "restore_backup",
                              wraps=review.recovery.restore_backup) as restore:
                reply = review._run_restore(work, emit=prompts.append, read=replace_source)
            restore.assert_not_called()
            self.assertEqual(reply["status"], "HOLD")
            self.assertEqual({p.name for p in work.iterdir()}, {"fixture.sqlite"})

    def test_same_live_product_copy_rejects_writer_and_w09_reader(self):
        actor = Session("fixture-owner", "fixture-w09")
        authority = FixtureAuthority()
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory).resolve()
            prompts = []
            def confirm(_):
                return prompts[0]["confirm"].encode("ascii")
            with patch.object(review, "FixtureAuthority", return_value=authority):
                result = review._run_restore(work, emit=prompts.append, read=confirm)
            self.assertEqual(result["status"], "RECOVERED_SNAPSHOT")
            copy = work / "recovered.sqlite"
            before = copy.read_bytes()
            # Give this synthetic authority an effective write grant only in
            # the test to show the restricted store still fences off writes.
            authority.set_grant(actor, read=True, backup=True, write=True)
            with closing(State(copy, authority, restricted=True)) as view:
                self.assertEqual(view.read_artifact(actor, review._ARTIFACT),
                                 review.handoff.PUBLIC_SAMPLE)
                with self.assertRaises(StateError):
                    view.create_project(actor)
                with self.assertRaises(StateError):
                    review.handoff.status(view, actor, task_id=review._TASK,
                                          expected_stage_sha256=result["stage_sha256"])
            self.assertEqual(before, copy.read_bytes())
