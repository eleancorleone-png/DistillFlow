"""True serialized 163 → 165 protocol with portable guard/chooser and atomic-effect stand-in."""
from contextlib import redirect_stderr
from io import StringIO
import json
import os
import unittest
from unittest.mock import patch

import test_revision_after_retained_original_163 as fixture
from test_guided_local_verify_retain_159 import PortablePublisherOS
from distillflow import local_verify_result as command
from distillflow import local_draft_revision_review as material_selection
from distillflow import current_offline_draft_verify as evaluator
from distillflow import one_local_reviewed_revision as revision
from distillflow import personal_draft_workspace as workspace
from distillflow.state import canonical, digest

EXPECTED_STATUS = {"schema":"DF-LOCAL-RETAINED-REVISION-STATUS/1",
                   "status":"LOCAL_RETAINED_REVISION_STATUS_ONLY","current":"REVISION","draft_status":"UNSENT",
                   "original_result_scope":"ORIGINAL","revised_result_binding":"MATCH","task_completion":"UNKNOWN"}


class RetainReviewedRevisionResult(unittest.TestCase):
    def setUp(self):
        self.past = fixture.RevisionAfterOriginal()
        self.past.setUp()
        self.addCleanup(self.past.doCleanups)
        self.review_pin = self.past.review_pin()
        self.assertEqual(self.past.retain(self.review_pin,self.past.approve)[0],0)
        self.past.source.unlink()
        self.root = self.past.root
        self.output = []
        self.old_bytes = self.past.old_leaf.read_bytes()
        self.old_revision = self.past.target.read_bytes()
        self.new_leaf = self.root / command._REVISED_RESULT_LEAF
        self.initial = self.snapshot()
        self.base = [*self.past.base,"--expected-review-sha256",self.review_pin]
        self.roles = []
        self.material_args = []
        self.materials = {}
        self.now = 100.
        for role, raw in (("baseline",b"def tally(n):\n    return n + 7\n"),
                          ("proposal",canonical({"before":"n + 7","after":"n + 2"})),
                          ("policy",canonical({"schema":"DF-INTEGER-REVIEW/1","target":"tally",
                                               "signature":["n"],"cases":[{"inputs":[3],"expected":5}]}))):
            file = self.root.parent/f"external-{role}.txt"
            file.write_bytes(raw)
            self.materials[role] = file
            self.roles.append((role,digest(raw)))
            self.material_args.extend(["--"+role,str(file),"--"+role+"-sha256",digest(raw)])
        self.snapshot_revision = command._current_snapshot(self.root,fixture.seed.SEAL,fixture.seed.PROJECT,
                                                            revision._EXTENDED)
        self.revised_binding = command._binding_sha256(self.snapshot_revision,self.roles)
        self.expire_after_pending_read = False

    def snapshot(self):
        return {p.name:p.read_bytes() for p in self.root.iterdir()}

    def invoke(self, action, argv, consent=None):
        err = StringIO()
        self.output=[]
        def select(path, installed):
            self.assertEqual(installed,self.past.fixture.installed)
            file = self.root.parent / os.path.basename(path)
            if str(file) != path or file not in self.materials.values():
                raise ValueError("not an admitted synthetic material")
            return file
        raw_stage_read = workspace._read_file
        def read_stage(path, limit):
            facts = raw_stage_read(path,limit)
            if self.expire_after_pending_read and path.name.startswith(workspace._PENDING):
                self.expire_after_pending_read = False
                self.now = 161.
            return facts
        with patch.object(command,"_isolated_windows_entry",return_value=True), patch.object(
                evaluator,"_isolated_windows_entry",return_value=True), patch.object(
                material_selection,"_selected_path",side_effect=select), patch.object(
                workspace,"os",PortablePublisherOS()), patch.object(
                workspace,"_read_file",side_effect=read_stage), patch.object(
                command,"_line",side_effect=self.output.append), patch.object(
                command,"_read_line",side_effect=consent or (lambda _:None)), patch.object(
                command,"monotonic",side_effect=lambda:self.now), patch.object(
                command,"token_hex",return_value="a"*64), redirect_stderr(err):
            code = command.main([action,*argv],installed_root=self.past.fixture.installed,guard=self.past.guard)
        return code,[json.loads(line) for line in self.output],err.getvalue()

    def retain(self, consent=None, args=None):
        return self.invoke("retain-reviewed-revision",self.base+self.material_args if args is None else args,consent)

    def reopen(self, binding=None):
        return self.invoke("open-reviewed-revision-result",self.base+
                           ["--expected-revised-binding-sha256",binding or self.revised_binding])

    def approve(self, remaining):
        self.assertEqual(remaining,60)
        self.assertEqual(len(self.output),2)
        verdict,prompt=map(json.loads,self.output)
        self.assertEqual(verdict["status"],"LOCAL_CANDIDATE_MATCHED")
        self.assertEqual(verdict["current"],"REVISION")
        self.assertEqual(verdict["binding_sha256"],self.revised_binding)
        challenge=digest(canonical([command._REVISED_ENVELOPE,self.past.binding,digest(self.old_bytes),
                                     self.review_pin,self.snapshot_revision,self.roles,digest(self.output[0]),"a"*64]))
        self.assertEqual(prompt,dict(status="CONFIRM_KEEP_LOCAL_REVIEWED_REVISION_RESULT",
                                     project_id=fixture.seed.PROJECT,challenge=challenge))
        self.assertEqual(self.snapshot(),self.initial)
        return f"CONFIRM KEEP {challenge}".encode("ascii")

    def test_keep_revision_only_and_reopen_fixed_metadata(self):
        self.assertEqual(self.reopen(),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        code,rows,err=self.retain(self.approve)
        self.assertEqual((code,err),(0,""))
        self.assertEqual(rows[-1]["status"],"LOCAL_REVIEWED_REVISION_RESULT_KEPT")
        after=self.snapshot()
        self.assertEqual({k:v for k,v in after.items() if k != self.new_leaf.name},self.initial)
        envelope=json.loads(self.new_leaf.read_bytes())
        self.assertEqual(envelope["original_record_sha256"],digest(self.old_bytes))
        self.assertEqual(envelope["review_sha256"],self.review_pin)
        self.assertEqual(envelope["workspace"],self.snapshot_revision)
        self.assertEqual(envelope["result"],rows[0])
        self.assertEqual(self.retain(self.approve),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        # Readback does not reopen or recalculate any original material input.
        for p in self.materials.values():
            p.unlink()
        self.assertEqual(self.reopen(),(0,[EXPECTED_STATUS],""))
        self.assertEqual(self.reopen("0"*64),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        for action,args in (("open",self.base[:4]),("open-revised-after-retained",self.base[:6])):
            self.assertEqual(self.invoke(action,args),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.snapshot(),after)

    def test_bad_original_review_or_material_pins_refuse_before_verdict(self):
        args=self.base+self.material_args
        for index in (5,7,len(args)-1):
            bad=args.copy()
            bad[index]="0"*64
            self.assertEqual(self.retain(self.approve,bad),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.snapshot(),self.initial)

    def test_decline_leaves_original_and_revision_unchanged(self):
        code,rows,err=self.retain()
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual([r["status"] for r in rows],
                         ["LOCAL_CANDIDATE_MATCHED","CONFIRM_KEEP_LOCAL_REVIEWED_REVISION_RESULT"])
        self.assertEqual(self.snapshot(),self.initial)

    def test_after_prompt_replaced_original_same_bytes_refuses(self):
        def replace(remaining):
            response=self.approve(remaining)
            swapped=self.root.parent/"copy.json"
            swapped.write_bytes(self.old_bytes)
            os.replace(swapped,self.past.old_leaf)
            return response
        code,rows,err=self.retain(replace)
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(len(rows),2)
        self.assertEqual(self.snapshot(),self.initial)

    def test_after_prompt_revised_snapshot_or_material_changes_refuse(self):
        for changing in (self.past.target,self.materials["proposal"]):
            raw=changing.read_bytes()
            def change(remaining):
                response=self.approve(remaining)
                changing.write_bytes(raw+b" ")
                return response
            code,rows,err=self.retain(change)
            self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
            self.assertEqual(len(rows),2)
            self.assertFalse(self.new_leaf.exists())
            self.assertEqual(self.past.old_leaf.read_bytes(),self.old_bytes)
            changing.write_bytes(raw)

    def test_expired_and_pending_stage_unknown_are_distinct_and_never_retry(self):
        def late(remaining):
            response=self.approve(remaining)
            self.now=161.
            return response
        self.assertEqual(self.retain(late)[::2],(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.snapshot(),self.initial)
        self.now=100.
        def during_stage(remaining):
            response=self.approve(remaining)
            self.expire_after_pending_read=True
            return response
        self.assertEqual(self.retain(during_stage)[::2],(2,"LOCAL_VERIFY_RESULT_WRITE_UNKNOWN\n"))
        self.assertFalse(self.new_leaf.exists())
        self.assertEqual(len(list(self.root.glob(workspace._PENDING+"*"))),1)
        self.assertEqual({p.name:p.read_bytes() for p in self.root.iterdir()
                          if not p.name.startswith(workspace._PENDING)},self.initial)

    def test_reopen_refuses_wrong_old_or_review_pin_and_same_bytes_replacement_during_read(self):
        self.assertEqual(self.retain(self.approve)[0],0)
        for index in (5,7):
            args=self.base.copy()
            args[index]="0"*64
            self.assertEqual(self.invoke("open-reviewed-revision-result",args+
                                         ["--expected-revised-binding-sha256",self.revised_binding]),
                             (2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        actual=command._read_revised_record
        calls=[]
        def read_and_replace(*args):
            value=actual(*args)
            calls.append(True)
            if len(calls)==1:
                copy=self.root.parent/"duplicate-revised-record"
                copy.write_bytes(self.new_leaf.read_bytes())
                os.replace(copy,self.new_leaf)
            return value
        with patch.object(command,"_read_revised_record",side_effect=read_and_replace):
            self.assertEqual(self.reopen(),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(len(calls),2)

    def test_tampered_revised_record_fails_closed_even_with_right_external_pins(self):
        self.assertEqual(self.retain(self.approve)[0],0)
        doc=json.loads(self.new_leaf.read_bytes())
        doc["original_record_sha256"]="0"*64
        self.new_leaf.write_bytes(canonical(doc))
        self.assertEqual(self.reopen(),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))


if __name__ == "__main__":
    unittest.main()
