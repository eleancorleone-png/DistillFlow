"""Focused fault paths for the single live binding, not real authorization."""
from dataclasses import replace
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import control, fixture_published_context as pc, intent, turn_reuse
from distillflow import fixture_shared_memory as shared
from distillflow.contracts import Command
from distillflow.fixture_shared_memory import FixtureSharedMemory, PublicationDenied
from distillflow.state import FixtureAuthority, Session, State, digest


class PublishedContext(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.a = FixtureAuthority()
        self.p = Session("fixture-alice", "fixture-p1")
        self.q = Session("fixture-bob", "fixture-p2")
        self.a.set_grant(self.p, read=True, write=True, export=True, backup=True)
        self.a.set_grant(self.q, read=True)
        self.db = State(Path(tmp.name) / "live.db", self.a, create=True)
        self.addCleanup(self.db.close)
        self.db.create_project(self.p)
        self.raw = b"public synthetic memory"
        self.memory = FixtureSharedMemory(self.db, publisher=self.p)
        self.put("fixture-note")
        self.pub = self.publish(0)
        self.policy = control.FixturePolicy(self.a)
        self.policy.set_task(self.q, pc.TASK_ID, 1)
        self.reader = pc.bind_publication(self.memory, self.pub, self.policy)

    def put(self, key):
        self.db.submit(self.p, Command(
            "1", key, self.p.principal_id, self.p.project_id, str(self.db.revision(self.p)),
            "put_artifact", dict(id=key, bytes_hex=self.raw.hex(), content_type="text/plain",
                                 source="fixture-w08", retention_class="synthetic_exportable")))

    def publish(self, epoch):
        return self.memory.publish(
            self.p, artifact_id="fixture-note", source_sha256=digest(self.raw),
            recipient=self.q, purpose="fixture-review", expected_epoch=epoch)

    def approve(self):
        return self.policy.approve(self.reader.operation, owner_scope_ref="fixture-review")

    def use(self, ticket, reader=None):
        reader = reader or self.reader
        return pc.prepare_task(reader=reader, ticket=ticket, operation=reader.operation,
                               publication=self.pub)

    def finite_binding(self, lifetime_ns=50):
        epoch = self.memory.revoke(self.p, artifact_id="fixture-note", expected_epoch=1)
        self.pub = self.memory.publish(
            self.p, artifact_id="fixture-note", source_sha256=digest(self.raw),
            recipient=self.q, purpose="fixture-review", expected_epoch=epoch, lifetime_ns=lifetime_ns)
        self.reader = pc.bind_publication(self.memory, self.pub, self.policy)

    def test_finite_ticket_expiry_new_ticket_and_publication_cutoff_are_independent(self):
        with patch.object(shared, "monotonic_ns", return_value=10_000_000_000) as ns, patch.object(
                control, "monotonic", return_value=10.0) as seconds:
            self.finite_binding(lifetime_ns=50_000_000_000)
            old = self.approve()
            seconds.return_value = 40.0
            ns.return_value = 40_000_000_000
            self.assertIsNone(self.use(old))
            result = json.loads(self.use(self.approve()))
            self.assertEqual(result["context"], {"published_note": self.raw.decode()})
            self.assertEqual(result["source"]["deadline_ns"], 60_000_000_000)
            rebound = pc.bind_publication(self.memory, self.pub, self.policy)
            self.assertNotEqual(rebound.operation.binding(), self.reader.operation.binding())
            self.reader = rebound
            ticket = self.approve()
            seconds.return_value = 60.0
            ns.return_value = 60_000_000_000
            with patch.object(self.db, "read_artifact", wraps=self.db.read_artifact) as read:
                self.assertIsNone(self.use(ticket))
                self.assertIsNone(self.use(self.approve()))
                self.assertRaises(PublicationDenied, pc.bind_publication,
                                  self.memory, self.pub, self.policy)
                read.assert_not_called()
            self.assertGreater(self.policy._check_ticket(self.reader.operation, ticket), 0)

    def test_finite_publication_expires_on_last_revision_lookup(self):
        encode = pc.canonical
        revision = self.db.revision
        built = []
        with patch.object(shared, "monotonic_ns", return_value=10) as ns, patch.object(
                control, "monotonic", return_value=10.0):
            self.finite_binding()
            token = self.approve()

            def observe(value):
                payload = encode(value)
                if type(value) is dict and value.get("profile") == "DF-W08-CONTEXT/1":
                    built.append(len(payload))
                return payload

            def slow(session):
                actual = revision(session)
                if built:
                    ns.return_value = 60
                return actual

            with patch.object(pc, "canonical", side_effect=observe), patch.object(
                    self.db, "revision", side_effect=slow):
                self.assertIsNone(self.use(token))
            self.assertEqual(len(built), 1)
            self.assertGreater(built[0], 0)
            self.assertNotIn(token, self.policy._tickets)
            self.assertIsNone(self.use(self.approve()))

    def test_finite_result_cannot_omit_deadline(self):
        compose = pc._context

        def omit(*args, **kwargs):
            value = compose(*args, **kwargs)
            value["source"] = dict(value["source"])
            del value["source"]["deadline_ns"]
            return value

        with patch.object(shared, "monotonic_ns", return_value=10):
            self.finite_binding()
            with patch.object(pc, "_context", side_effect=omit) as observed:
                self.assertIsNone(self.use(self.approve()))
                observed.assert_called_once()
            self.assertEqual(json.loads(self.use(self.approve()))["source"]["deadline_ns"], 60)

    def test_live_delivery_matches_selected_inputs_for_both_lifetimes(self):
        assemble = pc._context
        encode = pc.canonical
        cases = (
            lambda row: row.update(extra="unused"),
            lambda row: row.update(task_utf8=pc.TASK_BYTES.decode().strip()),
            lambda row: row["intent"]["protected_spans"].clear(),
            lambda row: row["context"].update(published_note="different fixture note"),
            lambda row: row["source"]["span"].__setitem__(1, 1),
            lambda row: row["preparation"].update(approval_ref=0),
            lambda row: row["preparation"].update(dispatched=0),
        )

        def alter_final_encoding(value):
            payload = encode(value)
            if type(value) is dict and value.get("profile") == "DF-W08-CONTEXT/1":
                changed.append(True)
                return payload + b" "
            return payload

        with patch.object(shared, "monotonic_ns", return_value=10):
            for finite in (False, True):
                if finite:
                    self.finite_binding()
                for index, change in enumerate(cases):
                    with self.subTest(finite=finite, case=index):
                        def alter(*args, **kwargs):
                            row = assemble(*args, **kwargs)
                            change(row)
                            return row

                        ticket = self.approve()
                        with patch.object(pc, "_context", side_effect=alter) as observed:
                            self.assertIsNone(self.use(ticket))
                        observed.assert_called_once()
                        self.assertNotIn(ticket, self.policy._tickets)
                changed = []
                token = self.approve()
                with patch.object(pc, "canonical", side_effect=alter_final_encoding):
                    self.assertIsNone(self.use(token))
                self.assertEqual(changed, [True])
                self.assertNotIn(token, self.policy._tickets)
                # In-place source edits were isolated from the live binding.
                row = json.loads(self.use(self.approve()))
                self.assertEqual(row["task_utf8"], pc.TASK_BYTES.decode())
                self.assertEqual(row["context"], {"published_note": self.raw.decode()})
                self.assertIs(row["preparation"]["dispatched"], False)
                self.assertEqual("deadline_ns" in row["source"], finite)

    def test_baseline_is_not_a_fallback(self):
        original = intent.Source.capture(pc.TASK_ID, pc.TASK_BYTES)
        self.assertEqual(pc.prepare_task(), intent.render_intent(original, representation="json").payload)
        for key in ("reader", "ticket", "operation", "publication"):
            self.assertIsNone(pc.prepare_task(**{key: None}))
        self.assertIsNone(pc.prepare_task(reader=self.reader))

    def test_reader_cannot_be_constructed_or_replaced_with_a_callback(self):
        def forged(*args):
            return b"unapproved"

        with self.assertRaises(TypeError):
            type(self.reader)(self.reader.operation, forged)
        with self.assertRaises(ValueError):
            replace(self.reader, _prepare=forged)
        with self.assertRaises(AttributeError):
            self.reader._prepare = forged
        self.assertIsNone(self.use(object()))
        self.assertIsInstance(self.use(self.approve()), bytes)

    def test_distinct_controller_bindings_do_not_share_read_approval(self):
        second = pc.bind_publication(self.memory, self.pub, self.policy)
        self.assertNotEqual(second.operation.binding(), self.reader.operation.binding())
        token = self.approve()
        self.assertIsNone(self.use(token, second))
        self.assertIsInstance(self.use(token), bytes)
        self.assertIsNone(self.use(token))

    def test_an_overprivileged_recipient_is_not_this_fixture(self):
        epoch = self.memory.revoke(self.p, artifact_id="fixture-note", expected_epoch=1)
        self.a.set_grant(self.q, read=True, write=True)
        other = self.publish(epoch)
        with self.assertRaises(PublicationDenied):
            pc.bind_publication(self.memory, other, self.policy)

    def test_ticket_expires_during_render_even_without_an_acl_change(self):
        now = [100.0]
        render = intent.render_intent

        def slow(*args, **kwargs):
            now[0] += 61
            return render(*args, **kwargs)

        with patch.object(control, "monotonic", side_effect=lambda: now[0]):
            token = self.approve()
            with patch.object(intent, "render_intent", side_effect=slow) as observed:
                self.assertIsNone(self.use(token))
            observed.assert_called_once()
            self.assertIsNone(self.use(token))

    def test_expired_derivation_never_reaches_consume(self):
        now = [100.0]
        derive = self.memory.derive

        def slow_derivation(*args, **kwargs):
            ref = derive(*args, **kwargs)
            now[0] += 61
            return ref

        with patch.object(control, "monotonic", side_effect=lambda: now[0]):
            token = self.approve()
            with patch.object(self.memory, "derive", side_effect=slow_derivation) as observed, patch.object(
                self.memory, "consume", wraps=self.memory.consume
            ) as consume:
                self.assertIsNone(self.use(token))
            observed.assert_called_once()
            consume.assert_not_called()

    def test_ticket_expires_during_final_current_check(self):
        now = [100.0]
        serialized = []
        expired_during_revision = []
        encode = pc.canonical
        revision = self.db.revision

        def note_serialization(obj):
            payload = encode(obj)
            if type(obj) is dict and obj.get("profile") == "DF-W08-CONTEXT/1":
                serialized.append(True)
            return payload

        def slow_revision(session):
            actual = revision(session)
            if serialized:
                now[0] += 61
                expired_during_revision.append(True)
            return actual

        with patch.object(control, "monotonic", side_effect=lambda: now[0]):
            token = self.approve()
            with patch.object(pc, "canonical", side_effect=note_serialization), patch.object(
                self.db, "revision", side_effect=slow_revision
            ):
                self.assertIsNone(self.use(token))
            self.assertEqual(serialized, [True])
            self.assertEqual(expired_during_revision, [True])
            self.assertIsNone(self.use(token))

    def test_reentrant_publisher_change_invalidates_snapshot(self):
        render = intent.render_intent

        def change(*args, **kwargs):
            self.put("fixture-another")
            return render(*args, **kwargs)

        with patch.object(intent, "render_intent", side_effect=change):
            self.assertIsNone(self.use(self.approve()))
        self.assertEqual(self.db.revision(self.p), 2)
        self.assertIsNone(self.use(self.approve()))

    def test_plausible_return_without_loading_does_not_authorize(self):
        fake = turn_reuse.Slice("fixture-note", 0, len(self.raw), self.raw, 0, len(self.raw))
        with patch.object(turn_reuse.TurnStore, "read", return_value=(fake,)) as observed:
            self.assertIsNone(self.use(self.approve()))
        observed.assert_called_once()

    def test_loaded_range_must_match_its_origin_exactly(self):
        read = turn_reuse.TurnStore.read
        for change in (dict(start=False), dict(end=22), dict(label="fixture-other"),
                       dict(data=b"X" * 23), dict(reused_bytes=1, loaded_bytes=22)):
            seen = []

            def alter(*args, **kwargs):
                part, = read(*args, **kwargs)
                seen.append(part.label)
                return (replace(part, **change),)

            with self.subTest(change=change), patch.object(turn_reuse.TurnStore, "read", alter):
                self.assertIsNone(self.use(self.approve()))
                self.assertEqual(seen, ["fixture-note"])
