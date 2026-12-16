"""Parser guards for preview only; no runtime or providers are exercised."""
import contextlib
import importlib.util
from hashlib import sha1
import os
import io
from pathlib import Path
import tempfile
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch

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

    def test_direct_repeat_with_stray_argument_is_redacted_before_run(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(edit_cli, "_run") as run:
            root = Path(directory).resolve()
            hint = str(root / "stray-input-not-for-output.json")
            self.assert_duplicate(edit_cli.main, ["preview", *self.argv(root),
                                                 "--out=" + self.argv(root)[-1], hint])
            run.assert_not_called()

    @unittest.skipUnless(os.environ.get("DISTILLFLOW_PREVIEW_BASELINE_EDIT_CLI"),
                         "fixed historical parser was not staged by this runner")
    def test_pinned_historical_preview_parser_reaches_sentinel_on_same_duplicate(self):
        raw = Path(os.environ["DISTILLFLOW_PREVIEW_BASELINE_EDIT_CLI"]).read_bytes()
        prefix = f"blob {len(raw)}\0".encode("ascii")
        expected = "77fa2bf9dcdefc2db2febeabe002f780d9e77367"
        self.assertEqual(sha1(prefix + raw, usedforsecurity=False).hexdigest(), expected)
        legacy = ModuleType("distillflow._v13_exact_historical_preview")
        legacy.__package__ = "distillflow"
        exec(compile(raw, "<fixed 53ec7082 historical preview parser>", "exec"), legacy.__dict__)
        # The exact former source is loaded only to reach a mock, never its
        # real runtime or any data/provider path.
        legacy._run = Mock(return_value=41)
        with tempfile.TemporaryDirectory() as directory, patch.object(edit_cli, "_run") as run:
            root = Path(directory).resolve()
            argv = ["preview", *self.argv(root), "--spec=" + self.argv(root)[1]]
            self.assertEqual(legacy.main(argv), 41)
            legacy._run.assert_called_once()
            self.assertEqual(legacy._run.call_args.args[0].spec, self.argv(root)[1])
            self.assert_duplicate(edit_cli.main, argv)
            run.assert_not_called()

    @unittest.skipUnless(os.environ.get("DISTILLFLOW_PREVIEW_BASELINE_LAUNCHER"),
                         "fixed historical launcher was not staged by this runner")
    def test_pinned_historical_launcher_forwards_last_choice_but_new_never_spawns(self):
        raw = Path(os.environ["DISTILLFLOW_PREVIEW_BASELINE_LAUNCHER"]).read_bytes()
        prefix = f"blob {len(raw)}\0".encode("ascii")
        self.assertEqual(sha1(prefix + raw, usedforsecurity=False).hexdigest(),
                         "6aef3a4a5646c21b6f6fce2c3e655b05e75c21b7")
        legacy = ModuleType("_v13_exact_historical_launcher")
        # Only syntax and dispatch-vector behavior are observed here. The
        # historical child is never started; use the current source pathname
        # for otherwise inert working-directory calculation.
        legacy.__file__ = str(LAUNCH_PATH)
        exec(compile(raw, "<fixed 53ec7082 historical preview launcher>", "exec"), legacy.__dict__)
        legacy.sys = SimpleNamespace(version_info=(3, 11), platform="win32",
                                     flags=SimpleNamespace(isolated=1, no_site=1),
                                     dont_write_bytecode=True, executable="fixture-python")
        legacy.os = SimpleNamespace(name="nt", environ={})
        old_child = Mock(return_value=SimpleNamespace(returncode=41))
        legacy.subprocess = SimpleNamespace(run=old_child, DEVNULL=launcher.subprocess.DEVNULL)
        with tempfile.TemporaryDirectory() as directory, patch.object(launcher.subprocess, "run") as child:
            root = Path(directory).resolve()
            for option, alternate in (
                    ("--spec", str(root / "other synthetic input.json")),
                    ("--manifest-sha256", "7"*64),
                    ("--out", str(root / "other synthetic output.json"))):
                with self.subTest(option=option):
                    base = list(self.argv(root))
                    argv = ["preview", *base, f"{option}={alternate}"]
                    self.assertEqual(legacy.main(argv), 41)
                    old_child.assert_called_once()
                    base[base.index(option) + 1] = alternate
                    self.assertEqual(old_child.call_args.args[0][-6:], base)
                    old_child.reset_mock()
                    self.assert_duplicate(launcher.main, argv)
            child.assert_not_called()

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
