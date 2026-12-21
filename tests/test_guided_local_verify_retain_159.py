"""Real parser/evaluator/retention protocol; substituted native Windows boundary."""
from base64 import b64encode
from contextlib import contextmanager, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import current_offline_draft_verify as evaluation
from distillflow import local_verify_result as command
from distillflow import local_draft_revision_review as revision
from distillflow import personal_draft_workspace as ws
from distillflow import selected_task_intent as intent
from distillflow.state import canonical, digest

PROJECT = "d0abc111-5613-4980-a448-25f410ac2299"
OTHER = "30bee111-9876-4abc-8899-25f410ac2300"
SEAL = "synthetic-root-binding"
TASK = b"Goal: Check the synthetic shelf.\nRequirement: Keep order.\n"


class PortablePublisherOS:
    """Use actual publisher code with a native no-replace stand-in, not PASS on Windows."""
    name = "nt"

    def __getattr__(self, name):
        return getattr(os, name)

    @staticmethod
    def rename(source, target):
        # POSIX rename would overwrite. The temporary synthetic hardlink is
        # removed before the production publisher reads back the final leaf.
        os.link(source, target)
        os.unlink(source)


class GuidedCurrentRetention(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="df159-")
        self.addCleanup(temp.cleanup)
        self.top = Path(temp.name).resolve()
        self.root = self.top / "private-synthetic-project"
        self.installed = self.top / "candidate"
        self.root.mkdir()
        project = dict(schema=ws._PROJECT_SCHEMA, root_binding=SEAL, project_id=PROJECT)
        pin = digest(TASK)
        capsule = canonical(intent._draft_capsule(TASK, pin, intent._prepare_raw(TASK, pin)))
        original = dict(project, schema=ws._DRAFT_SCHEMA, wire_b64=b64encode(capsule).decode("ascii"),
                        wire_size=len(capsule), wire_sha256=digest(capsule))
        (self.root / ws._PROJECT).write_bytes(canonical(project))
        self.original = self.root / ws._DRAFT
        self.original.write_bytes(canonical(original))
        self.leaf = self.root / command._LEAF
        snapshot, _, _ = command._read_current(self.root, SEAL, PROJECT, command._BASE)
        material = {"baseline": b"def tally(n):\n    return n + 7\n",
                    "proposal": canonical({"before": "n + 7", "after": "n + 2"}),
                    "policy": canonical({"schema": "DF-INTEGER-REVIEW/1", "target": "tally",
                                         "signature": ["n"], "cases": [{"inputs": [3], "expected": 5}]})}
        self.paths = {}
        self.args = ["--directory", str(self.root), "--project-id", PROJECT]
        roles = []
        for role, raw in material.items():
            self.paths[role] = self.top / (role + ".txt")
            self.paths[role].write_bytes(raw)
            roles.append((role, digest(raw)))
            self.args += ["--" + role, str(self.paths[role]), "--" + role + "-sha256", digest(raw)]
        self.binding = command._binding_sha256(snapshot, roles)
        self.output = []
        self.now = 100.0

    @contextmanager
    def guard(self, directory, installed, *, personal_draft, expected_entries=None, expected_entry_sets=None):
        self.assertEqual(Path(directory), self.root)
        self.assertEqual(installed, self.installed)
        self.assertTrue(personal_draft)
        entries = frozenset(p.name for p in self.root.iterdir())
        if expected_entry_sets is not None:
            if entries not in expected_entry_sets:
                raise ValueError("unexpected fixture layout")
            yield SEAL, entries
        else:
            if entries != expected_entries:
                raise ValueError("changed fixture layout")
            yield SEAL

    def approve(self, remaining):
        self.assertEqual(remaining, 60)
        self.assertEqual(len(self.output), 2)
        verdict, prompt = map(json.loads, self.output)
        self.assertEqual(verdict["status"], "LOCAL_CANDIDATE_MATCHED")
        self.assertEqual(verdict["binding_sha256"], self.binding)
        self.assertEqual(prompt["status"], "CONFIRM_KEEP_LOCAL_VERIFY_RESULT")
        self.assertFalse(self.leaf.exists())
        return f"CONFIRM KEEP {prompt['challenge']}".encode("ascii")

    def invoke(self, command_name="retain-current", *, args=None, reply=None):
        self.output = []
        err = StringIO()
        def select_fixture(value, installed):
            self.assertEqual(installed, self.installed)
            chosen = Path(value)
            if chosen not in self.paths.values():
                raise ValueError("outside the explicitly selected temporary materials")
            return chosen

        # Emulate only chooser admission: some execution sandboxes add an
        # unrelated managed marker at /tmp. Exact on-disk identity/digest
        # checks and all evaluation/publisher checks still run below.
        with patch.object(revision, "_selected_path", side_effect=select_fixture), patch.object(
                command, "_isolated_windows_entry", return_value=True), patch.object(
                evaluation, "_isolated_windows_entry", return_value=True), patch.object(
                command, "_line", side_effect=self.output.append), patch.object(
                command, "_read_line", side_effect=reply or (lambda _: None)), patch.object(
                command, "monotonic", side_effect=lambda: self.now), patch.object(
                ws, "os", PortablePublisherOS()), redirect_stderr(err):
            code = command.main([command_name] + (self.args if args is None else args),
                                installed_root=self.installed, guard=self.guard)
        return code, err.getvalue()

    def assert_no_result(self):
        self.assertFalse(self.leaf.exists())
        self.assertEqual({p.name for p in self.root.iterdir()}, {ws._PROJECT, ws._DRAFT})

    def test_real_verdict_confirm_and_publish_exactly_once(self):
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        self.assertEqual(self.invoke(reply=self.approve), (0, ""))
        verdict, prompt, saved = map(json.loads, self.output)
        self.assertEqual(saved, {"status":"LOCAL_VERIFY_RESULT_KEPT","project_id":PROJECT})
        self.assertEqual(len(prompt["challenge"]), 64)
        self.assertEqual(json.loads(self.leaf.read_bytes())["result"], verdict)
        self.assertEqual({p.name: p.read_bytes() for p in self.root.iterdir() if p != self.leaf}, before)
        retained = self.leaf.read_bytes()
        self.assertEqual(self.invoke(reply=self.approve), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(self.output, [])
        self.assertEqual(self.leaf.read_bytes(), retained)

    def test_no_consent_prefed_or_stale_challenge(self):
        self.assertEqual(self.invoke(), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
        first = json.loads(self.output[1])["challenge"]
        self.assert_no_result()
        for line in (b"CONFIRM KEEP " + b"0"*64, ("CONFIRM KEEP " + first).encode("ascii")):
            self.assertEqual(self.invoke(reply=lambda _: line), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
            self.assertNotEqual(json.loads(self.output[1])["challenge"], first)
            self.assert_no_result()

    def test_expired_even_if_response_matches(self):
        def late(timeout):
            line = self.approve(timeout)
            self.now += 61
            return line
        self.assertEqual(self.invoke(reply=late), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(len(self.output), 2)
        self.assertEqual(self.now, 161)
        self.assert_no_result()

    def test_material_changes_or_same_bytes_replaced_after_prompt(self):
        path = self.paths["proposal"]
        saved = path.read_bytes()
        for identical in (False, True):
            def change(timeout):
                line = self.approve(timeout)
                replacement = self.top / "replacement.txt"
                replacement.write_bytes(saved if identical else saved + b" ")
                os.replace(replacement, path)
                return line
            self.assertEqual(self.invoke(reply=change), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
            self.assertEqual(len(self.output), 2)
            self.assert_no_result()
            path.write_bytes(saved)

    def test_draft_changes_after_prompt_no_rebind(self):
        saved = self.original.read_bytes()
        def change(timeout):
            line = self.approve(timeout)
            self.original.write_bytes(saved + b" ")
            return line
        self.assertEqual(self.invoke(reply=change), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
        self.assertEqual(len(self.output), 2)
        self.assertEqual(self.original.read_bytes(), saved + b" ")
        self.assert_no_result()

    def test_invalid_material_project_or_extra_binding_rejected_before_prompt(self):
        wrong_project = self.args[:3] + [OTHER] + self.args[4:]
        wrong_pin = self.args[:-1] + ["0"*64]
        for args in (wrong_project, wrong_pin, self.args[:-2],
                     self.args + ["--expected-binding-sha256", self.binding]):
            self.assertEqual(self.invoke(args=args, reply=self.approve), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
            self.assertEqual(self.output, [])
            self.assert_no_result()

    def test_legacy_and_standalone_still_require_explicit_expected_binding(self):
        for args in (self.args, self.args + ["--expected-binding-sha256","0"*64]):
            self.assertEqual(self.invoke("retain", args=args, reply=self.approve), (2, "LOCAL_VERIFY_RESULT_HOLD\n"))
            self.assertEqual(self.output, [])
            self.assert_no_result()
            err = StringIO()
            with patch.object(evaluation, "_isolated_windows_entry", return_value=True), redirect_stderr(err):
                code = evaluation.main(["--bound-evaluate", *args], installed_root=self.installed, guard=self.guard)
            self.assertEqual((code, err.getvalue()), (2, "CURRENT_OFFLINE_DRAFT_VERIFY_HOLD\n"))
        with self.assertRaises(ValueError):
            evaluation._evaluate(["--bound-evaluate", *self.args], self.installed, self.guard,
                                 bind_current_for_keep=True)
        self.assertEqual(self.invoke("retain", args=self.args + ["--expected-binding-sha256",self.binding],
                                     reply=self.approve), (0, ""))
        self.assertTrue(self.leaf.is_file())


if __name__ == "__main__":
    unittest.main()
