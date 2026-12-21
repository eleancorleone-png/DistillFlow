"""The dual-retained exact revision is a source for local continuation only."""
from contextlib import contextmanager
import os
import unittest
from unittest.mock import patch

import test_retain_reviewed_revision_result_165 as retained
import test_revision_after_retained_original_163 as fixture
from distillflow import local_verify_result as command
from distillflow.state import canonical

ACTION = "open-reviewed-revision-result"
FLAG = "--continuation-intent-preview"
HOLD = (2, [], "LOCAL_VERIFY_RESULT_HOLD\n")


class DualPinnedContinuation(unittest.TestCase):
    snapshot = retained.RetainReviewedRevisionResult.snapshot
    invoke = retained.RetainReviewedRevisionResult.invoke
    retain = retained.RetainReviewedRevisionResult.retain
    reopen = retained.RetainReviewedRevisionResult.reopen
    approve = retained.RetainReviewedRevisionResult.approve

    def setUp(self):
        with patch.object(fixture, "CHANGE", fixture.CHANGE +
                          b"Inference: never project the inferred token\n"
                          b"Suggestion: never project the suggested token\n"):
            retained.RetainReviewedRevisionResult.setUp(self)

    def preview_args(self):
        return self.base+["--expected-revised-binding-sha256",self.revised_binding,FLAG]

    def test_preview_exact_current_confirmed_context_without_other_payload(self):
        self.assertEqual(self.retain(self.approve)[0],0)
        for path in self.materials.values():
            path.unlink()
        before = self.snapshot()
        code, rows, err = self.invoke(ACTION, self.preview_args())
        self.assertEqual((code,err),(0,""))
        self.assertEqual(rows,[dict(schema="DF-LOCAL-CONTINUATION-INTENT-PREVIEW/1",
                                   status="LOCAL_PREVIEW_ONLY",current="REVISION", binding_sha256=self.revised_binding,
                                   draft_status="UNSENT",local_verdict="LOCAL_CANDIDATE_MATCHED",origin="UNVERIFIED",
                                   verification_scope="BOUNDED_LOCAL_INTEGER_CASES",task_completion="UNKNOWN",
                                   intent=[dict(role="goal",text="revised synthetic work"),
                                           dict(role="confirmed",text="keep the new order")])])
        self.assertLess(len(canonical(rows[0])+b"\n"),16_384)
        self.assertEqual(self.snapshot(),before)
        self.assertEqual(self.reopen(),(0,[retained.EXPECTED_STATUS],""))
        self.assertEqual(self.invoke("open",self.base[:4]+[
            "--continuation-preview","--expected-binding-sha256",self.revised_binding,
            "--include-confirmed-intent"]),HOLD)

    def test_preview_wrong_external_pins_foreign_project_or_flag_refuse(self):
        self.assertEqual(self.retain(self.approve)[0],0)
        before=self.snapshot()
        for index in (3,5,7,9):
            bad=self.preview_args()
            bad[index]=fixture.seed.OTHER if index==3 else "0"*64
            self.assertEqual(self.invoke(ACTION,bad),HOLD)
        self.assertEqual(self.invoke(ACTION,self.preview_args()+[FLAG]),HOLD)
        self.assertEqual(self.snapshot(),before)

    def test_preview_swapped_same_bytes_never_reaches_stdout(self):
        self.assertEqual(self.retain(self.approve)[0],0)
        before=self.snapshot()
        original_read=command._read_revised_record
        for target in (self.past.target,self.past.old_leaf,self.new_leaf):
            calls=[]
            def swap(*args):
                observed=original_read(*args)
                calls.append(True)
                if len(calls)==1:
                    other=self.root.parent/"swap-identical"
                    other.write_bytes(target.read_bytes())
                    os.replace(other,target)
                return observed
            with patch.object(command,"_read_revised_record",side_effect=swap):
                self.assertEqual(self.invoke(ACTION,self.preview_args()),HOLD)
            self.assertEqual(self.snapshot(),before)

    def test_preview_outer_guard_close_fault_does_not_emit(self):
        self.assertEqual(self.retain(self.approve)[0],0)
        before=self.snapshot()
        actual=self.past.guard
        counts=[]
        @contextmanager
        def faulty(*args,**kwargs):
            counts.append(True)
            outer=len(counts)==1
            with actual(*args,**kwargs) as admitted:
                yield admitted
            if outer:
                raise ValueError("synthetic native closing check failed")
        with patch.object(self.past,"guard",new=faulty):
            self.assertEqual(self.invoke(ACTION,self.preview_args()),HOLD)
        self.assertEqual(len(counts),2)
        self.assertEqual(self.snapshot(),before)

