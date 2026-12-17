import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

from distillflow import workspace_preview

_PATH = Path(__file__).resolve().parents[1] / "preview" / "launch.py"
_spec = importlib.util.spec_from_file_location("df_first_task_test_launcher", _PATH)
_launcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_launcher)


class FirstTaskEntry(unittest.TestCase):
    def test_exact_cli_shape(self):
        command = ["first-task", "--workdir", r"C:\\safe"]
        self.assertTrue(_launcher._first_arguments(command))
        for invalid in (command[:2], command + command[1:],
                        ["first-task", "--workdir=private"], ["first-task", "--workdir", "--other"]):
            self.assertFalse(_launcher._first_arguments(invalid))

    def test_bad_nested_mode_refuses_before_private_home(self):
        with patch.object(workspace_preview, "_private_home") as home:
            self.assertEqual(workspace_preview.main([], installed_root=Path.cwd(),
                             first_task=(str(Path.cwd()), "a"*64)), 2)
        home.assert_not_called()

    def test_runner_requires_same_verified_route_and_cwd(self):
        root = Path.cwd()
        pin = "a" * 64
        picked = (str(root), pin)
        orig = ["py", "-I", "-B", "-S", "-c", "fixed bootstrap", str(root),
                "first-task", *picked]
        with patch.object(workspace_preview.sys, "orig_argv", orig):
            self.assertTrue(callable(workspace_preview._runner(root, 0, half=True,
                            pinned_data=True, first_task=picked)))
            with self.assertRaises(workspace_preview._Deny):
                workspace_preview._runner(root, 0, half=True, pinned_data=True,
                                          first_task=(str(root.parent), pin))
            with self.assertRaises(workspace_preview._Deny):
                workspace_preview._runner(root, 0, half=True, pinned_data=True,
                                          first_task=(str(root), "b"*64))
