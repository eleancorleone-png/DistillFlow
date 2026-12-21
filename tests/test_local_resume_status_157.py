"""Real serialized retained input/production parser; simulated Windows boundary."""
from base64 import b64encode
from contextlib import contextmanager, redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import local_verify_result as unit
from distillflow import personal_draft_workspace as ws
from distillflow import selected_task_intent as intent
from distillflow.state import canonical, digest


PROJECT = "d0abc111-5613-4980-a448-25f410ac2299"
OTHER = "30bee111-9876-4abc-8899-25f410ac2300"
SEAL = "synthetic-root-binding"
TASK = b"Goal: private-fixture-goal\nRequirement: private-fixture-requirement\n"
EXPECTED = b'{"draft_status":"UNSENT","retained_result_binding":"MATCH","schema":"DF-LOCAL-RESUME-STATUS/1","status":"LOCAL_RESUME_STATUS_ONLY","task_completion":"UNKNOWN"}\n'


class RetainedResumeStatusTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(prefix="df157-")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve(strict=True) / "private-fixture-project"
        self.installed = self.root.parent / "synthetic-installed-root"
        self.root.mkdir()
        project = dict(schema=ws._PROJECT_SCHEMA, root_binding=SEAL, project_id=PROJECT)
        pin = digest(TASK)
        capsule = canonical(intent._draft_capsule(TASK, pin, intent._prepare_raw(TASK, pin)))
        original = dict(project, schema=ws._DRAFT_SCHEMA, wire_b64=b64encode(capsule).decode("ascii"),
                        wire_size=len(capsule), wire_sha256=digest(capsule))
        (self.root / ws._PROJECT).write_bytes(canonical(project))
        (self.root / ws._DRAFT).write_bytes(canonical(original))
        snapshot, _, _ = unit._read_current(self.root, SEAL, PROJECT, unit._BASE)
        roles = [[role, str(index) * 64] for index, role in enumerate(unit._PROPOSAL_ROLES, 1)]
        self.binding = unit._binding_sha256(snapshot, roles)
        self.result = self.root / unit._LEAF
        tally = dict(matched=1, mismatch=0)
        case = dict(actual=2, status="matched")
        result = dict(unit._SAFETY, schema=unit._RESULT, scope=unit._SCOPE, origin="UNVERIFIED",
                      current="ORIGINAL", project_id=PROJECT, binding_sha256=self.binding,
                      status="LOCAL_CANDIDATE_MATCHED",
                      comparison=dict(cases=[dict(number=1, expected=2, baseline=case, candidate=case)],
                                      baseline_totals=tally, candidate_totals=tally))
        envelope = dict(schema=unit._ENVELOPE, workspace=snapshot, roles=roles, result=result,
                        result_sha256=digest(canonical(result) + b"\n"))
        self.result.write_bytes(canonical(envelope))
        self.options = ["open", "--directory", str(self.root), "--project-id", PROJECT]
        self.tail = ["--resume-status", "--expected-binding-sha256", self.binding]
        self.guard_calls = 0
        self.on_recheck = None
        self.outer_exit = None

    @contextmanager
    def guard(self, raw, installed, *, personal_draft, expected_entry_sets=None, expected_entries=None):
        self.assertTrue(personal_draft)
        self.assertEqual(Path(raw), self.root)
        self.assertEqual(installed, self.installed)
        self.guard_calls += 1
        if self.guard_calls == 2 and self.on_recheck:
            self.on_recheck()
        leaves = frozenset(p.name for p in self.root.iterdir())
        if expected_entry_sets is not None:
            if leaves not in expected_entry_sets:
                raise ValueError("private fixture path")
            yield SEAL, leaves
            if self.outer_exit:
                self.outer_exit()
        else:
            self.assertEqual(leaves, expected_entries)
            yield SEAL

    def invoke(self, *, tail=None, options=None):
        emitted = []
        stderr = StringIO()
        self.guard_calls = 0
        with patch.object(unit, "_isolated_windows_entry", return_value=True), patch.object(
                unit, "_line", side_effect=emitted.append), patch.object(
                unit, "_evaluate", side_effect=AssertionError("unexpected evaluator")), patch.object(
                unit, "_publish", side_effect=AssertionError("unexpected write")), redirect_stderr(stderr):
            code = unit.main((self.options if options is None else options) +
                             (self.tail if tail is None else tail),
                             installed_root=self.installed, guard=self.guard)
        return code, b"".join(emitted), stderr.getvalue()

    def hold(self, **kw):
        self.assertEqual(self.invoke(**kw), (2, b"", "LOCAL_VERIFY_RESULT_HOLD\n"))

    def test_exact_fixed_stdout_rechecks_and_never_mutates(self):
        before = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.iterdir()}
        self.assertEqual(self.invoke(), (0, EXPECTED, ""))
        self.assertEqual(self.guard_calls, 2)
        self.assertEqual({p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.iterdir()}, before)

    def test_wrong_missing_malformed_and_incompatible_options(self):
        for rejected in [["--resume-status"], ["--resume-status", "--expected-binding-sha256"],
                         self.tail[:2] + ["0" * 64], self.tail[:2] + ["private-malformed"],
                         self.tail + ["--continuation-preview"], self.tail + ["--include-confirmed-intent"],
                         self.tail + ["--original"]]:
            with self.subTest(rejected=rejected):
                self.hold(tail=rejected)

    def test_other_project_never_opens_this_record(self):
        self.hold(options=self.options[:4] + [OTHER])

    def test_missing_workspace_is_same_sanitized_hold(self):
        self.root.rename(self.root.parent / "fixture-moved")
        self.hold()

    def test_missing_or_corrupt_retained_result(self):
        self.result.write_bytes(b'{"invalid":"private-path"}')
        self.hold()
        self.result.unlink()
        self.hold()

    def test_changed_record_and_late_guard_rejection_have_no_stdout(self):
        saved = self.result.read_bytes()
        self.on_recheck = lambda: self.result.write_bytes(b'{"changed":"private-path"}')
        self.hold()
        self.result.write_bytes(saved)
        self.on_recheck = None

        def late_hold():
            raise ValueError("private closing check")
        self.outer_exit = late_hold
        self.hold()

    def test_existing_open_and_preview_contracts_unchanged(self):
        code, wire, err = self.invoke(tail=[])
        self.assertEqual((code, err), (0, ""))
        self.assertIn(b'"status":"LOCAL_VERIFY_RESULT_OPENED"', wire)
        self.assertIn(PROJECT.encode(), wire)
        code, wire, err = self.invoke(tail=["--continuation-preview", *self.tail[1:]])
        self.assertEqual((code, err), (0, ""))
        self.assertIn(b'"status":"LOCAL_PREVIEW_ONLY"', wire)
        self.assertIn(self.binding.encode(), wire)


if __name__ == "__main__":
    unittest.main()
