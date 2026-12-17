"""Injected W09 safety cases; the installed interactive witness tests the real UI."""
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from distillflow import fixture_fallback as fb, fixture_handoff as legacy
from distillflow.channels import SyntheticEndpoint, SyntheticRoute
from distillflow.state import FixtureAuthority, Session, State, StateError


class BoundedFallback(TestCase):
    def exercise(self, *, cancel=False):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name).resolve() / "fixture.sqlite"
        self.authority = FixtureAuthority()
        self.actor = Session("fixture-owner", "fixture-w09")
        self.output = []

        def answer(timeout):
            return b"CANCEL" if cancel else self.output[-1]["confirm"].encode("ascii")

        with patch.object(fb.ui, "_new_store", return_value=self.path), \
                patch.object(fb, "FixtureAuthority", return_value=self.authority), \
                patch.object(fb.ui, "_read_line", side_effect=answer), \
                patch.object(fb.ui, "_emit", side_effect=self.output.append):
            return fb.run(None, None)

    def rows(self):
        with closing(State(self.path, self.authority)) as store:
            return store._w09_history_records(self.actor, fb._TASK, _fallback=True)

    def test_denied_observations_cannot_prompt_or_call_an_alternate(self):
        original = SyntheticRoute.evaluate

        def inject(route, *args, **kwargs):
            channel = kwargs["channel_id"]
            primary = route._registry[channel]
            if case == "no_receipt":
                route._registry[channel] = replace(primary, available=False)
            if case in ("ambiguous_effect", "rejected_before_effect"):
                route._registry[channel] = replace(primary, fixture_outcome=case)
            seen = original(route, *args, **kwargs)
            receipt = seen.receipt
            if case == "wrong_request":
                receipt = replace(receipt, request_binding="0" * 64)
            if case == "wrong_evidence":
                receipt = replace(receipt, error=replace(receipt.error, evidence_ref="fixture:other"))
            if case == "wrong_cost_type":
                receipt = replace(receipt, attempt_cost_units=False)
            if case == "wrong_approval":
                receipt = replace(receipt, approval_ref="fixture:other")
            if case == "wrong_qualification":
                receipt = replace(receipt, qualification=replace(receipt.qualification, status="unknown"))
            if case == "wrong_channel":
                seen = replace(seen, decision=replace(seen.decision, selected_channel="fixture-alt"))
            route._initial = replace(seen, receipt=receipt)
            return route._initial

        for case in ("no_receipt", "ambiguous_effect", "rejected_before_effect",
                     "wrong_request", "wrong_evidence", "wrong_cost_type", "wrong_approval",
                     "wrong_qualification", "wrong_channel"):
            with self.subTest(case=case), patch.object(SyntheticRoute, "evaluate", inject), \
                    patch.object(SyntheticRoute, "fallback") as alternate:
                outcome = self.exercise()
                self.assertEqual(outcome["status"], "HOLD_NO_REPLAY")
                self.assertEqual([row["status"] for row in self.output], ["SUSPENDED"])
                self.assertEqual(list(self.rows()), ["stage", "claim"])
                alternate.assert_not_called()

    def test_both_claims_require_new_insert_even_on_identical_competing_command(self):
        submit = State.submit
        evaluate = SyntheticEndpoint._evaluate

        def winner_first(db, actor, command, **kwargs):
            if command.command_id == legacy._key(fb._TASK, phase):
                # Deterministic losing interleaving, including nonce collision.
                submit(db, actor, command)
                races.append(command.command_id)
            return submit(db, actor, command, **kwargs)

        for phase, count in (("claim", 0), ("alternate-claim", 1)):
            races = []
            with self.subTest(phase=phase), patch.object(State, "submit", winner_first), \
                    patch.object(SyntheticEndpoint, "_evaluate", autospec=True,
                                 side_effect=evaluate) as effects:
                self.assertEqual(self.exercise()["status"], "HOLD_NO_REPLAY")
                self.assertEqual(len(races), 1)
                self.assertEqual(effects.call_count, count)
                self.assertEqual(list(self.rows())[-1], phase)

    def test_duplicate_model_or_channel_fails_before_confirmation(self):
        adapter = fb.ui._adapter

        def alias(channel, model):
            if channel == "fixture-alt":
                return replace(adapter(channel, model), **changes)
            return adapter(channel, model)

        for changes in (dict(channel_id="fixture-dst"), dict(model_id="fixture-alpha"),
                        dict(model_id="Fixture-Beta")):
            with self.subTest(changes=changes), patch.object(fb.ui, "_adapter", alias):
                with self.assertRaises(legacy.HandoffDenied):
                    self.exercise()
                self.assertFalse(self.output)

    def test_old_profile_cannot_continue_or_read_new_task_as_suspended(self):
        self.assertEqual(self.exercise(cancel=True)["status"], "CANCELLED")
        with closing(State(self.path, self.authority)) as store:
            with self.assertRaises(legacy.HandoffDenied):
                legacy.status(store, self.actor, task_id=fb._TASK,
                              expected_stage_sha256=self.output[0]["stage_sha256"])
            foreign = Session("fixture-other", self.actor.project_id)
            self.authority.set_grant(foreign, read=True, write=True)
            with self.assertRaises(StateError):
                store._w09_history_records(foreign, fb._TASK, _fallback=True)

    def test_misbound_alternate_or_wrong_echo_cannot_commit_success(self):
        fallback = SyntheticRoute.fallback

        def changed(route, *args, **kwargs):
            actual = fallback(route, *args, **kwargs)
            if case == "link":
                broken = replace(actual, fallback=replace(actual.fallback, prior_cost_units=1))
            else:
                result = replace(actual.receipt.result, text="wrong")
                broken = replace(actual, receipt=replace(actual.receipt, result=result))
            route._fallback = broken
            return broken

        for case in ("link", "echo"):
            with self.subTest(case=case), patch.object(SyntheticRoute, "fallback", changed):
                self.assertEqual(self.exercise()["status"], "HOLD_NO_REPLAY")
                self.assertEqual(list(self.rows())[-1], "alternate-claim")
