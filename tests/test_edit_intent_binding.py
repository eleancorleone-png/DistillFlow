"""Focused contract tests for voluntary offline intent digest use."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import importlib.util
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from distillflow import edit_cli, edit_intent_preflight as intent, personal_prepare_cli as prepare


class OfflineEditIntentBinding(unittest.TestCase):
    def setUp(self):
        self.manifest = "4" * 64
        self.document = {"task": "\ufeff目标：保留空白\r\n ", "target": "logic.py",
                         "symbol": "半", "required": ["ref.py", "more.py"],
                         "files": {"logic.py": {}, "ref.py": {}, "more.py": {}}}

    def expected(self, doc=None, manifest=None):
        original = self.document if doc is None else doc
        sha = lambda b: sha256(b).hexdigest()
        signed = {"domain": "DistillFlow.OfflineEditIntent/1",
                  "manifest_sha256": self.manifest if manifest is None else manifest,
                  "task_utf8_sha256": sha(original["task"].encode("utf-8")),
                  "target": original["target"], "symbol": original["symbol"],
                  "required": original["required"]}
        return sha(json.dumps(signed, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))

    def test_exact_independent_pin_and_field_sensitivity(self):
        base = intent.edit_intent_sha256(self.document, self.manifest)
        self.assertEqual(base, self.expected())
        equivalent = json.loads(json.dumps(self.document, ensure_ascii=True))
        self.assertEqual(intent.edit_intent_sha256(equivalent, self.manifest), base)
        for delta in ({"task": self.document["task"].replace("\r\n", "\n")},
                      {"task": self.document["task"].removeprefix("\ufeff")},
                      {"task": self.document["task"][:-1]}, {"target": "ref.py"},
                      {"symbol": "other"}, {"required": ["more.py", "ref.py"]}):
            doc = dict(self.document, **delta)
            self.assertEqual(intent.edit_intent_sha256(doc, self.manifest), self.expected(doc))
            self.assertNotEqual(intent.edit_intent_sha256(doc, self.manifest), base)
        self.assertNotEqual(intent.edit_intent_sha256(self.document, "5" * 64), base)

    def test_mismatch_precedes_clarification_but_match_preserves_it(self):
        conflict = dict(self.document, task="Goal: keep\nConflict: private fixture")
        old = intent.edit_intent_sha256(self.document, self.manifest)
        with patch.object(edit_cli, "check_task", wraps=intent.check_task) as review:
            with self.assertRaises(intent.EditIntentPinError):
                edit_cli._preview_accept(conflict, object(), manifest_pin=self.manifest,
                                         expected_intent=old)
            review.assert_not_called()
            with self.assertRaises(intent.ClarificationRequired):
                edit_cli._preview_accept(conflict, object(), manifest_pin=self.manifest,
                                         expected_intent=self.expected(conflict))
            review.assert_called_once_with(conflict["task"])

    def assert_fixed_hold(self, command, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(command(argv), 2)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(json.loads(err.getvalue()),
                         {"status": "HOLD", "error": "EDIT_INTENT_PIN_UNAVAILABLE",
                          "authorized_dispatch": False})

    def test_direct_parser_rejects_new_duplicates_missing_malformed_and_wrong_verb(self):
        args = ["preview", "--spec", "unused.json", "--manifest-sha256", self.manifest, "--out", "none.json"]
        with patch.object(edit_cli, "_run") as continuation:
            for command in (args + ["--expected-edit-intent-sha256"],
                            args + ["--expected-edit-intent-sha256=SECRET_PRIVATE_VALUE"],
                            args + ["--expected-edit-intent-sha256", self.manifest,
                                    "--expected-edit-intent-sha256=" + self.manifest],
                            ["send", *args[1:], "--expected-edit-intent-sha256", self.manifest],
                            args + ["--retain-edit-intent-pin"]):
                self.assert_fixed_hold(edit_cli.main, command)
            continuation.assert_not_called()
        p = ["--source", "inert", "--sha256", self.manifest, "--length", "1", "--project", "fixture",
             "--symbol", "f", "--task", "unused", "--work", "inert", "--approve-local-snapshot"]
        with patch.object(prepare, "_prepare") as continuation:
            for extra in (["--retain-edit-intent-pin", "--retain-edit-intent-pin"],
                          ["--retain-edit-intent-pin=SECRET_PRIVATE_VALUE"],
                          ["--expected-edit-intent-sha256", self.manifest]):
                self.assert_fixed_hold(prepare.main, p + extra)
            continuation.assert_not_called()

    def test_installed_outer_parser_two_preview_spellings_and_duplicates_never_collapse(self):
        file = Path(__file__).resolve().parents[1] / "preview" / "launch.py"
        spec = importlib.util.spec_from_file_location("test_edit_intent_binding_launcher", file)
        launch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(launch)
        sys = SimpleNamespace(version_info=(3, 11), platform="win32", dont_write_bytecode=True,
                              flags=SimpleNamespace(isolated=True, no_site=True), executable="python",
                              stderr=launch.sys.stderr)
        blob = str(file.with_suffix(".json"))
        args = ["preview", "--spec", blob, "--manifest-sha256", self.manifest, "--out", blob]
        with patch.object(launch, "os", SimpleNamespace(name="nt", environ={})), patch.object(
                launch, "sys", sys), patch.object(launch.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run:
            for extra in (["--expected-edit-intent-sha256", self.manifest],
                          ["--expected-edit-intent-sha256=" + self.manifest]):
                self.assertEqual(launch.main(args + extra), 0)
                self.assertEqual(run.call_args.args[0][-2:], ["--expected-edit-intent-sha256", self.manifest])
            run.reset_mock()
            err = io.StringIO()
            sys.stderr = err
            self.assertEqual(launch.main(args + ["--expected-edit-intent-sha256", self.manifest,
                                                 "--expected-edit-intent-sha256=" + self.manifest]), 2)
            self.assertEqual(json.loads(err.getvalue())["error"], "EDIT_INTENT_PIN_UNAVAILABLE")
            run.assert_not_called()


    def test_selected_preview_refuses_occupied_output_without_open_or_revalidate(self):
        args = ["preview", "--spec", "unused.json", "--manifest-sha256", self.manifest, "--out",
                "occupied.json", "--expected-edit-intent-sha256", self.manifest]
        with TemporaryDirectory() as d:
            leaf = Path(d) / "occupied.json"
            leaf.write_bytes(b"retained fixture")
            with patch.object(edit_cli, "_path", return_value=leaf), patch.object(
                    edit_cli, "_catalog") as catalog:
                self.assert_fixed_hold(edit_cli.main, args)
            catalog.assert_not_called()
            self.assertEqual(leaf.read_bytes(), b"retained fixture")



    def test_launcher_redacts_intent_flag_in_command_position(self):
        file = Path(__file__).resolve().parents[1] / "preview" / "launch.py"
        spec = importlib.util.spec_from_file_location("test_misplaced_edit_intent_option", file)
        launch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(launch)
        for args in (["--expected-edit-intent-sha256", "PUBLIC_TEST_INPUT", "preview"],
                     ["--expected-edit-intent-sha256=PUBLIC_TEST_INPUT", "preview"],
                     ["--retain-edit-intent-pin", "PUBLIC_TEST_INPUT", "prepare"],
                     ["--retain-edit-intent-pin=PUBLIC_TEST_INPUT", "prepare"]):
            with self.subTest(args=args), patch.object(launch.subprocess, "run") as child:
                self.assert_fixed_hold(launch.main, args)
                child.assert_not_called()
