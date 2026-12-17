"""Opt-in read-only prior fixture advice contract; native smoke is separate."""
from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import json
from pathlib import Path, PureWindowsPath
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from distillflow import personal_fixture_cli as cli


class SelectedPriorFixtureAdvice(unittest.TestCase):
    def setUp(self):
        self.common = dict(root="X:/scope", transaction_id="new")
        self.pin = "4" * 64
        self.old_folder = PureWindowsPath("X:/scope") / "tx-old"
        self.previous = dict(intent_sha256=self.pin, intent={
            "transaction_id": "old", "source_sha256": "1" * 64, "candidate_sha256": "2" * 64,
            "policy_sha256": "3" * 64, "case_count": 2})
        self.current = dict(intent_sha256="5" * 64,
                            intent=dict(self.previous["intent"], transaction_id="new"))
        intent = self.previous["intent"]
        def policy(baseline):
            return dict(status="FAIL" if baseline else "PASS", policy_sha256=intent["policy_sha256"],
                        source_sha256=intent["source_sha256" if baseline else "candidate_sha256"],
                        case_count=2, passed=1 if baseline else 2, failed=1 if baseline else 0,
                        results=[dict(observed=2, passed=True),
                                 dict(observed=2 if baseline else 3, passed=not baseline)])
        self.report = dict(status="VERIFIED", reason="FIXED_POLICY_PASS", transaction_id="old",
                           intent_sha256=self.pin, restored=False, release=False,
                           baseline=policy(True), result=policy(False),
                           delivery=str(self.old_folder / "work.py"))

    def test_validated_same_intent_projects_only_three_keys(self):
        with patch.object(cli, "_require_unused_folder", return_value=self.old_folder) as check, \
                patch.object(cli.txn, "preview", side_effect=[self.current, self.previous]) as preview, \
                patch.object(cli.txn, "status", return_value=self.report) as status, \
                patch.object(cli.txn, "execute") as execute, patch.object(cli.txn, "recover") as recover:
            self.assertEqual(cli._prior_advice(self.common, {"fixture": True}, "old", self.pin),
                             {"status": "FIXTURE_ADVICE", "advice": "REVIEW_EXISTING_RESULT_FIRST",
                              "release": False})
            check.assert_called_once_with("X:/scope", "new", "old")
            self.assertEqual([call.kwargs for call in preview.call_args_list],
                             [dict(root="X:/scope", transaction_id=tid, fixture=True) for tid in ("new", "old")])
            status.assert_called_once_with(root="X:/scope", transaction_id="old",
                                           intent_sha256=self.pin, fixture_only=True)
            execute.assert_not_called()
            recover.assert_not_called()

    def test_wrong_live_intent_prevents_status_read(self):
        wrong = dict(self.current, intent=dict(self.current["intent"], candidate_sha256="8" * 64))
        with patch.object(cli, "_require_unused_folder"), \
                patch.object(cli.txn, "preview", side_effect=[wrong, self.previous]), \
                patch.object(cli.txn, "status") as status:
            with self.assertRaisesRegex(ValueError, "^PRIOR_NOT_SAME_INTENT$"):
                cli._prior_advice(self.common, {}, "old", self.pin)
            status.assert_not_called()

    def test_fixed_policy_rejects_correct_counts_with_wrong_values_order_or_types(self):
        for name, value in (("case_count", 2.0), ("passed", True), ("extra", 0)):
            row = dict(self.report["baseline"], **{name: value})
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "^PRIOR_FIXED_VERDICT$"):
                cli._fixed_report(row, self.previous["intent"], baseline=True)
        for results in (
                [{"observed": 2.0, "passed": True}, {"observed": 2, "passed": False}],
                [{"observed": 2, "passed": False}, {"observed": 2, "passed": True}],
                [{"observed": 2, "passed": True}, {"observed": 7, "passed": False}],
                [{"observed": 2, "passed": 1}, {"observed": 2, "passed": False}]):
            row = dict(self.report["baseline"], results=results)
            with self.assertRaisesRegex(ValueError, "^PRIOR_FIXED_VERDICT$"):
                cli._fixed_report(row, self.previous["intent"], baseline=True)

    def test_leaf_must_be_explicitly_absent_and_not_case_alias(self):
        root = PureWindowsPath("X:/scope")
        new = Mock(name="mock_checked_leaf")
        new.configure_mock(name="tx-new", parent=root)
        old = root / "tx-old"
        engine = Mock()
        engine.local_path.return_value = new
        with patch.object(cli.txn, "_engine", return_value=engine):
            for winerror in (None, 2, 3, 5):
                missing = FileNotFoundError("inert")
                missing.winerror = winerror
                new.lstat.side_effect = missing
                with patch.object(cli.txn, "_folder", side_effect=[new, old]):
                    if winerror == 2:
                        cli._require_unused_folder(root, "new", "old")
                    else:
                        with self.assertRaisesRegex(ValueError, "^NEW_FOLDER_UNCONFIRMED$"):
                            cli._require_unused_folder(root, "new", "old")
            new.lstat.side_effect = None
            with patch.object(cli.txn, "_folder", side_effect=[new, old]):
                with self.assertRaisesRegex(ValueError, "^NEW_FOLDER_OCCUPIED$"):
                    cli._require_unused_folder(root, "new", "old")
            with patch.object(cli.txn, "_folder", side_effect=[new, root / "tx-NEW"]):
                with self.assertRaisesRegex(ValueError, "^PRIOR_ALIAS$"):
                    cli._require_unused_folder(root, "new", "NEW")

    def test_direct_cli_partial_duplicate_and_wrong_verb_are_redacted(self):
        common = ["--root", "unused", "--transaction-id", "new"]
        selected = ["fixture-plan", *common, "--workspace", "unused", "--spec", "unused",
                    "--manifest-sha256", self.pin, "--preview", "unused", "--preview-sha256", self.pin,
                    "--fixture-sha256", self.pin]
        for argv in (selected + ["--prior-transaction-id", "PRIVATE_VALUE"],
                     selected + ["--prior-intent-sha256", self.pin, "--prior-transaction-id",
                                 "PRIVATE_VALUE", "--prior-transaction-id", "PRIVATE_VALUE"],
                     ["fixture-status", *common, "--intent-sha256", self.pin,
                      "--prior-transaction-id", "PRIVATE_VALUE"]):
            out = io.StringIO()
            with redirect_stdout(out), patch.object(cli, "_run") as run:
                self.assertEqual(cli.main(argv), 2)
                run.assert_not_called()
            self.assertEqual(json.loads(out.getvalue()), {"status": "HOLD", "reason": "ARGUMENTS", "release": False})


    def test_fixed_outer_report_rejects_wrong_delivery_without_reading_it(self):
        observed = dict(self.report, delivery="UNRELATED_PATH")
        with patch.object(cli, "_require_unused_folder", return_value=self.old_folder), \
                patch.object(cli.txn, "preview", side_effect=[self.current, self.previous]), \
                patch.object(cli.txn, "status", return_value=observed):
            with self.assertRaisesRegex(ValueError, "^PRIOR_UNAVAILABLE$"):
                cli._prior_advice(self.common, {}, "old", self.pin)

    def test_parent_valid_selection_outside_supported_runtime_is_fixed_hold(self):
        here = Path(__file__).resolve()
        file = here.parents[1] / "preview" / "launch.py"
        spec = importlib.util.spec_from_file_location("test_fixture_advice_launcher", file)
        launch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(launch)
        path = str(here.parent)
        js = str(here.with_suffix(".json"))
        argv = ["fixture-plan", "--root", path, "--transaction-id", "new", "--workspace", path,
                "--spec", js, "--manifest-sha256", self.pin, "--preview", js,
                "--preview-sha256", self.pin, "--fixture-sha256", self.pin,
                "--prior-transaction-id", "PRIVATE_VALUE", "--prior-intent-sha256", self.pin]
        err = io.StringIO()
        with redirect_stderr(err), patch.object(launch, "os", SimpleNamespace(name="posix")), \
                patch.object(launch.subprocess, "run") as run:
            self.assertEqual(launch.main(argv), 2)
            run.assert_not_called()
        self.assertEqual(json.loads(err.getvalue()), {"status": "HOLD", "reason": "ARGUMENTS", "release": False})



    def test_parent_selector_in_command_position_never_echoes_value(self):
        here = Path(__file__).resolve()
        file = here.parents[1] / "preview" / "launch.py"
        spec = importlib.util.spec_from_file_location("test_fixture_advice_misplaced", file)
        launch = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(launch)
        for argv in (["--prior-transaction-id", "PRIVATE_VALUE", "fixture-plan"],
                     ["--prior-transaction-id=PRIVATE_VALUE", "fixture-plan"],
                     ["not-a-verb", "--prior-intent-sha256", "PRIVATE_VALUE"]):
            err = io.StringIO()
            with self.subTest(argv=argv), redirect_stderr(err), patch.object(launch.subprocess, "run") as run:
                self.assertEqual(launch.main(argv), 2)
                run.assert_not_called()
            self.assertEqual(json.loads(err.getvalue()), {"status": "HOLD", "reason": "ARGUMENTS", "release": False})
