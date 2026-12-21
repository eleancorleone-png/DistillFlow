"""Real original-result/review/revision parsers with portable native boundaries."""
from contextlib import contextmanager, redirect_stderr
from io import StringIO
import json
import os
import unittest
from unittest.mock import patch

import test_local_resume_status_157 as seed
from test_guided_local_verify_retain_159 import PortablePublisherOS
from distillflow import local_draft_revision_review as review
from distillflow import local_verify_result as result
from distillflow import one_local_reviewed_revision as revision
from distillflow import personal_draft_workspace as workspace
from distillflow import selected_task_intent as selection
from distillflow.state import canonical, digest

CHANGE = b"Goal: revised synthetic work\nRequirement: keep the new order\n"
METADATA = {"schema":"DF-LOCAL-REVISED-AFTER-RETAINED-ORIGINAL/1",
            "status":"LOCAL_REVISED_DRAFT_STATUS_ONLY","current":"REVISION","draft_status":"UNSENT",
            "retained_result_scope":"ORIGINAL","revision_result_status":"NOT_RETAINED",
            "task_completion":"UNKNOWN"}


class RevisionAfterOriginal(unittest.TestCase):
    def setUp(self):
        fixture = seed.RetainedResumeStatusTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        self.fixture = fixture
        self.root = fixture.root
        self.source = self.root.parent / "explicitly-selected-revision.txt"
        self.source.write_bytes(CHANGE)
        self.pin = digest(CHANGE)
        self.target = self.root / revision._REVISION
        self.old_leaf = fixture.result
        self.old = self.old_leaf.read_bytes()
        self.binding = fixture.binding
        self.base = ["--directory",str(self.root),"--project-id",seed.PROJECT,
                     "--expected-original-binding-sha256",self.binding]
        self.revised = ["--revised-source",str(self.source),"--revised-source-sha256",self.pin]
        self.output = []
        self.now = 100.
        self.expire_on_read = False
        self.expire_on_close = False
        self.expire_on_stage_read = False

    @contextmanager
    def guard(self, directory, installed, *, personal_draft, expected_entries=None, expected_entry_sets=None):
        self.assertEqual((directory, installed, personal_draft), (str(self.root), self.fixture.installed, True))
        names = frozenset(p.name for p in self.root.iterdir())
        if expected_entry_sets is not None:
            if names not in expected_entry_sets:
                raise ValueError("fixture layout")
            yield seed.SEAL, names
        else:
            if names != expected_entries:
                raise ValueError("fixture layout")
            yield seed.SEAL
            if self.expire_on_close:
                self.expire_on_close = False
                self.now = 161.

    def invoke(self, action, args, reply=None):
        self.output = []
        err = StringIO()
        def chosen(path, installed):
            self.assertEqual((path, installed), (str(self.source), self.fixture.installed))
            return self.source
        original_read = revision._read_pinned
        def read_pinned(*items):
            read = original_read(*items)
            if self.expire_on_read:
                self.expire_on_read = False
                self.now = 161.
            return read
        original_stage_read = workspace._read_file
        def read_stage(path, limit):
            read = original_stage_read(path, limit)
            if self.expire_on_stage_read and path.name.startswith(workspace._PENDING):
                self.expire_on_stage_read = False
                self.now = 161.
            return read
        with patch.object(workspace,"_read_file",side_effect=read_stage), patch.object(
                revision,"_read_pinned",side_effect=read_pinned), patch.object(
                result,"_isolated_windows_entry",return_value=True), patch.object(
                revision,"_isolated_windows_entry",return_value=True), patch.object(
                review,"_selected_path",side_effect=chosen), patch.object(
                selection,"_selected_path",side_effect=chosen), patch.object(
                result,"_line",side_effect=self.output.append), patch.object(
                revision,"_emit",side_effect=lambda row:self.output.append(canonical(row)+b"\n")), patch.object(
                revision,"_read_line",side_effect=reply or (lambda _:None)), patch.object(
                revision,"monotonic",side_effect=lambda:self.now), patch.object(
                revision,"token_hex",return_value="e"*32), patch.object(
                workspace,"os",PortablePublisherOS()), redirect_stderr(err):
            code = result.main([action,*args], installed_root=self.fixture.installed, guard=self.guard)
        return code, [json.loads(row) for row in self.output], err.getvalue()

    def review_pin(self):
        code, out, err = self.invoke("review-retained-original", self.base + self.revised)
        self.assertEqual((code,err),(0,""))
        self.assertEqual(len(out),1)
        report=out[0]
        self.assertEqual(report["status"],"LOCAL_REVISION_AFTER_RETAINED_ORIGINAL_REVIEW")
        self.assertEqual(report["review_sha256"],digest(canonical(report["review"])+b"\n"))
        self.assertFalse(self.target.exists())
        self.assertEqual(self.old_leaf.read_bytes(),self.old)
        return report["review_sha256"]

    def approve(self, remaining):
        self.assertEqual(remaining,60)
        self.assertEqual(len(self.output),1)
        prompt=json.loads(self.output[0])
        self.assertEqual(prompt["status"],"CONFIRM_LOCAL_DRAFT_REVISION")
        self.assertFalse(self.target.exists())
        return prompt["challenge"].encode("ascii")

    def retain(self, pin, reply):
        return self.invoke("revise-retained-original",self.base+self.revised+["--review-sha256",pin],reply)

    def test_actual_review_consent_one_revision_and_fresh_metadata(self):
        pin=self.review_pin()
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        def accept(remaining):
            line=self.approve(remaining)
            project, original, _, _=revision._opened(self.root,seed.SEAL,seed.PROJECT)
            exact = ["DF-PERSONAL-RETAINED-ORIGINAL-REVISION-CONFIRM/1",project,original,self.pin,pin,
                     dict(binding_sha256=self.binding,observed_record_sha256=digest(self.old)),"e"*32]
            self.assertEqual(line,("CONFIRM REVISION " + digest(canonical(exact))).encode("ascii"))
            return line
        code,out,err=self.retain(pin,accept)
        self.assertEqual((code,err),(0,""))
        self.assertEqual(out[-1]["status"],"LOCAL_DRAFT_REVISION_RETAINED")
        self.assertTrue(out[-1]["retained_original_preserved"])
        self.assertEqual({p.name for p in self.root.iterdir()},set(before)|{revision._REVISION})
        self.assertEqual({p.name:p.read_bytes() for p in self.root.iterdir() if p!=self.target},before)
        retained = self.target.read_bytes()
        self.assertEqual(self.retain(pin,self.approve),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.target.read_bytes(),retained)
        self.source.unlink()
        self.assertEqual(self.invoke("open-revised-after-retained",self.base),(0,[METADATA],""))
        self.assertEqual(self.old_leaf.read_bytes(),self.old)
        default=self.base[:4]+["--resume-status","--expected-binding-sha256",self.binding]
        self.assertEqual(self.invoke("open",default),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))

    def test_wrong_binding_or_foreign_project_refuse_before_any_review_or_prompt(self):
        for wrong in (self.base[:5]+["0"*64],self.base[:3]+[seed.OTHER]+self.base[4:]):
            self.assertEqual(self.invoke("review-retained-original",wrong+self.revised),
                             (2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
            self.assertEqual(self.invoke("revise-retained-original",wrong+self.revised+["--review-sha256","1"*64]),
                             (2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertFalse(self.target.exists())
        self.assertEqual(self.old_leaf.read_bytes(),self.old)

    def test_wrong_review_and_decline_do_not_write(self):
        pin=self.review_pin()
        self.assertEqual(self.retain("0"*64,self.approve),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        code,out,err=self.retain(pin,None)
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual([x["status"] for x in out],["CONFIRM_LOCAL_DRAFT_REVISION"])
        self.assertFalse(self.target.exists())
        self.assertEqual(self.old_leaf.read_bytes(),self.old)

    def test_same_bytes_new_old_result_object_after_confirmation_refuses(self):
        pin=self.review_pin()
        def replace(remaining):
            reply=self.approve(remaining)
            replacement=self.source.parent/"replacement-record"
            replacement.write_bytes(self.old)
            os.replace(replacement,self.old_leaf)
            return reply
        code,out,err=self.retain(pin,replace)
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(out[0]["status"],"CONFIRM_LOCAL_DRAFT_REVISION")
        self.assertFalse(self.target.exists())
        self.assertEqual(self.old_leaf.read_bytes(),self.old)

    def test_changed_material_after_confirmation_refuses_and_leaves_old_bytes(self):
        pin=self.review_pin()
        def mutate(remaining):
            reply=self.approve(remaining)
            self.source.write_bytes(CHANGE+b" ")
            return reply
        code,out,err=self.retain(pin,mutate)
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(out[0]["status"],"CONFIRM_LOCAL_DRAFT_REVISION")
        self.assertFalse(self.target.exists())
        self.assertEqual(self.old_leaf.read_bytes(),self.old)

    def test_expiry_during_final_material_reread_stops_before_publish(self):
        pin=self.review_pin()
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        def accept(remaining):
            line=self.approve(remaining)
            self.expire_on_read=True
            return line
        code, out, err=self.retain(pin,accept)
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual([x["status"] for x in out],["CONFIRM_LOCAL_DRAFT_REVISION"])
        self.assertEqual(self.now,161.)
        self.assertFalse(self.target.exists())
        self.assertEqual({p.name:p.read_bytes() for p in self.root.iterdir()},before)

    def test_expiry_while_closing_final_guard_stops_before_publish(self):
        pin=self.review_pin()
        before={p.name:p.read_bytes() for p in self.root.iterdir()}
        def accept(remaining):
            line=self.approve(remaining)
            self.expire_on_close=True
            return line
        code, out, err=self.retain(pin,accept)
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual([x["status"] for x in out],["CONFIRM_LOCAL_DRAFT_REVISION"])
        self.assertEqual(self.now,161.)
        self.assertFalse(self.target.exists())
        self.assertEqual({p.name:p.read_bytes() for p in self.root.iterdir()},before)

    def test_expiry_after_pending_stage_read_is_unknown_without_target_or_replay(self):
        pin=self.review_pin()
        def accept(remaining):
            line=self.approve(remaining)
            self.expire_on_stage_read=True
            return line
        code, out, err=self.retain(pin,accept)
        self.assertEqual((code,err),(2,"LOCAL_VERIFY_RESULT_WRITE_UNKNOWN\n"))
        self.assertEqual([x["status"] for x in out],["CONFIRM_LOCAL_DRAFT_REVISION"])
        self.assertEqual(self.now,161.)
        self.assertFalse(self.target.exists())
        self.assertEqual(self.old_leaf.read_bytes(),self.old)
        self.assertEqual(len(list(self.root.glob(workspace._PENDING+"*"))),1)

    def test_extra_layout_and_unrevised_reopen_refuse(self):
        self.assertEqual(self.invoke("open-revised-after-retained",self.base),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        (self.root/"optional-extra-file.txt").write_bytes(b"unrelated")
        self.assertEqual(self.invoke("review-retained-original",self.base+self.revised),(2,[],"LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.old_leaf.read_bytes(),self.old)


if __name__ == "__main__":
    unittest.main()
