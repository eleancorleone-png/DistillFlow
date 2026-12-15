"""Real CPython behavior tests plus separate host fault-injection cases."""
import hashlib
import os
import subprocess
import sys
import unittest
from unittest.mock import patch

from distillflow.patch_test_policy import policy_sha256, run_policy


PAGES = b"""def pages_needed(items: int, page_size: int) -> int:
    if items < 0:
        raise ValueError("items")
    if page_size <= 0:
        raise ValueError("page_size")
    return items // page_size
"""
FIX = PAGES.replace(b"items //", b"(items + page_size - 1) //")
CASES = [{"args": [0, 4], "expected": 0},
         {"args": [8, 4], "expected": 2},
         {"args": [9, 4], "expected": 3},
         {"args": [1, 4], "expected": 1},
         {"args": [-1, 4], "raises": "ValueError", "message": "items"},
         {"args": [1, 0], "raises": "ValueError", "message": "page_size"}]
POLICY = {"symbol": "pages_needed", "cases": CASES, "timeout_ms": 5000}


def verify(source, policy=POLICY):
    return run_policy(source, policy, expected_policy_sha256=policy_sha256(policy))


class TestPatchPolicy(unittest.TestCase):
    def test_red_green_and_regression(self):
        red, green = verify(PAGES), verify(FIX)
        self.assertEqual(("FAIL", 4, 2), (red["status"], red["passed"], red["failed"]))
        self.assertEqual([0, 2, 2, 0], [r["observed"] for r in red["results"][:4]])
        self.assertEqual(("PASS", 6, 0), (green["status"], green["passed"], green["failed"]))
        self.assertEqual(green["source_sha256"], hashlib.sha256(FIX).hexdigest())
        self.assertEqual(green["policy_sha256"], policy_sha256(POLICY))
        wrong = verify(FIX.replace(b" - 1", b""))
        self.assertEqual(("FAIL", 2), (wrong["status"], wrong["failed"]))
        wrong_exception = verify(FIX.replace(b'"items"', b'"count"'))
        self.assertFalse(wrong_exception["results"][4]["passed"])
        no_guard = verify(FIX.replace(b"page_size <= 0", b"page_size < 0"))
        self.assertEqual({"raises": "ZeroDivisionError"}, no_guard["results"][5]["observed"])

    def test_second_task_signed_limit(self):
        p = {"symbol": "clamp", "cases": [
            {"args": [-3, 7], "expected": 0}, {"args": [5, 7], "expected": 5},
            {"args": [8, 7], "expected": 7}], "timeout_ms": 5000}
        src = b"def clamp(x, limit):\n    if x < 0: return 0\n    return limit if x >= limit else x"
        self.assertEqual("PASS", verify(src, p)["status"])
        self.assertEqual("FAIL", verify(src.replace(b"return 0", b"return -1"), p)["status"])

    def test_exact_policy_binding_no_launch(self):
        with patch("distillflow.patch_test_policy.subprocess.run") as run:
            for p in [dict(POLICY, symbol="other"), dict(POLICY, timeout_ms=4000),
                      dict(POLICY, cases=CASES[::-1]), dict(POLICY, cases=CASES[:-1])]:
                self.assertEqual("REJECTED", run_policy(
                    FIX, p, expected_policy_sha256=policy_sha256(POLICY))["status"])
            for p in [dict(POLICY, command="anything"), dict(POLICY, timeout_ms=True),
                      dict(POLICY, cases=[]), dict(POLICY, cases=CASES[-1:]),
                      dict(POLICY, cases=[{"args": [True], "expected": 1}]),
                      dict(POLICY, cases=[{"args": [10**10], "expected": 1}]),
                      dict(POLICY, cases=[{"args": [1], "expected": False}]),
                      dict(POLICY, cases=[{"args": [1], "expected": 1}, CASES[0]])]:
                with self.assertRaises(ValueError):
                    policy_sha256(p)
                self.assertEqual("REJECTED", run_policy(
                    FIX, p, expected_policy_sha256=policy_sha256(POLICY))["status"])
            for text in [b"", b"\xff", b" " * 8193, b"# coding: latin-1\n" + FIX]:
                self.assertEqual("REJECTED", verify(text)["status"])
            run.assert_not_called()

    def test_whole_module_and_unsupported_statements_rejected(self):
        for text in [b"import math\n" + FIX, b"@deco\n" + FIX, FIX + b"\nx=1\n",
                     FIX.replace(b"items: int", b"items: object"),
                     FIX.replace(b"page_size: int", b"page_size: int = 4"),
                     FIX.replace(b"pages_needed", b"elsewhere"),
                     FIX.replace(b"items < 0", b"abs(items) < 0"),
                     FIX.replace(b'ValueError("items")', b'ValueError(items)'),
                     FIX.replace(b"return (", b"while False: pass\n    return ("),
                     FIX + b"\n    return 0",
                     FIX.replace(b"// page_size", b"** page_size")]:
            with self.subTest(source=text):
                self.assertEqual("REJECTED", verify(text)["status"])

    def test_fixed_runner_no_inherited_private_data_or_expected_results(self):
        with patch.dict(os.environ, {"DF_SENTINEL": "test-only"}), patch(
                "distillflow.patch_test_policy.subprocess.run", wraps=subprocess.run) as launch:
            self.assertEqual("PASS", verify(FIX)["status"])
        command = launch.call_args.args[0]
        options = launch.call_args.kwargs
        self.assertEqual([sys.executable, "-I", "-B", "-S", "-c"], command[:5])
        self.assertNotIn("pages_needed", command[-1])
        self.assertNotIn(b"expected", options["input"])
        self.assertNotIn("DF_SENTINEL", options["env"])
        self.assertTrue(options["close_fds"])
        self.assertFalse(options["shell"])
        self.assertFalse(os.path.exists(options["cwd"]))

    def test_nonverdict_faults_no_automatic_retry(self):
        for error, status in [(OSError(), "ENVIRONMENT_ERROR"),
                              (KeyboardInterrupt(), "INTERRUPTED"),
                              (subprocess.TimeoutExpired("fixed", 1), "TIMEOUT")]:
            with patch("distillflow.patch_test_policy.subprocess.run", side_effect=error) as run:
                result = verify(FIX)
                self.assertEqual(status, result["status"])
                self.assertEqual([], result["results"])
                run.assert_called_once()
        for rc, output, status in [(-2, b"", "INTERRUPTED"), (1, b"", "UNKNOWN"),
                                   (0, b"[0,2]", "UNKNOWN"), (0, b"", "UNKNOWN"),
                                   (0, b"[true,2,3,1,1,1]", "UNKNOWN")]:
            with patch("distillflow.patch_test_policy.subprocess.run",
                       return_value=subprocess.CompletedProcess([], rc, output)):
                self.assertEqual(status, verify(FIX)["status"])
