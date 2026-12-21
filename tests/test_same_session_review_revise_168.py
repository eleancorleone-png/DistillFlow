"""Hosted portable workflow checks; native Windows guards replaced deliberately."""
from contextlib import contextmanager
import json
import os
from unittest.mock import patch

import test_revision_after_retained_original_163 as old
from distillflow import one_local_reviewed_revision as revision
from distillflow import local_verify_result as result
from distillflow.state import digest

ACTION = "review-and-revise-retained-original"
REVIEW = "LOCAL_REVIEWED_REVISION_BEFORE_CONFIRM"
CONFIRM = "CONFIRM_SAME_SESSION_LOCAL_DRAFT_REVISION"


class SameSessionReview(old.RevisionAfterOriginal):
    def combined(self, reply=None, *, args=None, close_error=False, output_error=False, receipt_error=False):
        @contextmanager
        def hold(path):
            self.assertEqual(path, self.source)
            yield
            if close_error:
                raise OSError("synthetic closing fault")

        def emit(wire):
            if output_error:
                raise OSError("synthetic partial display")
            self.output.append(wire)

        def receipt(wire):
            if receipt_error:
                raise OSError("synthetic short final receipt")
            self.output.append(wire)

        with patch.object(result, "_emit_exact_revision_receipt", side_effect=receipt), patch.object(
                revision, "_held_review_source", side_effect=hold), patch.object(
                revision, "_emit_exact", side_effect=emit):
            return self.invoke(ACTION, args if args is not None else self.base+self.revised, reply)

    def accept_combined(self, remaining):
        self.assertEqual(remaining, 60)
        self.assertEqual(len(self.output), 2)
        reviewed, prompt = [json.loads(row) for row in self.output]
        self.assertEqual((reviewed["status"], prompt["status"]), (REVIEW, CONFIRM))
        self.assertEqual(prompt["reviewed_display_sha256"], digest(self.output[0]))
        self.assertEqual(prompt["review_sha256"], reviewed["review_sha256"])
        self.assertEqual(reviewed["draft_status"], "UNSENT")
        self.assertEqual(reviewed["effect"], "SAVE_FIRST_REVISION_ONLY")
        self.assertIn("keep the new order", json.dumps(reviewed["review"]))
        self.assertNotIn("result_sha256", reviewed["review"])
        self.assertFalse(self.target.exists())
        self.assertEqual(self.old_leaf.read_bytes(), self.old)
        return prompt["challenge"].encode("ascii")

    def test_combined_single_confirmation_only_new_leaf(self):
        before = {p.name:p.read_bytes() for p in self.root.iterdir()}
        code, lines, err = self.combined(self.accept_combined)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual([x["status"] for x in lines], [REVIEW, CONFIRM, "LOCAL_DRAFT_REVISION_RETAINED"])
        self.assertEqual({p.name:p.read_bytes() for p in self.root.iterdir() if p != self.target}, before)
        self.assertEqual(self.combined(self.accept_combined), (2, [], "LOCAL_VERIFY_RESULT_HOLD\n"))

    def test_combined_wrong_confirmation_and_eof_make_no_write(self):
        for answer in (None, b"CONFIRM REVISION old"):
            code, lines, err = self.combined(lambda _: answer)
            self.assertEqual((code, err), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
            self.assertEqual([x["status"] for x in lines], [REVIEW, CONFIRM])
            self.assertFalse(self.target.exists())

    def test_combined_refuses_untrusted_pin_or_failed_display_without_prompt(self):
        wrong = self.base[:5]+["0"*64]+self.revised
        extra = self.base+self.revised+["--review-sha256", "1"*64]
        for args in (wrong, extra):
            self.assertEqual(self.combined(self.accept_combined, args=args), (2, [], "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.combined(self.accept_combined, output_error=True),
                         (2, [], "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertFalse(self.target.exists())

    def test_combined_old_record_or_source_same_bytes_new_identity_refused(self):
        for target in (self.old_leaf, self.source, self.root/revision._DRAFT, self.root/revision._PROJECT):
            def swap(_deadline):
                answer = self.accept_combined(_deadline)
                copied = self.root.parent/"other-object"
                copied.write_bytes(target.read_bytes())
                os.replace(copied, target)
                return answer
            code, lines, err = self.combined(swap)
            self.assertEqual((code, err), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
            self.assertEqual([x["status"] for x in lines], [REVIEW, CONFIRM])
            self.assertFalse(self.target.exists())

    def test_combined_late_read_expires_before_write(self):
        def answer(remaining):
            reply = self.accept_combined(remaining)
            self.expire_on_read = True
            return reply
        code, lines, err = self.combined(answer)
        self.assertEqual((code, err), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(len(lines), 2)
        self.assertFalse(self.target.exists())

    def test_combined_staging_uncertainty(self):
        # Expiry discovered by a late staging read after a possible mutation.
        self.expire_on_stage_read = True
        code, lines, err = self.combined(self.accept_combined)
        self.assertEqual((code, err), (2, "LOCAL_VERIFY_RESULT_WRITE_UNKNOWN\n"))
        self.assertEqual(len(lines), 2)
        self.assertFalse(self.target.exists())

    def test_combined_post_effect_close_uncertainty(self):
        code, lines, err = self.combined(self.accept_combined, close_error=True)
        self.assertEqual((code, err), (2, "LOCAL_VERIFY_RESULT_WRITE_UNKNOWN\n"))
        self.assertEqual(len(lines), 2)
        self.assertTrue(self.target.is_file())
        self.assertEqual(self.old_leaf.read_bytes(), self.old)



    def test_combined_post_effect_short_receipt_uncertainty(self):
        code, lines, err = self.combined(self.accept_combined, receipt_error=True)
        self.assertEqual((code, err), (2, "LOCAL_VERIFY_RESULT_WRITE_UNKNOWN\n"))
        self.assertEqual(len(lines), 2)
        self.assertTrue(self.target.is_file())
        self.assertEqual(self.old_leaf.read_bytes(), self.old)
