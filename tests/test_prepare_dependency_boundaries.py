"""Platform-neutral boundary checks; actual Windows FILE is tested installed."""
import contextlib
import io
import json
from pathlib import PureWindowsPath
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from distillflow import personal_prepare_cli as prepare


class DependencyApprovalBoundary(unittest.TestCase):
    def options(self, **overrides):
        defaults = dict(dependency=None, dependency_sha256=None, dependency_length=None,
                        approve_local_dependency=False)
        return SimpleNamespace(**{**defaults, **overrides})

    def test_group_is_either_absent_or_separately_complete(self):
        work = PureWindowsPath("C:/fixture/workspace")
        self.assertIsNone(prepare._checked_dependency(self.options(), work))
        full = dict(dependency="C:/fixture/helper.py", dependency_sha256="a"*64,
                    dependency_length="8192", approve_local_dependency=True)
        for omitted in full:
            adjusted = dict(full)
            del adjusted[omitted]
            with self.subTest(omitted=omitted), self.assertRaises(prepare._Stop) as failure:
                prepare._checked_dependency(self.options(**adjusted), work)
            self.assertEqual(failure.exception.reason, "DEPENDENCY_APPROVAL_REQUIRED")
        with patch.object(prepare, "_absolute", side_effect=PureWindowsPath):
            self.assertEqual(prepare._checked_dependency(self.options(**full), work),
                             (PureWindowsPath("C:/fixture/helper.py"), 8192))

    def test_rejects_bad_pin_length_scope_and_non_python(self):
        work = PureWindowsPath("C:/fixture/workspace")
        full = dict(dependency="C:/fixture/helper.py", dependency_sha256="a"*64,
                    dependency_length="1", approve_local_dependency=True)
        variants = (
            ("dependency", "C:/fixture/workspace/helper.py", "DEPENDENCY_PATH"),
            ("dependency", "C:/fixture/helper.txt", "DEPENDENCY_PATH"),
            ("dependency_sha256", "A"*64, "DEPENDENCY_EXPECTED_HASH"),
            ("dependency_length", "8193", "DEPENDENCY_EXPECTED_LENGTH"),
            ("dependency_length", "0", "DEPENDENCY_EXPECTED_LENGTH"),
        )
        with patch.object(prepare, "_absolute", side_effect=PureWindowsPath):
            for key, value, expected in variants:
                with self.subTest(key=key, value=value), self.assertRaises(prepare._Stop) as error:
                    prepare._checked_dependency(self.options(**{**full, key:value}), work)
                self.assertEqual(error.exception.reason, expected)

    def test_duplicate_dependency_approval_or_value_does_not_reach_prepare(self):
        argv = ["--source", "C:/fixture/main.py", "--sha256", "b"*64, "--length", "10",
                "--project", "fixture-project", "--symbol", "root", "--task", "fixture only",
                "--work", "C:/fixture/workspace", "--approve-local-snapshot",
                "--dependency", "C:/fixture/helper.py", "--dependency-sha256", "a"*64,
                "--dependency-length", "12", "--approve-local-dependency"]
        with patch.object(prepare, "_prepare", return_value=41) as action:
            for extra in ("--approve-local-dependency", "--dependency-length=12",
                          "--dependency=C:/fixture/alternate.py", "--dependency-sha256="+"c"*64):
                stdout = io.StringIO()
                with self.subTest(extra=extra), contextlib.redirect_stdout(stdout):
                    self.assertEqual(prepare.main(argv+[extra]), 2)
                self.assertEqual(json.loads(stdout.getvalue()),
                                 dict(status="REJECTED", reason="ARGUMENTS", authorized_dispatch=False))
            action.assert_not_called()
            self.assertEqual(prepare.main(argv), 41)
            action.assert_called_once()

    def test_logical_label_reuses_single_source_convention(self):
        self.assertEqual(prepare._label(PureWindowsPath("C:/fixture/helper.PY")), "helper.py")
        self.assertEqual(prepare._label(PureWindowsPath("C:/fixture/odd helper.py")), "selected.py")
