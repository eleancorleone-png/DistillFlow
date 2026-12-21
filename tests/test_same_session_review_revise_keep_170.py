"""Actual local combined command with synthetic Windows boundaries."""
from contextlib import nullcontext, redirect_stderr
from io import StringIO
import json
import os
import unittest
from unittest.mock import patch

import test_revision_after_retained_original_163 as fixture
from test_guided_local_verify_retain_159 import PortablePublisherOS
from distillflow import (current_offline_draft_verify as evaluator, local_draft_revision_review as materials,
                         local_verify_result as command, one_local_reviewed_revision as revision,
                         personal_draft_workspace as workspace, selected_task_intent as intent)
from distillflow.state import canonical, digest

ACTION = "review-revise-and-keep-result"
REVIEW = "LOCAL_REVIEWED_REVISION_BEFORE_CONFIRM"
ASK_REVISION = "CONFIRM_SAME_SESSION_LOCAL_DRAFT_REVISION"
REVISION_KEPT = "LOCAL_DRAFT_REVISION_RETAINED"
ASK_RESULT = "CONFIRM_KEEP_LOCAL_REVIEWED_REVISION_RESULT"
RESULT_KEPT = "LOCAL_REVIEWED_REVISION_RESULT_KEPT"
RESULT_PENDING = "LOCAL_REVISION_KEPT_RESULT_NOT_RETAINED\n"
RESULT_UNKNOWN = "LOCAL_REVISION_KEPT_RESULT_WRITE_UNKNOWN\n"


class SameSessionReviewKeep(unittest.TestCase):
    def setUp(self):
        self.previous = fixture.RevisionAfterOriginal()
        self.previous.setUp()
        self.addCleanup(self.previous.doCleanups)
        f = self.previous
        self.root, self.source, self.revised, self.old_result = f.root, f.source, f.target, f.old_leaf
        self.kept = self.root / command._REVISED_RESULT_LEAF
        self.material_argv = []
        self.inputs = {str(self.source): self.source}
        self.before = self.snapshot()
        self.before_identity = {p.name: revision._identity(p) for p in self.root.iterdir()}
        self.clock = 100.
        self.delay_after_result_stage = False
        self.mismatch = False
        for role, raw in (("baseline", b"def tally(n):\n    return n + 7\n"),
                          ("proposal", canonical({"before":"n + 7","after":"n + 2"})),
                          ("policy", canonical({"schema":"DF-INTEGER-REVIEW/1","target":"tally",
                                               "signature":["n"],"cases":[{"inputs":[3],"expected":5}]}))):
            fpath = self.root.parent / f"{role}.txt"
            fpath.write_bytes(raw)
            self.inputs[str(fpath)] = fpath
            self.material_argv.extend(["--"+role,str(fpath),"--"+role+"-sha256",digest(raw)])
        self.args = f.base + f.revised + self.material_argv

    def snapshot(self):
        return {p.name:p.read_bytes() for p in self.root.iterdir()}

    def assert_originals(self):
        for name, raw in self.before.items():
            self.assertEqual((self.root/name).read_bytes(), raw)
            self.assertEqual(revision._identity(self.root/name), self.before_identity[name])

    def emit(self, raw):
        self.output.append(raw)

    def invoke(self, action=ACTION, argv=None, rev=None, keep=None, *, fail_emit=None, swap=None):
        f = self.previous
        err = StringIO()
        self.output = []
        def choose(raw, installed):
            self.assertEqual(installed, f.fixture.installed)
            return self.inputs[raw]
        def receipt(wire):
            if fail_emit == "first":
                raise OSError("first receipt loss")
            self.emit(wire)
            if swap == "revision":
                other = self.root.parent/"different-object-same-revision"
                other.write_bytes(self.revised.read_bytes())
                os.replace(other, self.revised)
        def report(wire):
            if fail_emit == "second" and json.loads(wire).get("status") == RESULT_KEPT:
                raise OSError("second receipt loss")
            self.emit(wire)
        original_stage_read = workspace._read_file
        def stage_read(path, limit):
            result = original_stage_read(path, limit)
            if self.delay_after_result_stage and self.revised.exists() and path.name.startswith(workspace._PENDING):
                self.clock = 161.
            return result
        with patch.object(command,"_isolated_windows_entry",return_value=True), patch.object(
                revision,"_isolated_windows_entry",return_value=True), patch.object(
                evaluator,"_isolated_windows_entry",return_value=True), patch.object(
                intent,"_selected_path",side_effect=choose), patch.object(
                materials,"_selected_path",side_effect=choose), patch.object(
                revision,"_held_review_source",side_effect=lambda _:nullcontext()), patch.object(
                workspace,"os",PortablePublisherOS()), patch.object(
                workspace,"_read_file",side_effect=stage_read), patch.object(
                command,"_line",side_effect=report), patch.object(
                revision,"_emit_exact",side_effect=self.emit), patch.object(
                command,"_emit_exact_revision_receipt",side_effect=receipt), patch.object(
                revision,"_read_line",side_effect=rev or self.confirm_revision), patch.object(
                command,"_read_line",side_effect=keep or self.confirm_keep), patch.object(
                command,"monotonic",side_effect=lambda:self.clock), patch.object(
                revision,"monotonic",side_effect=lambda:self.clock), redirect_stderr(err):
            code = command.main([action,*(self.args if argv is None else argv)],
                                installed_root=f.fixture.installed, guard=f.guard)
        return code, [json.loads(row) for row in self.output], err.getvalue()

    def confirm_revision(self, remain):
        self.assertEqual(remain, 60.)
        shown, prompt = [json.loads(line) for line in self.output]
        self.assertEqual((shown["status"],prompt["status"]), (REVIEW, ASK_REVISION))
        self.assertEqual(prompt["reviewed_display_sha256"], digest(self.output[0]))
        self.assertEqual(self.snapshot(), self.before)
        return prompt["challenge"].encode("ascii")

    def confirm_keep(self, remain):
        self.assertEqual(remain, 60.)
        records = [json.loads(line) for line in self.output]
        self.assertEqual([x["status"] for x in records],
                         [REVIEW, ASK_REVISION, REVISION_KEPT,
                          "LOCAL_CANDIDATE_MISMATCH" if self.mismatch else "LOCAL_CANDIDATE_MATCHED", ASK_RESULT])
        self.assertTrue(self.revised.exists())
        self.assertFalse(self.kept.exists())
        self.assert_originals()
        return ("CONFIRM KEEP "+records[-1]["challenge"]).encode("ascii")

    def test_positive_two_confirmations_one_each_and_readback(self):
        code, rows, err = self.invoke()
        self.assertEqual((code,err),(0,""))
        self.assertEqual(rows[-1], dict(status=RESULT_KEPT, project_id=rows[2]["project_id"]))
        self.assert_originals()
        self.assertEqual(set(self.snapshot()) - set(self.before), {self.revised.name,self.kept.name})
        review_pin = rows[2]["review_sha256"]
        binding = rows[3]["binding_sha256"]
        for p in self.inputs.values():
            p.unlink()
        c, read, err = self.invoke("open-reviewed-revision-result", self.previous.base+
                                    ["--expected-review-sha256",review_pin,"--expected-revised-binding-sha256",binding])
        self.assertEqual((c,err),(0,""))
        self.assertEqual((read[0]["revised_result_binding"],read[0]["task_completion"]),("MATCH","UNKNOWN"))

    def test_opt_in_reopen_bindings_group_exact_existing_values(self):
        code, rows, err = self.invoke(argv=self.args + ["--include-reopen-bindings"])
        self.assertEqual((code, err), (0, ""))
        bundle = dict(original_binding_sha256=self.previous.base[5],
                      review_sha256=rows[2]["review_sha256"],
                      revised_binding_sha256=rows[3]["binding_sha256"])
        self.assertEqual(rows[-1], dict(status=RESULT_KEPT, project_id=rows[2]["project_id"],
                                       reopen_bindings=bundle))
        self.assertTrue(all("reopen_bindings" not in row for row in rows[:-1]))
        self.assert_originals()
        after = self.snapshot()
        args = self.previous.base + ["--expected-review-sha256", bundle["review_sha256"],
                                      "--expected-revised-binding-sha256", bundle["revised_binding_sha256"]]
        code, rows, err = self.invoke("open-reviewed-revision-result", args)
        self.assertEqual((code, rows[0]["revised_result_binding"], err), (0, "MATCH", ""))
        args[-1] = "0" * 64
        self.assertEqual(self.invoke("open-reviewed-revision-result", args),
                         (2, [], "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.snapshot(), after)

    def test_opt_in_requires_single_trailing_flag_before_any_effect(self):
        flag = "--include-reopen-bindings"
        for args in ([flag] + self.args, self.args + [flag, flag]):
            self.assertEqual(self.invoke(argv=args), (2, [], "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.snapshot(), self.before)

    def test_opt_in_decline_does_not_issue_reopen_bindings(self):
        code, rows, err = self.invoke(argv=self.args + ["--include-reopen-bindings"],
                                      keep=lambda _:None)
        self.assertEqual((code, err), (2, RESULT_PENDING))
        self.assertTrue(all("reopen_bindings" not in row for row in rows))
        self.assertFalse(self.kept.exists())

    def test_opt_in_lost_ack_is_unknown_and_never_replayed(self):
        args = self.args + ["--include-reopen-bindings"]
        code, rows, err = self.invoke(argv=args, fail_emit="second")
        self.assertEqual((code, err), (2, RESULT_UNKNOWN))
        self.assertTrue(all("reopen_bindings" not in row for row in rows))
        self.assertTrue(self.kept.exists())
        after = self.snapshot()
        self.assertEqual(self.invoke(argv=args), (2, [], "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.snapshot(), after)

    def test_interrupt_after_guarded_publish_before_opt_in_ack_is_unknown(self):
        args = self.args + ["--include-reopen-bindings"]
        publish = command._publish

        def interrupt(root, leaf, *a, **kw):
            result = publish(root, leaf, *a, **kw)
            if leaf == command._REVISED_RESULT_LEAF:
                raise KeyboardInterrupt
            return result

        with patch.object(command, "_publish", side_effect=interrupt):
            code, rows, err = self.invoke(argv=args)
        self.assertEqual((code, err), (2, RESULT_UNKNOWN))
        self.assertTrue(all("reopen_bindings" not in row for row in rows))
        self.assertTrue(self.kept.exists())
        self.assert_originals()

    def test_first_refusal_and_malformed_material_flags_no_effect(self):
        bad = self.args.copy()
        bad[-1] = "malformed"
        self.assertEqual(self.invoke(argv=bad), (2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        code, rows, err = self.invoke(rev=lambda _:None)
        self.assertEqual((code,err), (2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual([x["status"] for x in rows], [REVIEW, ASK_REVISION])
        self.assertEqual(self.snapshot(), self.before)

    def test_first_commit_receipt_lost_never_starts_verification(self):
        code, rows, err = self.invoke(fail_emit="first")
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_WRITE_UNKNOWN\n"))
        self.assertEqual([x["status"] for x in rows],[REVIEW,ASK_REVISION])
        self.assertTrue(self.revised.exists())
        self.assertFalse(self.kept.exists())
        self.assert_originals()

    def test_same_bytes_new_revision_before_verdict_refuses(self):
        code, rows, err = self.invoke(swap="revision")
        self.assertEqual((code,err),(2,RESULT_PENDING))
        self.assertEqual([x["status"] for x in rows],[REVIEW,ASK_REVISION,REVISION_KEPT])
        self.assertFalse(self.kept.exists())
        self.assert_originals()

    def test_second_decline_leaves_revision_and_no_result(self):
        code, rows, err = self.invoke(keep=lambda _:None)
        self.assertEqual((code,err),(2,RESULT_PENDING))
        self.assertEqual(rows[-1]["status"],ASK_RESULT)
        self.assertTrue(self.revised.exists())
        self.assertFalse(self.kept.exists())
        self.assert_originals()

    def test_second_verification_with_wrong_pin_keeps_only_revision(self):
        bad = self.args.copy()
        bad[-1] = "0"*64
        code, rows, err = self.invoke(argv=bad)
        self.assertEqual((code,err),(2,RESULT_PENDING))
        self.assertEqual(rows[-1]["status"],REVISION_KEPT)
        self.assertTrue(self.revised.exists())
        self.assertFalse(self.kept.exists())

    def test_second_deadline_expiry_no_result(self):
        def late(remain):
            reply = self.confirm_keep(remain)
            self.clock = 161.
            return reply
        self.assertEqual(self.invoke(keep=late)[::2],(2,RESULT_PENDING))
        self.assertTrue(self.revised.exists())
        self.assertFalse(self.kept.exists())

    def test_second_unknown_before_rename_keeps_pending_and_does_not_repeat(self):
        def uncertainty(remain):
            reply = self.confirm_keep(remain)
            self.delay_after_result_stage = True
            return reply
        code, rows, err = self.invoke(keep=uncertainty)
        self.assertEqual((code,err),(2,RESULT_UNKNOWN))
        self.assertEqual(rows[-1]["status"],ASK_RESULT)
        self.assertEqual(len(list(self.root.glob(workspace._PENDING+"*"))),1)
        self.assertFalse(self.kept.exists())

    def test_second_lost_receipt_unknown_despite_actual_result(self):
        code, rows, err = self.invoke(fail_emit="second")
        self.assertEqual((code,err),(2,RESULT_UNKNOWN))
        self.assertEqual(rows[-1]["status"],ASK_RESULT)
        self.assertTrue(self.kept.exists())
        self.assert_originals()

    def test_kept_mismatch_still_emits_ack_and_exit_3(self):
        self.mismatch = True
        p = self.inputs[self.material_argv[5]]
        raw = canonical({"before":"n + 7","after":"n + 3"})
        p.write_bytes(raw)
        args = self.args.copy()
        args[17] = digest(raw)
        code, rows, err = self.invoke(argv=args + ["--include-reopen-bindings"])
        self.assertEqual((code,err),(3,""))
        self.assertEqual(rows[3]["status"], "LOCAL_CANDIDATE_MISMATCH")
        self.assertEqual(rows[-1]["status"], RESULT_KEPT)
        self.assertEqual(rows[-1]["reopen_bindings"]["revised_binding_sha256"], rows[3]["binding_sha256"])
        self.assertTrue(self.kept.exists())


    def test_same_bytes_new_revision_after_result_prompt_refuses(self):
        def replace(remaining):
            reply = self.confirm_keep(remaining)
            other = self.root.parent/"replacement-after-result-prompt"
            other.write_bytes(self.revised.read_bytes())
            os.replace(other, self.revised)
            return reply
        code, rows, err = self.invoke(keep=replace)
        self.assertEqual((code,err),(2,RESULT_PENDING))
        self.assertEqual(rows[-1]["status"],ASK_RESULT)
        self.assertFalse(self.kept.exists())
        self.assert_originals()
