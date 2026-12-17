"""Independent expected literals for W10 task preparation; no model calls."""
import base64
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import control, intent, task_reuse
from distillflow.execution import SyntheticBroker
from distillflow.state import FixtureAuthority, Session, State, StateError, digest


OLD = (b"Goal: run\nRequirement: Do not save backups",
       b"Goal: run\nSuggestion: Do save\nRequirement: Do not save")
NAMES = ("fixtures/w06-literal.txt", "fixtures/w06-suggestion.txt")


class ReuseTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.auth = FixtureAuthority()
        self.actor = Session("fixture-reader", "fixture-w10")
        self.auth.set_grant(self.actor, read=True, write=True)
        self.db = State(Path(folder.name) / "fixture.db", self.auth, create=True)
        self.addCleanup(self.db.close)
        self.db.create_project(self.actor)
        task_reuse.register_examples(self.db, self.actor)
        self.broker = SyntheticBroker(self.auth)
        self.policy = self.broker.policy
        self.policy.set_task(self.actor, "fixture-seed", 1)
        for name, raw in zip(NAMES, OLD):
            op = control.Operation(self.actor, "fixture-seed", 1, "write", name, 0,
                                   "synthetic_local_only", payload=raw, expected_digest=digest(b""))
            self.broker.perform(op, self.policy.approve(op, owner_scope_ref="fixture-seed"))
        self.auth.set_grant(self.actor, read=True)
        self.revision = 0

    def bind(self, raw=OLD[0], actor=None):
        self.revision += 1
        source = intent.Source.capture("fixture-current", raw)
        lane = task_reuse.TaskReuse(self.db, self.broker, actor or self.actor, source, self.revision)
        return lane, source

    def approved(self):
        lane, source = self.bind()
        self.assertEqual(lane.discover(source)["status"], "MATCH")
        lane.approve(self.policy)
        return lane, source

    def hold(self, out, observed="NO_READ_REQUESTED"):
        self.assertEqual((out["status"], out["read_observation"]), ("HOLD", observed))
        self.assertFalse(out["formal_acceptance"])
        self.assertTrue({"candidate", "source", "output_sha256"}.isdisjoint(out))

    def test_two_new_inputs_same_task(self):
        for i in (1, 0):
            lane, src = self.bind(OLD[i].replace(b"\n", b"\r\n") + b"\r\nRequirement: Keep logs")
            before = len(self.broker.fixture_effects())
            with patch.object(self.db, "read_category", side_effect=AssertionError):
                self.assertEqual(lane.discover(src)["status"], "MATCH")
                self.assertFalse(self.policy._tickets)
                lane.approve(self.policy)
                self.assertEqual(before, len(self.broker.fixture_effects()))
                out = lane.prepare(src)
            self.assertEqual(out["status"], "PREPARED")
            self.assertEqual(digest(out["candidate"].encode()), out["output_sha256"])
            doc = json.loads(out["candidate"])
            self.assertEqual(doc["current"], intent.analyze_intent(src))
            self.assertEqual(base64.b64decode(doc["current_original_b64"]), src.raw)
            old = doc["history_reference"]
            self.assertEqual(old["role"], "reference_only")
            self.assertEqual(base64.b64decode(old["original_b64"]), OLD[i])
            self.assertEqual(old["source"]["resource"], NAMES[i])
            self.hold(lane.prepare(src))
            self.assertEqual(before + 1, len(self.broker.fixture_effects()))

    def test_same_shape_and_ambiguous(self):
        lane, src = self.bind(b"Goal: run\nRequirement: Do not remove logs")
        self.assertEqual(lane.discover(src)["status"], "NO_MATCH")
        with self.assertRaises(StateError):
            lane.approve(self.policy)
        for suffix in (b"\nSuggestion: Do save\nRequirement: Do not save",
                       b"\nConflict: file", b"\nRequirement: Do save backups",
                       b"\nRequirement: Do not save backups"):
            lane, src = self.bind(OLD[0] + suffix)
            self.hold(lane.discover(src))
        self.assertEqual(len(self.broker.fixture_effects()), 2)

    def test_unbound_and_task_replacement(self):
        lane, src = self.bind()
        self.assertEqual(lane.discover(src)["status"], "MATCH")
        with self.assertRaises(StateError):
            lane.approve(control.FixturePolicy(self.auth))
        self.hold(lane.prepare(src))
        lane, src = self.approved()
        with self.assertRaises(StateError):
            task_reuse.TaskReuse(self.db, self.broker, self.actor,
                                 intent.Source.capture(src.task_id, OLD[1]), self.revision)
        self.hold(lane.prepare(intent.Source.capture(src.task_id, src.raw + b"\n")))
        lane, src = self.approved()
        self.hold(lane.prepare(replace(src, protected=(intent.Span("value", 6, 9),))))
        lane, src = self.approved()
        self.bind(OLD[1])
        self.hold(lane.prepare(src))
        self.assertEqual(len(self.broker.fixture_effects()), 2)

    def test_owner_and_record_binding(self):
        other = Session("fixture-other", self.actor.project_id)
        self.auth.set_grant(other, read=True)
        lane, src = self.bind(actor=other)
        self.hold(lane.discover(src))
        lane, src = self.approved()
        self.db._db.execute("UPDATE command SET request_hash=? WHERE id='w10-example:68'", ("0"*64,))
        self.hold(lane.prepare(src))
        self.assertEqual(len(self.broker.fixture_effects()), 2)

    def test_unknown_never_retries(self):
        lane, src = self.approved()
        with patch.object(self.broker, "perform", side_effect=TimeoutError) as perform:
            self.hold(lane.prepare(src), "UNVERIFIED")
            self.hold(lane.prepare(src))
            self.assertEqual(perform.call_count, 1)
        self.assertFalse(self.policy._tickets)

    def test_after_effect_rechecks(self):
        lane, src = self.approved()
        perform = self.broker.perform

        def change(*args):
            response = perform(*args)
            self.auth.set_grant(self.actor, read=False)
            self.auth.set_grant(self.actor, read=True)
            return response

        with patch.object(self.broker, "perform", side_effect=change):
            self.hold(lane.prepare(src), "RECORDED")
        lane, src = self.approved()
        with patch.object(task_reuse, "render_intent", return_value=None):
            self.hold(lane.prepare(src), "RECORDED")
        self.assertEqual(len(self.broker.fixture_effects()), 4)
