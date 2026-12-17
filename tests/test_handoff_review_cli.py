"""Isolated control tests for the public handoff review; native install is separate."""
from contextlib import closing
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import handoff_review_cli as cli
from distillflow.channels import RouteApproval, SyntheticEndpoint, SyntheticRoute


class HandoffReviewControl(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name)
        self.work = self.folder / "new-fixture"
        self.store = self.work / "fixture.sqlite"
        self.prompt = None
        self.lines = []

        def emit(record):
            self.lines.append(record)
            if record["status"] == "SUSPENDED":
                self.prompt = record
                self.assertEqual(self.phases(), ("stage",))

        # Native scope/id checks are exercised separately in actual ordinary
        # installed runners. All W02/W05/W09/W12 operations below are real.
        def new_store(work, installed_root):
            self.work.mkdir(exist_ok=False)
            return self.store

        self.store_patch = patch.object(cli, "_new_store", side_effect=new_store)
        self.store_patch.start()
        self.addCleanup(self.store_patch.stop)
        self.emit_patch = patch.object(cli, "_emit", side_effect=emit)
        self.emit_mock = self.emit_patch.start()
        self.addCleanup(self.emit_patch.stop)

    def phases(self):
        with closing(sqlite3.connect(self.store.as_uri() + "?mode=ro", uri=True)) as db:
            values = db.execute("SELECT id FROM record WHERE category='history'").fetchall()
        return tuple(sorted(v[0].rsplit(":", 1)[1] for v in values))

    def go(self):
        return cli.main(["--work", str(self.work)], installed_root=self.folder)

    def confirm(self, timeout):
        self.assertGreater(timeout, 0)
        self.assertIsNotNone(self.prompt)
        self.assertEqual(self.phases(), ("stage",))
        return self.prompt["confirm"].encode("ascii")

    def test_pause_then_explicit_challenge_executes_exactly_one_echo(self):
        evaluate = SyntheticEndpoint._evaluate
        with patch.object(cli, "_read_line", side_effect=self.confirm), patch.object(
                SyntheticEndpoint, "_evaluate", autospec=True, side_effect=evaluate) as echo:
            self.assertEqual(self.go(), 0)
            echo.assert_called_once()
        self.assertEqual(self.lines[-1], {"status": "FIXTURE_CONTINUED", "reason": "CONFIRMED_SYNTHETIC_ECHO",
                                         "synthetic_only": True, "release": False})
        self.assertEqual(self.phases(), ("claim", "result", "stage"))

    def test_cancel_does_not_construct_route_approval(self):
        with patch.object(cli, "_read_line", return_value=b"CANCEL"), patch.object(
                cli, "RouteApproval", wraps=RouteApproval) as approve, patch.object(
                SyntheticEndpoint, "_evaluate", autospec=True) as echo:
            self.assertEqual(self.go(), 0)
        self.assertEqual(self.lines[-1]["status"], "CANCELLED")
        self.assertEqual(self.phases(), ("stage",))
        approve.assert_not_called()
        echo.assert_not_called()

    def test_timeout_leaves_only_stage_and_never_continues(self):
        with patch.object(cli, "_read_line", side_effect=TimeoutError()), patch.object(
                cli.handoff, "continue_fixture", wraps=cli.handoff.continue_fixture) as launch:
            self.assertEqual(self.go(), 2)
        self.assertEqual(self.lines[-1]["reason"], "CONFIRMATION_TIMEOUT")
        self.assertEqual(self.phases(), ("stage",))
        launch.assert_not_called()

    def test_output_error_while_revealing_prompt_never_reads_or_claims(self):
        emit = self.emit_mock.side_effect
        self.emit_mock.side_effect = lambda record: (
            (_ for _ in ()).throw(BrokenPipeError()) if record["status"] == "SUSPENDED" else emit(record))
        with patch.object(cli, "_read_line") as read, patch.object(
                cli.handoff, "continue_fixture", wraps=cli.handoff.continue_fixture) as launch:
            self.assertEqual(self.go(), 2)
        self.assertEqual(self.phases(), ("stage",))
        read.assert_not_called()
        launch.assert_not_called()

    def test_failure_after_claim_reports_actual_hold_and_no_replay(self):
        with patch.object(cli, "_read_line", side_effect=self.confirm), patch.object(
                SyntheticRoute, "evaluate", autospec=True, side_effect=RuntimeError("fixture fault")) as route:
            self.assertEqual(self.go(), 2)
            route.assert_called_once()
        self.assertEqual(self.lines[-1]["status"], "HOLD_NO_REPLAY")
        self.assertEqual(self.phases(), ("claim", "stage"))

    def test_duplicate_work_and_command_line_approval_do_not_create_store(self):
        for args in (["--work", "inert", "--work", "else"], ["--work", "inert", "--approve", "yes"]):
            self.assertEqual(cli.main(args, installed_root=self.folder), 2)
            self.assertFalse(self.store.exists())
