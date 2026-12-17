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


    def test_status_ignores_only_unrelated_damage_and_uses_two_exact_reads(self):
        staged = self.suspend()
        self.put("fixture-unrelated", b"unrelated typed fixture")
        self.db._db.execute("UPDATE artifact SET bytes=? WHERE project=? AND id=?",
                           (b"unrelated corruption", self.actor.project_id, "fixture-unrelated"))
        before = (self.db.revision(self.actor), self.db._db.total_changes)
        # This is exactly the former _record dependency, and must remain red.
        with self.assertRaisesRegex(StateError, "^artifact_corrupt$"):
            self.db.read_category(self.actor, "history")
        trace = []
        self.db._db.set_trace_callback(trace.append)
        try:
            with patch.object(SyntheticEndpoint, "_evaluate", autospec=True) as adapter:
                observed = status(self.db, self.actor, **self.args(staged))
                adapter.assert_not_called()
        finally:
            self.db._db.set_trace_callback(None)
        self.assertEqual(observed, {"status":"SUSPENDED", "synthetic_only":True, "release":False})
        self.assertEqual((self.db.revision(self.actor), self.db._db.total_changes), before)
        self.assertEqual(len(trace), 2)
        self.assertIn("LEFT JOIN record AS r", trace[0])
        self.assertIn("LEFT JOIN command AS c", trace[0])
        self.assertTrue(all(f"w09-fixture:{self.task}:{phase}" in trace[0]
                            for phase in ("stage", "claim", "result")))
        self.assertIn("SELECT digest,bytes FROM artifact WHERE project=", trace[1])
        self.assertIn("fixture-artifact", trace[1])
        self.assertNotIn("fixture-unrelated", "\n".join(trace))
        with self.assertRaisesRegex(StateError, "^artifact_corrupt$"):
            self.db.read_category(self.actor, "history")

    def test_corrupt_bound_source_and_malformed_addressed_record_still_deny(self):
        staged = self.suspend()
        self.db._db.execute("UPDATE artifact SET bytes=? WHERE project=? AND id=?",
                           (b"bound corruption", self.actor.project_id, "fixture-artifact"))
        with self.assertRaisesRegex(StateError, "^artifact_corrupt$"):
            status(self.db, self.actor, **self.args(staged))
        self.db._db.execute("UPDATE artifact SET bytes=? WHERE project=? AND id=?",
                           (PUBLIC_SAMPLE, self.actor.project_id, "fixture-artifact"))
        self.db._db.execute("UPDATE record SET body=? WHERE project=? AND category=? AND id=?",
                           (b'[]', self.actor.project_id, "history", f"w09-fixture:{self.task}:stage"))
        with self.assertRaisesRegex(StateError, "^invalid_w09_history_record$"):
            status(self.db, self.actor, **self.args(staged))

    def test_exact_batch_still_checks_project_principal_pin_and_current_grant(self):
        foreign = Session("fixture-principal", "fixture-foreign-project")
        self.authority.set_grant(foreign, read=True, write=True)
        self.db.create_project(foreign)
        staged = self.suspend()
        with self.assertRaisesRegex(HandoffDenied, "^FIXTURE_STAGE_BINDING$"):
            status(self.db, foreign, **self.args(staged))
        with self.assertRaisesRegex(HandoffDenied, "^FIXTURE_STAGE_BINDING$"):
            status(self.db, self.other, **self.args(staged))
        with self.assertRaisesRegex(HandoffDenied, "^FIXTURE_STAGE_BINDING$"):
            status(self.db, self.actor, task_id=self.task, expected_stage_sha256="0"*64)
        self.authority.set_grant(self.actor, read=False, write=False)
        trace = []
        self.db._db.set_trace_callback(trace.append)
        try:
            with self.assertRaisesRegex(StateError, "^denied$"):
                status(self.db, self.actor, **self.args(staged))
        finally:
            self.db._db.set_trace_callback(None)
        self.assertEqual(trace, [])

    def test_workspace_progress_reads_exact_staged_task_and_never_runs_it(self):
        from distillflow.workspace import SelectedHandoff, read_workspace_summary

        staged = self.suspend()
        selection = SelectedHandoff(**self.args(staged))
        expected = {"schema_version": "1", "handoff_progress": {
            "status": "SUSPENDED", "next_step": "VIEW_ONLY", "synthetic_only": True}}
        revision = self.db.revision(self.actor)
        with patch.object(SyntheticEndpoint, "_evaluate", autospec=True) as evaluator:
            self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection), expected)
            self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection), expected)
            evaluator.assert_not_called()
        self.assertEqual(read_workspace_summary(self.db, self.actor),
                         {"schema_version": "1", "revision": revision})

    def test_workspace_masks_wrong_result_stage_and_invalid_source_storage_type(self):
        from distillflow.workspace import SelectedHandoff, read_workspace_summary

        staged = self.suspend()
        selection = SelectedHandoff(**self.args(staged))
        expected = {"schema_version": "1", "handoff_progress": {
            "status": "UNAVAILABLE", "next_step": "NONE", "synthetic_only": True}}
        result = self.run_fixture(staged)
        self.assertEqual(result["status"], "FIXTURE_CONTINUED")
        self._bind_test_result(dict(result, stage_sha256="0" * 64))
        with self.assertRaisesRegex(HandoffDenied, "^FIXTURE_RESULT_BINDING$"):
            status(self.db, self.actor, **self.args(staged))
        self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection), expected)
        variants = [dict(result, result_sha256="0" * 64), dict(result, route_receipt="invalid")]
        for key in ("source_sha256", "result_sha256", "route_receipt", "source_model", "destination_model"):
            variants.append({k: v for k, v in result.items() if k != key})
        for invalid_result in variants:
            with self.subTest(invalid_result=invalid_result):
                self._bind_test_result(invalid_result)
                with self.assertRaisesRegex(HandoffDenied, "^FIXTURE_RESULT_BINDING$"):
                    status(self.db, self.actor, **self.args(staged))
                self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection), expected)
        self._bind_test_result(result)
        self.db._db.execute("UPDATE artifact SET bytes=? WHERE project=? AND id=?",
                           ("not a BLOB", self.actor.project_id, "fixture-artifact"))
        self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection), expected)

    def test_workspace_hides_wrong_selector_but_does_not_suppress_engineering_failure(self):
        from distillflow import fixture_handoff
        from distillflow.workspace import SelectedHandoff, read_workspace_summary

        staged = self.suspend()
        selection = SelectedHandoff(**self.args(staged))
        expected = {"schema_version": "1", "handoff_progress": {
            "status": "UNAVAILABLE", "next_step": "NONE", "synthetic_only": True}}
        with patch.object(fixture_handoff, "status", side_effect=StateError("fixture_engineering_error")) as broken:
            self.assertEqual(read_workspace_summary(self.db, self.actor,
                                                    selected_handoff=self.args(staged)), expected)
            self.assertEqual(read_workspace_summary(self.db, self.actor, "fixture-command",
                                                    selected_handoff=selection), expected)
            broken.assert_not_called()
            with self.assertRaisesRegex(StateError, "^fixture_engineering_error$"):
                read_workspace_summary(self.db, self.actor, selected_handoff=selection)
    def _bind_test_result(self, body):
        # Fixture tamper with coherent W02 receipt, to exercise original W09
        # semantics instead of seeing the new commit-consistency refusal first.
        import json
        from distillflow.state import canonical

        key = f"w09-fixture:{self.task}:result"
        scope = self.actor.project_id, self.actor.principal_id, key
        receipt, = self.db._db.execute(
            "SELECT result FROM command WHERE project=? AND principal=? AND id=?", scope).fetchone()
        self.db._db.execute("UPDATE record SET body=? WHERE project=? AND category='history' AND id=?",
                           (canonical(body), self.actor.project_id, key))
        bound = {"kind": "put_record", "payload": {"category": "history", "id": key, "body": body},
                 "expected_revision": str(json.loads(receipt)["revision"] - 1)}
        self.db._db.execute("UPDATE command SET request_hash=? WHERE project=? AND principal=? AND id=?",
                           (digest(canonical(bound)), *scope))

    def test_workspace_never_projects_history_only_or_command_only_as_success(self):
        from distillflow.workspace import SelectedHandoff, read_workspace_summary

        staged = self.suspend()
        # Gaps occupied by legitimate unrelated commits are supported.
        self.put("fixture-intervening-artifact", b"public synthetic extra")
        self.assertEqual(self.run_fixture(staged)["status"], "FIXTURE_CONTINUED")
        selection = SelectedHandoff(**self.args(staged))
        self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection)
                         ["handoff_progress"]["status"], "FIXTURE_CONTINUED")
        result_id = f"w09-fixture:{self.task}:result"
        scope = self.actor.project_id, self.actor.principal_id, result_id
        entries = self.db._db.execute(
            "SELECT request_hash,result FROM command WHERE project=? AND principal=? AND id=?",
            scope).fetchone()
        self.db._db.execute("DELETE FROM command WHERE project=? AND principal=? AND id=?", scope)
        with patch.object(State, "read_artifact", autospec=True) as source, patch.object(
                SyntheticEndpoint, "_evaluate", autospec=True) as evaluator:
            for missing in ("command", "history"):
                with self.subTest(missing=missing):
                    if missing == "history":
                        self.db._db.execute("INSERT INTO command VALUES(?,?,?,?,?)", (*scope, *entries))
                        self.db._db.execute("DELETE FROM record WHERE project=? AND category='history' AND id=?",
                                           (self.actor.project_id, result_id))
                    with self.assertRaisesRegex(StateError, "^invalid_w09_history_record$"):
                        status(self.db, self.actor, **self.args(staged))
                    self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection),
                                     {"schema_version": "1", "handoff_progress": {
                                         "status": "UNAVAILABLE", "next_step": "NONE", "synthetic_only": True}})
                    with self.assertRaisesRegex(StateError, "^invalid_w09_history_record$"):
                        self.run_fixture(staged)
            source.assert_not_called()
            evaluator.assert_not_called()

    def test_own_stage_receipt_must_be_canonical_exact_and_positive_int(self):
        import json
        from distillflow.state import canonical

        staged = self.suspend()
        key = f"w09-fixture:{self.task}:stage"
        scope = self.actor.project_id, self.actor.principal_id, key
        exact, = self.db._db.execute("SELECT result FROM command WHERE project=? AND principal=? AND id=?",
                                    scope).fetchone()
        r = json.loads(exact)
        bad = (canonical(dict(r, revision=True)), canonical(dict(r, revision=0)),
               canonical(dict(r, authorization="not_fixture")), canonical(dict(r, evidence_ref="different")),
               canonical(dict(r, extra=True)), b" " + exact, exact.decode("ascii"))
        with patch.object(State, "read_artifact", autospec=True) as source:
            for value in bad:
                with self.subTest(value=value):
                    self.db._db.execute("UPDATE command SET result=? WHERE project=? AND principal=? AND id=?",
                                       (value, *scope))
                    with self.assertRaisesRegex(StateError, "^invalid_w09_history_record$"):
                        status(self.db, self.actor, **self.args(staged))
            source.assert_not_called()



    def test_w09_sql_projection_does_not_decode_mistyped_corrupt_storage(self):
        from distillflow.workspace import SelectedHandoff, read_workspace_summary

        staged = self.suspend()
        key = f"w09-fixture:{self.task}:stage"
        scope = self.actor.project_id, self.actor.principal_id, key
        original = self.db._db.execute(
            "SELECT request_hash,result FROM command WHERE project=? AND principal=? AND id=?",
            scope).fetchone()
        where = " WHERE project=? AND principal=? AND id=?"
        selection = SelectedHandoff(**self.args(staged))
        with patch.object(State, "read_artifact", autospec=True) as source:
            for column in ("request_hash", "result"):
                with self.subTest(column=column):
                    # Fixed malformed text in this generated fixture must not
                    # fail at the driver decode before the local HOLD mapping.
                    self.db._db.execute("UPDATE command SET " + column + "=CAST(? AS TEXT)" + where,
                                       (b"\xff" * 64, *scope))
                    self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection)
                                     ["handoff_progress"]["status"], "UNAVAILABLE")
                    self.db._db.execute("UPDATE command SET request_hash=?,result=?" + where,
                                       (*original, *scope))
            self.db._db.execute("UPDATE record SET body=CAST(? AS TEXT) WHERE project=? AND category='history' AND id=?",
                               (b"\xff" * 64, self.actor.project_id, key))
            self.assertEqual(read_workspace_summary(self.db, self.actor, selected_handoff=selection)
                             ["handoff_progress"]["status"], "UNAVAILABLE")
            source.assert_not_called()
