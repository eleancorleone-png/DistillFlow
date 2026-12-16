"""Regression for the scoped W11 synthetic review's composition, not sources."""
from hashlib import sha256
import json
import unittest

from distillflow.fixture_evidence_review import review_fixture_send
from distillflow.meter import IndependentCollector
from distillflow.r40_q01_observation import Dispatch
from distillflow.state import StateError


def pin(raw):
    return sha256(raw).hexdigest()


class FixtureReview(unittest.TestCase):
    def setUp(self):
        self.scope = ("fixture-task", "fixture-pair", "candidate", "fixture-contract")
        self.request = b"public-fixture:review one"
        self.dispatch = Dispatch("fixture-event", self.request, "1" * 64, "2" * 64, "3" * 64)
        self.event = dict(zip(("task", "pair", "arm", "contract"), self.scope))
        self.event.update(event_id=self.dispatch.event, step="fixture-step", action="send",
                          source=pin(self.request), revision="fixture-revision", acl_epoch=4,
                          span=[0, len(self.request)], tokens=2)
        self.collector = IndependentCollector(*self.scope)
        self.record(self.collector, self.event)
        self.seal = self.collector.seal()["directory_sha256"]
        self.row = dict(event=self.dispatch.event, request_sha256=pin(self.request),
                        authority_sha256=self.dispatch.authority_sha256,
                        tokenizer_sha256=self.dispatch.tokenizer_sha256,
                        renderer_sha256=self.dispatch.renderer_sha256,
                        spans=[[0, len(self.request), "payload", 2]], observed_tokens=2)

    @staticmethod
    def record(collector, event):
        collector.observe(**{k: event[k] for k in
                          ("event_id", "step", "action", "source", "revision",
                           "span", "tokens", "acl_epoch")})

    def inputs(self, **change):
        obs = json.dumps({"profile": "Q01-OBSERVATION-INTAKE/1", "events":[self.row]}).encode()
        data = dict(collector=self.collector, scope=self.scope, dispatch=self.dispatch,
                    directory_sha256=self.seal, observer_sha256=pin(obs), observer_receipt=obs,
                    observed_body=self.request, candidate_event=self.event, step="fixture-step",
                    revision="fixture-revision", acl_epoch=4)
        data.update(change)
        return data

    def assert_hold(self, reason, **change):
        report = review_fixture_send(**self.inputs(**change))
        self.assertEqual((report["status"], report["reason"]), ("HOLD", reason))
        self.assert_held_flags(report)

    def assert_held_flags(self, report):
        self.assertIsNone(report["physical_tokens"])
        for key in ("formal_acceptance", "authority_proven", "execution_authorized",
                    "retry_authorized", "release_authorized"):
            self.assertIs(report[key], False)
        self.assertNotIn("observer_reported_total", report)

    def test_all_match_without_creating_authority_or_measurement(self):
        started = self.collector.seal()
        report = review_fixture_send(**self.inputs())
        self.assertEqual(report["status"], "FIXTURE_SEND_CORROBORATED_NOT_QUALIFIED")
        self.assert_held_flags(report)
        self.assertEqual(review_fixture_send(**self.inputs()), report)
        self.assertEqual(self.collector.seal(), started)

    def test_valid_individual_packets_but_counter_disagreement_hold(self):
        self.row["spans"][0][-1] = self.row["observed_tokens"] = 3
        self.assert_hold("SCOPED_FIXTURE_COUNTER_DISAGREEMENT")

    def test_same_wire_different_occurrence_or_revision_do_not_join(self):
        for patch in (dict(event_id="fixture-other"), dict(task="fixture-other"),
                      dict(revision="fixture-other"), dict(acl_epoch=3),
                      dict(source="0"*64), dict(action="read"), dict(span=[0, True])):
            with self.subTest(patch=patch):
                self.assert_hold("EVENT_SCOPE_OR_WIRE_MISMATCH",
                                 candidate_event=dict(self.event, **patch))

    def test_missing_unknown_or_wrong_observer_never_pass(self):
        self.assert_hold("FIXTURE_EVENT_UNKNOWN", candidate_event=dict(self.event, tokens=None))
        self.assert_hold("OBSERVER_RECEIPT_MISMATCH", observer_receipt=None)
        self.assert_hold("OBSERVER_RECEIPT_MISMATCH", observer_sha256="0"*64)
        self.assert_hold("OBSERVER_RECEIPT_MISMATCH", observed_body=self.request + b"x")
        self.assert_hold("SEALED_DIRECTORY_UNAVAILABLE", collector=IndependentCollector(*self.scope))
        self.assert_hold("SEALED_DIRECTORY_MISMATCH", directory_sha256="0"*64)

    def test_conflicting_fixture_observation_not_hidden_by_correct_candidate(self):
        collector = IndependentCollector(*self.scope)
        self.record(collector, self.event)
        with self.assertRaises(StateError):
            self.record(collector, dict(self.event, tokens=7))
        self.assert_hold("SEALED_DIRECTORY_MISMATCH", collector=collector,
                         directory_sha256=collector.seal()["directory_sha256"])


if __name__ == "__main__":
    unittest.main()
