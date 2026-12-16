"""Parser guards for preview only; no runtime or providers are exercised."""
import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import edit_cli


LAUNCH_PATH = Path(__file__).resolve().parents[1] / "preview" / "launch.py"
LAUNCH_SPEC = importlib.util.spec_from_file_location("distillflow_preview_fixture_launcher", LAUNCH_PATH)
launcher = importlib.util.module_from_spec(LAUNCH_SPEC)
LAUNCH_SPEC.loader.exec_module(launcher)


class PreviewSingleInputTests(unittest.TestCase):
    def argv(self, root):
        return ("--spec", str(root / "spec --out=.json"), "--manifest-sha256", "1"*64,
                "--out", str(root / "public output.json"))

    def assert_duplicate(self, entry, argv):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            self.assertEqual(entry(argv), 2)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), '{"status":"HOLD","error":"DUPLICATE_PREVIEW_INPUT"}\n')

    def test_launcher_rejects_each_before_spawn_and_without_echo(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(launcher.subprocess, "run") as run:
            root = Path(directory).resolve()
            tokens = ["preview", *self.argv(root)]
            for option, alternate in (
                    ("--spec", str(root / "different public spec.json")),
                    ("--manifest-sha256", "2"*64),
                    ("--out", str(root / "other output.json"))):
                with self.subTest(option=option):
                    self.assert_duplicate(launcher.main, tokens + [f"{option}={alternate}"])
            # Invalid first input cannot become valid just because a later
            # separately parsed occurrence would otherwise replace it.
            self.assert_duplicate(launcher.main, ["preview", "--spec=not-an-absolute-path", *self.argv(root)])
            run.assert_not_called()

    def test_direct_rejects_each_before_run_even_with_options_before_action(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(edit_cli, "_run") as run:
            root = Path(directory).resolve()
            base = self.argv(root)
            for option, alternate in (
                    ("--spec", str(root / "alternate spec.json")),
                    ("--manifest-sha256", "3"*64),
                    ("--out", str(root / "alternate output.json"))):
                with self.subTest(option=option):
                    self.assert_duplicate(edit_cli.main, [f"{option}={alternate}", "preview", *base])
            run.assert_not_called()

    def test_direct_unique_space_equals_and_option_like_path_pass_through(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(edit_cli, "_run", return_value=41) as run:
            root = Path(directory).resolve()
            spec = str(root / "spec --out=.json")
            out = str(root / "public output.json")
            self.assertEqual(edit_cli.main(["--spec="+spec, "preview", "--manifest-sha256", "1"*64,
                                           "--out="+out]), 41)
            run.assert_called_once()
            args = run.call_args.args[0]
            self.assertEqual((args.spec, args.manifest_sha256, args.out), (spec, "1"*64, out))

    def test_direct_nonpreview_parser_behavior_is_preserved_without_execution(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(edit_cli, "_run", return_value=41) as run:
            root = Path(directory).resolve()
            previous, chosen = str(root / "older fixture spec.json"), str(root / "chosen fixture spec.json")
            for mode in ("send", "reconcile"):
                with self.subTest(mode=mode):
                    self.assertEqual(edit_cli.main([mode, "--spec="+previous, "--spec", chosen,
                                                   "--manifest-sha256", "1"*64]), 41)
                    self.assertEqual(run.call_args.args[0].spec, chosen)
                    self.assertNotIn("_preview_input_repeated", vars(run.call_args.args[0]))
