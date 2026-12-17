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
    def exercise(self, *, cancel=False, fail_output=False):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name).resolve() / "fixture.sqlite"
        self.authority = FixtureAuthority()
        self.actor = Session("fixture-owner", "fixture-w09")
        self.output = []

        def answer(timeout):
            return b"CANCEL" if cancel else self.output[-1]["confirm"].encode("ascii")

        def emit(row):
            self.output.append(row)
            if fail_output and row["status"] == "RETAINED_RESULT_VERIFIED":
                raise BrokenPipeError("terminal output unavailable")

        with patch.object(fb.ui, "_new_store", return_value=self.path), \
                patch.object(fb, "FixtureAuthority", return_value=self.authority), \
                patch.object(fb.ui, "_read_line", side_effect=answer), \
                patch.object(fb.ui, "_emit", side_effect=emit):
            if fail_output:
                return fb.ui.main(["--work", "unused", "--fallback"], installed_root=folder.name)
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

    def test_exact_submit_outcome_is_separate_and_does_not_retry(self):
        submit, fallback = State.submit, SyntheticRoute.fallback

        def save(db, actor, cmd, **kwargs):
            if not cmd.command_id.endswith(":result"):
                return submit(db, actor, cmd, **kwargs)
            attempts.append(cmd.command_id)
            if case == "before":
                raise OSError("unconfirmed")
            ack = submit(db, actor, cmd, **kwargs)
            if case == "after":
                raise OSError("unconfirmed")
            if case == "bad_ack":
                return dict(ack, revision=5)
            if case == "interrupted":
                raise KeyboardInterrupt()
            if case == "other_error":
                raise RuntimeError("unconfirmed")
            if case == "conflict":
                raise StateError("command_conflict")
            return ack

        for case in ("normal", "before", "after", "bad_ack", "interrupted", "other_error", "conflict"):
            attempts = []
            with self.subTest(case=case), patch.object(State, "submit", save), \
                    patch.object(SyntheticRoute, "fallback", autospec=True, side_effect=fallback) as call:
                expected = {"normal": ("FIXTURE_CONTINUED", "CONFIRMED_SYNTHETIC_FALLBACK"),
                            "after": ("RETAINED_RESULT_VERIFIED", "ACK_UNCONFIRMED_NO_REPLAY")}
                status, reason = expected.get(case, ("UNKNOWN", "CONTINUATION_UNCONFIRMED"))
                self.assertEqual(self.exercise(), dict(status=status, reason=reason,
                                                       synthetic_only=True, release=False))
                self.assertEqual(len(attempts), 1)
                self.assertEqual(call.call_count, 1)
                self.assertEqual("result" in self.rows(), case != "before")

    def test_retained_proof_requires_frozen_preimage_and_both_exact_rows(self):
        submit = State.submit

        def save(db, actor, cmd, **kwargs):
            if not cmd.command_id.endswith(":result"):
                return submit(db, actor, cmd, **kwargs)
            if case == "linked_data":
                # A linked Command body could otherwise change the expected
                # result and the persisted command/history pair together.
                cmd.payload["body"]["result_sha256"] = "0" * 64
            submit(db, actor, cmd, **kwargs)
            if case == "hash":
                db._db.execute("UPDATE command SET request_hash=? WHERE id=?", ("0" * 64, cmd.command_id))
            if case == "receipt":
                db._db.execute("UPDATE command SET result=? WHERE id=?", (b"{}", cmd.command_id))
            if case == "history":
                db._db.execute("UPDATE record SET body=? WHERE id=?", (b"{}", cmd.command_id))
            if case == "primary_missing":
                db._db.execute("DELETE FROM command WHERE id=?", (legacy._key(fb._TASK, "claim"),))
            if case == "water":
                db.authority._high_water -= 1
            if case == "transaction":
                db._db.execute("BEGIN")
            raise OSError("unconfirmed")

        for case in ("linked_data", "hash", "receipt", "history", "primary_missing", "water", "transaction"):
            with self.subTest(case=case), patch.object(State, "submit", save):
                self.assertEqual(self.exercise()["status"], "UNKNOWN")

    def test_delivery_checks_alternate_window_not_spent_primary(self):
        submit = State.submit

        def save(db, actor, cmd, **kwargs):
            nonlocal now
            ack = submit(db, actor, cmd, **kwargs)
            if cmd.command_id.endswith(":no-effect"):
                now += 24_000
            if cmd.command_id.endswith(":result"):
                # Primary expires at 31s; alternate at 55s.
                now = {"primary_expired": 31_000, "alternate_expired": 55_000, "rollback": 24_999}[case]
                if missing:
                    raise OSError("unconfirmed")
            return ack

        for missing in (False, True):
            for case in ("primary_expired", "alternate_expired", "rollback"):
                now = 1_000
                with self.subTest(case=case, missing=missing), patch.object(State, "submit", save), \
                        patch.object(fb, "_now", lambda: now):
                    status = self.exercise()["status"]
                    good = "RETAINED_RESULT_VERIFIED" if missing else "FIXTURE_CONTINUED"
                    self.assertEqual(status, good if case == "primary_expired" else "UNKNOWN")
                    self.assertEqual(len(self.rows()), 5)

    def test_current_authority_and_route_required_until_terminal_close(self):
        submit, read, close, fallback = State.submit, fb._read, State.close, SyntheticRoute.fallback

        def record(route, *args, **kwargs):
            routes.append(route)
            return fallback(route, *args, **kwargs)

        def save(db, actor, cmd, **kwargs):
            ack = submit(db, actor, cmd, **kwargs)
            if cmd.command_id.endswith(":result") and missing:
                raise OSError("unconfirmed")
            return ack

        def checked(db, actor, records, request, pin):
            rows = read(db, actor, records, request, pin)
            if "result" in rows:
                final_reads.append(db)
                if case == "revoked":
                    db.authority.set_grant(actor, read=False, write=False)
                if case == "new_epoch":
                    db.authority.set_grant(actor, read=True, write=True)
                if case == "route":
                    routes[0]._fallback = None
                if case == "endpoint":
                    routes[0]._registry.clear()
                if case == "interruption":
                    raise KeyboardInterrupt()
            return rows

        def closing_store(db):
            close(db)
            if final_reads and final_reads[-1] is db and case == "close_failure":
                raise OSError("unconfirmed")

        for missing in (False, True):
            for case in ("revoked", "new_epoch", "route", "endpoint", "interruption", "close_failure"):
                routes, final_reads = [], []
                with self.subTest(case=case, missing=missing), patch.object(State, "submit", save), \
                        patch.object(fb, "_read", checked), patch.object(State, "close", closing_store), \
                        patch.object(SyntheticRoute, "fallback", record):
                    self.assertEqual(self.exercise()["status"], "UNKNOWN")
                    self.assertEqual((len(routes), len(final_reads)), (1, 1))

    def test_failed_terminal_write_is_not_retried(self):
        submit = State.submit
        attempts = []

        def save(db, actor, cmd, **kwargs):
            ack = submit(db, actor, cmd, **kwargs)
            if cmd.command_id.endswith(":result"):
                attempts.append(cmd.command_id)
                raise OSError("unconfirmed")
            return ack

        with patch.object(State, "submit", save):
            self.assertEqual(self.exercise(fail_output=True), 2)
        self.assertEqual(len(attempts), 1)
        self.assertEqual([row["status"] for row in self.output],
                         ["SUSPENDED", "PRIMARY_REVIEW", "NO_EFFECT", "RETAINED_RESULT_VERIFIED"])
        self.assertEqual(len(self.rows()), 5)
