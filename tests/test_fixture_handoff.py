import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from distillflow.channels import (AdapterCapability, Qualification, RouteApproval,
                                  SyntheticEndpoint, SyntheticRoute)
from distillflow.contracts import Command
from distillflow.fixture_handoff import (PUBLIC_SAMPLE, HandoffDenied, continue_fixture,
                                          stage, status)
from distillflow.state import FixtureAuthority, Session, State, StateError, digest


class W09SyntheticHandoff(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name) / "fixture.sqlite"
        self.authority = FixtureAuthority()
        self.actor = Session("fixture-principal", "fixture-project")
        self.other = Session("fixture-other", "fixture-project")
        self.authority.set_grant(self.actor, read=True, write=True)
        self.authority.set_grant(self.other, read=True, write=True)
        self.db = State(self.path, self.authority, create=True)
        self.addCleanup(lambda: None if self.db._closed else self.db.close())
        self.db.create_project(self.actor)
        self.task = "fixture-task"
        self.source = self.cap("fixture-source", "fixture-alpha")
        self.dst = self.cap("fixture-target", "fixture-beta")
        self.endpoint = SyntheticEndpoint(
            self.dst, Qualification(self.dst.binding(), "supported_and_authorized", "fixture:qualification", 1, 20))
        self.put("fixture-artifact", PUBLIC_SAMPLE)

    @staticmethod
    def cap(channel, model):
        return AdapterCapability(channel, model, "1", "1", "fixture-zero", 0, 8192,
                                 ("text_echo", "multiline_text"))

    def put(self, name, data):
        self.db.submit(self.actor, Command("1", name, self.actor.principal_id, self.actor.project_id,
                      str(self.db.revision(self.actor)), "put_artifact",
                      dict(id=name, bytes_hex=data.hex(), content_type="text/plain",
                           source="fixture-public", retention_class="synthetic_local_only")))

    def suspend(self, **options):
        params = dict(task_id=self.task, source_artifact="fixture-artifact",
                      source_sha256=digest(PUBLIC_SAMPLE), source=self.source, destination=self.dst)
        return stage(self.db, self.actor, **{**params, **options})

    def approval(self, staged):
        return RouteApproval("fixture:approve", staged["request"].binding(), (self.dst.binding(),),
                             0, 1, 20, SyntheticRoute.POLICY_REVISION)

    def args(self, staged):
        return dict(task_id=self.task, expected_stage_sha256=staged["stage_sha256"])

    def run_fixture(self, staged, **options):
        params = {**self.args(staged), "endpoint": self.endpoint, "approval": self.approval(staged), "now": 5}
        return continue_fixture(self.db, self.actor, **{**params, **options})

    def reopen(self):
        self.db.close()
        self.db = State(self.path, self.authority)

    def test_suspend_current_reopen_commit_and_exact_replay_no_second_call(self):
        staged = self.suspend()
        rev = self.db.revision(self.actor)
        self.assertEqual(self.suspend(), staged)
        self.assertEqual(self.db.revision(self.actor), rev)
        self.reopen()
        self.assertEqual(status(self.db, self.actor, **self.args(staged))["status"], "SUSPENDED")
        real_eval = SyntheticEndpoint._evaluate
        with patch.object(SyntheticEndpoint, "_evaluate", autospec=True, side_effect=real_eval) as call:
            receipt = self.run_fixture(staged)
            self.reopen()
            observed = status(self.db, self.actor, **self.args(staged))
            self.assertEqual(receipt, observed)
            self.assertEqual(self.run_fixture(staged, now=30), receipt)  # reads result only
            call.assert_called_once()
        self.assertEqual(receipt["status"], "FIXTURE_CONTINUED")
        self.assertEqual(receipt["source_model"], "fixture-alpha")
        self.assertEqual(receipt["destination_model"], "fixture-beta")
        self.assertEqual(receipt["result_sha256"], digest(staged["request"].fixture.text.encode()))
        self.assertEqual(self.db.revision(self.actor), rev + 2)
        self.assertFalse(receipt["release"])

    def test_lost_final_ack_reopens_receipt_without_reevaluation(self):
        staged = self.suspend()
        def lost(phase):
            if phase == "after_commit":
                raise RuntimeError("fixture acknowledgement lost")
        real_eval = SyntheticEndpoint._evaluate
        with patch.object(SyntheticEndpoint, "_evaluate", autospec=True, side_effect=real_eval) as call:
            with self.assertRaisesRegex(RuntimeError, "acknowledgement"):
                self.run_fixture(staged, _result_fault=lost)
            self.reopen()
            expected = status(self.db, self.actor, **self.args(staged))
            self.assertEqual(expected["status"], "FIXTURE_CONTINUED")
            self.assertEqual(self.run_fixture(staged), expected)
            call.assert_called_once()

    def test_interrupted_before_result_commit_stays_claimed_and_never_replays(self):
        staged = self.suspend()
        def interrupted(phase):
            if phase == "before_commit":
                raise RuntimeError("fixture result not committed")
        real_eval = SyntheticEndpoint._evaluate
        with patch.object(SyntheticEndpoint, "_evaluate", autospec=True, side_effect=real_eval) as call:
            with self.assertRaisesRegex(RuntimeError, "not committed"):
                self.run_fixture(staged, _result_fault=interrupted)
            self.reopen()
            self.assertEqual(status(self.db, self.actor, **self.args(staged))["status"], "HOLD_NO_REPLAY")
            self.assertEqual(self.run_fixture(staged)["status"], "HOLD_NO_REPLAY")
            call.assert_called_once()

    def test_route_unknown_has_no_fallback_or_reevaluation(self):
        staged = self.suspend()
        e = replace(self.endpoint, fixture_outcome="ambiguous_effect")
        real_eval = SyntheticEndpoint._evaluate
        with patch.object(SyntheticEndpoint, "_evaluate", autospec=True, side_effect=real_eval) as call:
            self.assertEqual(self.run_fixture(staged, endpoint=e)["status"], "HOLD_NO_REPLAY")
            self.assertEqual(self.run_fixture(staged)["status"], "HOLD_NO_REPLAY")
            call.assert_called_once()

    def test_scope_drift_alias_nonfixture_source_and_bad_approval_refused(self):
        self.put("fixture-nonexample", b"non-example")
        with self.assertRaises(HandoffDenied):
            self.suspend(source_artifact="fixture-nonexample")
        with self.assertRaises(HandoffDenied):
            self.suspend(destination=self.cap("fixture-second-channel", "fixture-alpha"))
        staged = self.suspend()
        with self.assertRaises(HandoffDenied):
            status(self.db, self.other, **self.args(staged))
        with self.assertRaises(HandoffDenied):
            status(self.db, self.actor, task_id=self.task, expected_stage_sha256="0"*64)
        with patch.object(SyntheticEndpoint, "_evaluate", autospec=True) as call:
            with self.assertRaises(HandoffDenied):
                self.run_fixture(staged, approval=replace(self.approval(staged), request_binding="0"*64))
            with self.assertRaises(HandoffDenied):
                self.run_fixture(staged, now=20)
            call.assert_not_called()
        self.assertEqual(status(self.db, self.actor, **self.args(staged))["status"], "SUSPENDED")
        self.authority.set_grant(self.actor, read=False, write=False)
        with self.assertRaises(StateError):
            status(self.db, self.actor, **self.args(staged))

    def test_distinct_fixture_oracles_cannot_both_evaluate_an_idempotent_claim(self):
        staged = self.suspend()
        mark = self.db._water()
        other_authority = FixtureAuthority()
        other_authority.set_grant(self.actor, read=True, write=True)
        # Synthetic fixture only: independently instantiate the same trusted
        # writer facts. This is not W02 failover/takeover or production setup.
        self.assertEqual(other_authority.bootstrap(self.path, self.db.lineage), self.db.generation)
        other_authority.advance(0, mark)
        other = State(self.path, other_authority)
        original_submit = State.submit
        original_evaluate = SyntheticEndpoint._evaluate
        competing = []

        def interleave(state, actor, command, **options):
            if state is self.db and command.command_id.endswith(":claim") and not competing:
                # Both readers have already seen the same staged, unclaimed
                # task. Pause the contender after its CAS command is built.
                competing.append(continue_fixture(
                    other, self.actor, **self.args(staged), endpoint=self.endpoint,
                    approval=self.approval(staged), now=5))
                # Provide the refreshed fixture waterline. The loser now submits
                # its already-built command. Identical command payload would
                # receive W02's exact idempotent response and evaluate twice.
                self.authority.advance(mark, other._water())
            return original_submit(state, actor, command, **options)

        try:
            with patch.object(State, "submit", autospec=True, side_effect=interleave), patch.object(
                    SyntheticEndpoint, "_evaluate", autospec=True, side_effect=original_evaluate) as calls:
                competing_result = self.run_fixture(staged)
                calls.assert_called_once()
            self.assertEqual(len(competing), 1)
            self.assertEqual(competing_result, competing[0])
            self.assertEqual(competing_result["status"], "FIXTURE_CONTINUED")
        finally:
            other.close()
