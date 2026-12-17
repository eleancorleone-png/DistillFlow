"""Direct checks for installed-entry W06 task preflight; native I/O is separate."""
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from dataclasses import replace
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from distillflow import edit_cli, edit_intent_preflight as preflight, personal_prepare_cli as prepare


class InstalledEditIntentClarification(unittest.TestCase):
    def receipt(self, task):
        with self.assertRaises(preflight.ClarificationRequired) as found:
            preflight.check_task(task)
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(preflight.report_clarification(found.exception), 2)
        self.assertEqual(len(out.getvalue().splitlines()), 1)
        return json.loads(out.getvalue())

    def test_chinese_crlf_conflict_offsets_reference_only_original_values(self):
        task = "Goal: 取整\r\nRequirement: Do not change x\r\nRequirement: Do change x\r\nRequirement: Do change x\r\nAmbiguity: 边界\r\nConflict: 模式"
        data = task.encode("utf-8")
        r = self.receipt(task)
        self.assertEqual(set(r), {"status", "authorized_dispatch", "action", "offset_basis", "ranges", "truncated"})
        self.assertIs(r["authorized_dispatch"], False)
        self.assertIs(r["truncated"], False)
        self.assertEqual(r["ranges"], sorted(r["ranges"]))
        self.assertEqual([data[start:end].decode() for start, end in r["ranges"]],
                         ["Do not change x", "Do change x", "Do change x", "边界", "模式"])
        encoded = json.dumps(r)
        self.assertNotIn("change x", encoded)
        self.assertNotIn("source_sha256", encoded)

    def test_truncation_is_bounded_and_preserves_earliest_source_offsets(self):
        task = "Goal: fixed\n" + "".join("Ambiguity: 样例" + str(n) + "\n" for n in range(20))
        r = self.receipt(task)
        raw = task.encode("utf-8")
        self.assertIs(r["truncated"], True)
        self.assertEqual(len(r["ranges"]), 8)
        self.assertEqual([raw[a:b].decode() for a, b in r["ranges"]], [f"样例{i}" for i in range(8)])
        self.assertLess(len(json.dumps(r)), 512)

    def test_clear_or_opaque_input_reaches_existing_render_without_rewriting(self):
        for task in ("调整取整。", " Goal: fixed", "Goal: clear\r\nRequirement: Do this\r\n",
                     "Goal: fixed\nUnknown: text\nAmbiguity: retained - grammar mixed",
                     "\ufeffGoal: fixed\nConflict: opaque after BOM"):
            with self.subTest(task=task), patch.object(
                    preflight, "render_intent", wraps=preflight.render_intent) as render:
                self.assertIsNone(preflight.check_task(task))
                self.assertEqual(render.call_args.args[0].raw, task.encode("utf-8"))
                self.assertEqual(render.call_args.kwargs["representation"], "auto")

    def test_bad_input_and_unexpected_renderings_do_not_become_clarification(self):
        for task in (None, 4, "", "　", "\ud800", "汉" * 2731):
            with self.subTest(invalid=repr(task)), self.assertRaises(ValueError) as found:
                preflight.check_task(task)
            self.assertNotIsInstance(found.exception, preflight.ClarificationRequired)
        original = preflight.render_intent
        for changes in ({"mode": "unknown"}, {"payload": b"rewritten"},
                        {"source_sha256": "0" * 64}):
            with patch.object(preflight, "render_intent",
                              side_effect=lambda *a, **kw: replace(original(*a, **kw), **changes)):
                with self.assertRaisesRegex(ValueError, "^intent_binding_unconfirmed$"):
                    preflight.check_task("clear task")

    def test_prepare_checks_options_and_platform_before_clarification_no_engine(self):
        task = "Goal: fixed\nConflict: private value"
        args = ["--source", "inert", "--sha256", "1" * 64, "--length", "1", "--project", "synthetic",
                "--symbol", "f", "--task", task, "--work", "inert", "--approve-local-snapshot"]
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), patch.object(
                prepare, "_checked_options", return_value=(None, None, 1)) as primary, patch.object(
                prepare, "_checked_dependency", return_value=None) as required, patch.object(
                prepare, "os", SimpleNamespace(name="nt")), patch.object(prepare, "_engine") as engine:
            self.assertEqual(prepare.main(args), 2)
            primary.assert_called_once()
            required.assert_called_once()
            engine.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())["status"], "CLARIFICATION_REQUIRED")
        self.assertNotIn("private value", out.getvalue())
        self.assertEqual(err.getvalue(), "")

    def test_preview_bad_pin_before_projection_and_valid_pin_before_file_open(self):
        prefix = ["preview", "--spec", "spec.json", "--out", "out.json", "--manifest-sha256"]
        task = "Goal: fixed\nAmbiguity: body sentinel"
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            spec = root / "spec.json"
            target = root / "out.json"
            def path(raw, suffix, *, new=False):
                return target if new else spec
            engine = SimpleNamespace(held=lambda path: nullcontext())
            cases = (("1" * 64, [], False), ("2" * 64, ["outside.py"], False),
                     ("2" * 64, ["synthetic.py", "synthetic.py"], True))
            for pin, required, should_clarify in cases:
                spec.write_text(json.dumps(dict(installation={}, files={"synthetic.py": {}}, task=task,
                                                target="synthetic.py", symbol="f", required=required)),
                                encoding="utf-8")
                out, err = io.StringIO(), io.StringIO()
                with redirect_stdout(out), redirect_stderr(err), patch.object(edit_cli, "_path", side_effect=path), patch.object(
                        edit_cli, "_engine", return_value=engine), patch.object(edit_cli, "FileInstallation"), patch.object(
                        edit_cli.LocalVersion, "from_delivery"), patch.object(
                        edit_cli, "manifest_sha256", return_value="2" * 64), patch.object(
                        edit_cli, "check_task", wraps=preflight.check_task) as review, patch.object(
                        edit_cli, "FilePersonal") as store, patch.object(edit_cli, "LocalContext") as view, patch.object(
                        edit_cli, "CodeEdit") as editor:
                    self.assertEqual(edit_cli.main(prefix + [pin]), 2)
                    store.assert_not_called()
                    view.open.assert_not_called()
                    editor.assert_not_called()
                    if not should_clarify:
                        review.assert_not_called()
                        self.assertEqual(json.loads(err.getvalue())["status"], "HOLD")
                        self.assertEqual(out.getvalue(), "")
                    else:
                        review.assert_called_once_with(task)
                        self.assertEqual(json.loads(out.getvalue())["status"], "CLARIFICATION_REQUIRED")
                        self.assertEqual(err.getvalue(), "")
                self.assertFalse(target.exists())
