import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from distillflow import fixture_shared_memory as shared, fixture_shared_memory_restart as restart

from distillflow.contracts import Command
from distillflow.fixture_shared_memory import (
    FixtureSharedMemory, PublicationDenied, ROUTES,
)
from distillflow.recovery import restore_backup
from distillflow.state import FixtureAuthority, Session, State, canonical, digest


class SharedMemory(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.p = Session("fixture-alice", "fixture-p1")
        self.q = Session("fixture-bob", "fixture-p2")
        self.alt = Session("fixture-other", "fixture-p2")
        self.wrong_project = Session("fixture-bob", "fixture-p3")
        self.a = FixtureAuthority()
        self.a.set_grant(self.p, read=True, write=True, export=True, backup=True)
        for recipient in (self.q, self.alt, self.wrong_project):
            self.a.set_grant(recipient, read=True)
        self.db = State(self.root / "live.db", self.a, create=True)
        self.addCleanup(self.db.close)
        self.db.create_project(self.p)
        self.payload = b"public synthetic memory"
        self.pin = digest(self.payload)
        self.memory = FixtureSharedMemory(self.db, publisher=self.p)
        self.put("fixture-note", "synthetic_exportable")
        self.put("fixture-local", "synthetic_local_only")
        self.put("fixture-unmarked", "synthetic_exportable", source="not-this-fixture")

    def put(self, aid, retention, source="fixture-w08"):
        rev = self.db.revision(self.p)
        return self.db.submit(self.p, Command(
            "1", aid, self.p.principal_id, self.p.project_id, str(rev),
            "put_artifact", {"id": aid, "bytes_hex": self.payload.hex(),
                             "content_type": "text/plain", "source": source,
                             "retention_class": retention}))

    def publish(self, **changes):
        fields = dict(artifact_id="fixture-note", source_sha256=self.pin, recipient=self.q,
                      purpose="fixture-review", expected_epoch=0)
        actor = changes.pop("actor", self.p)
        fields.update(changes)
        return self.memory.publish(actor, **fields)

    def derive(self, published, route="ref", actor=None, purpose="fixture-review"):
        return self.memory.derive(actor or self.q, published, purpose=purpose, route=route)

    def consume(self, ref, route="ref", actor=None, purpose="fixture-review"):
        return self.memory.consume(actor or self.q, ref, purpose=purpose, route=route)

    def test_finite_invalid_inputs_leave_epoch_and_unlimited_mode_intact(self):
        for bad in (True, 0, -1, 1.0, float("nan"), float("inf"), 2**63, "1"):
            with self.subTest(lifetime=bad), self.assertRaises(PublicationDenied):
                self.publish(lifetime_ns=bad)
        for bad in (False, -1, None, 4.0):
            with patch.object(shared, "monotonic_ns", return_value=bad), self.assertRaises(
                    PublicationDenied):
                self.publish(lifetime_ns=1)
        with patch.object(shared, "monotonic_ns", side_effect=OSError("fixture-internal")):
            with self.assertRaisesRegex(PublicationDenied, "^FIXTURE_PUBLICATION_UNAVAILABLE$"):
                self.publish(lifetime_ns=1)
            rec = self.publish()
            self.assertEqual(rec.epoch, 1)
            self.assertIsNone(rec.deadline_ns)
            self.assertEqual(self.consume(self.derive(rec)), self.payload)

    def test_finite_cutoff_all_routes_and_explicit_new_epoch(self):
        with patch.object(shared, "monotonic_ns", return_value=10) as clock:
            old = self.publish(lifetime_ns=5)
            self.assertEqual(old.deadline_ns, 15)
            clock.return_value = 14
            refs = {kind: self.derive(old, kind) for kind in ROUTES}
            for kind, ref in refs.items():
                self.assertEqual(self.consume(ref, kind), self.payload)
            clock.return_value = 15
            with patch.object(self.db, "read_artifact", wraps=self.db.read_artifact) as read:
                for kind, ref in refs.items():
                    self.assertRaises(PublicationDenied, self.derive, old, kind)
                    self.assertRaises(PublicationDenied, self.consume, ref, kind)
                clock.return_value = 14
                self.assertRaises(PublicationDenied, self.derive, old)
                read.assert_not_called()
            clock.return_value = 20
            epoch = self.memory.revoke(self.p, artifact_id=old.artifact_id, expected_epoch=1)
            fresh = self.publish(expected_epoch=epoch, lifetime_ns=5)
            self.assertEqual((fresh.epoch, fresh.deadline_ns), (3, 25))
            for kind, ref in refs.items():
                self.assertRaises(PublicationDenied, self.consume, ref, kind)
                self.assertEqual(self.consume(self.derive(fresh, kind), kind), self.payload)

    def test_finite_uncertain_or_regressed_clock_latches_denial(self):
        epoch = 0
        with patch.object(shared, "monotonic_ns") as clock:
            for lost in (101, None, True):
                clock.return_value = 100
                record = self.publish(lifetime_ns=10, expected_epoch=epoch)
                clock.return_value = 102
                ref = self.derive(record)
                clock.return_value = lost
                self.assertRaises(PublicationDenied, self.consume, ref)
                clock.return_value = 103
                self.assertRaises(PublicationDenied, self.derive, record)
                epoch = self.memory.revoke(self.p, artifact_id=record.artifact_id,
                                           expected_epoch=record.epoch)

    def test_finite_legacy_seal_cannot_implicitly_clear_deadline(self):
        current, retain = Mock(return_value=None), Mock()
        with patch.object(shared, "monotonic_ns", return_value=20), patch.object(
                self.db, "backup_project", wraps=self.db.backup_project) as backup:
            rec = self.publish(lifetime_ns=10)
            stripped = replace(rec, deadline_ns=None)
            self.assertRaises(PublicationDenied, self.derive, stripped)
            for candidate in (rec, stripped):
                self.assertRaises(PublicationDenied, restart.seal, self.memory, self.p,
                                  candidate, current=current, retain=retain)
            backup.assert_not_called()
            current.assert_not_called()
            retain.assert_not_called()
            self.assertFalse(self.memory._restart_required)
            self.assertEqual(self.consume(self.derive(rec)), self.payload)

    def test_finite_no_release_after_slow_read_even_for_direct_access(self):
        read = self.db.read_artifact
        epoch = 0
        with patch.object(shared, "monotonic_ns") as clock:
            def slow(*args):
                raw = read(*args)
                self.assertEqual(raw, self.payload)
                clock.return_value = 25
                return raw

            for operation in (self.derive, self.consume):
                clock.return_value = 20
                rec = self.publish(lifetime_ns=5, expected_epoch=epoch)
                arg = rec if operation == self.derive else self.derive(rec)
                with patch.object(self.db, "read_artifact", side_effect=slow) as observed:
                    self.assertRaises(PublicationDenied, operation, arg)
                    observed.assert_called_once()
                epoch = self.memory.revoke(self.p, artifact_id=rec.artifact_id,
                                           expected_epoch=rec.epoch)

    def test_explicit_publication_and_current_scope(self):
        with self.assertRaises(PublicationDenied):
            self.derive(None)
        rec = self.publish()
        for kind in ROUTES:
            with self.subTest(route=kind):
                ref = self.derive(rec, kind)
                self.assertEqual(self.consume(ref, kind), self.payload)
                self.assertNotIn(self.payload, vars(ref).values())
                with self.assertRaises(PublicationDenied):
                    self.consume(ref, kind, self.alt)
                with self.assertRaises(PublicationDenied):
                    self.consume(ref, kind, self.wrong_project)
                with self.assertRaises(PublicationDenied):
                    self.consume(ref, kind, purpose="fixture-wrong-purpose")

    def test_nonexportable_and_unmarked_rejected(self):
        for aid in ("fixture-local", "fixture-unmarked", "fixture-missing"):
            with self.subTest(aid=aid), self.assertRaises(PublicationDenied):
                self.publish(artifact_id=aid)

    def test_invalid_publication_does_not_advance_epoch(self):
        for fields in (dict(source_sha256="f"*64), dict(actor=self.alt),
                       dict(recipient=self.p), dict(recipient=Session("bob", "p2")),
                       dict(expected_epoch=True)):
            with self.subTest(fields=fields), self.assertRaises(PublicationDenied):
                self.publish(**fields)
        self.assertEqual(self.publish().epoch, 1)

    def test_scope_grants_required_currently(self):
        self.a.set_grant(self.q)
        with self.assertRaises(PublicationDenied):
            self.publish()
        self.a.set_grant(self.q, read=True)
        self.a.set_grant(self.p, read=True, write=True, export=False)
        with self.assertRaises(PublicationDenied):
            self.publish()

    def test_revocation_invalidates_four_routes_even_after_republication(self):
        first = self.publish()
        cached = {kind: self.derive(first, kind) for kind in ROUTES}
        for actor, epoch in [(self.alt,1), (self.p,0)]:
            with self.assertRaises(PublicationDenied):
                self.memory.revoke(actor, artifact_id=first.artifact_id, expected_epoch=epoch)
        self.assertEqual(self.memory.revoke(self.p, artifact_id=first.artifact_id,
                                           expected_epoch=1), 2)
        for kind, ref in cached.items():
            with self.subTest(route=kind), self.assertRaises(PublicationDenied):
                self.consume(ref, kind)
        with self.assertRaises(PublicationDenied):
            self.publish(expected_epoch=0)
        second = self.publish(expected_epoch=2)
        self.assertEqual(second.epoch, 3)
        for kind, ref in cached.items():
            with self.subTest(route=kind):
                with self.assertRaises(PublicationDenied):
                    self.consume(ref, kind)
                self.assertEqual(self.consume(self.derive(second, kind), kind), self.payload)

    def test_acl_epoch_change_and_regrant_does_not_reactivate(self):
        rec = self.publish()
        old = self.derive(rec)
        self.a.set_grant(self.q)
        with self.assertRaises(PublicationDenied):
            self.consume(old)
        self.a.set_grant(self.q, read=True)
        with self.assertRaises(PublicationDenied):
            self.consume(old)
        with self.assertRaises(PublicationDenied):
            self.derive(rec)

    def test_mixed_route_record_or_instance_rejected(self):
        rec = self.publish()
        with self.assertRaises(PublicationDenied):
            self.derive(replace(rec))
        ref = self.derive(rec)
        with self.assertRaises(PublicationDenied):
            self.consume(ref, "cache")
        with self.assertRaises(PublicationDenied):
            self.derive(rec, "new-route")
        new = FixtureSharedMemory(self.db, publisher=self.p)
        new.publish(self.p, artifact_id=rec.artifact_id, source_sha256=self.pin,
                    recipient=self.q, purpose=rec.purpose, expected_epoch=0)
        with self.assertRaises(PublicationDenied):
            new.consume(self.q, ref, purpose=rec.purpose, route="ref")

    def test_restricted_restore_cannot_mint_publication(self):
        backup = self.db.backup_project(self.p)
        path = self.root / "restored.db"
        restore_backup(backup, self.a, self.p, path,
                       expected_digest=digest(canonical(backup)))
        with closing(State(path, self.a, restricted=True)) as restored:
            self.assertEqual(restored.read_artifact(self.p, "fixture-note"), self.payload)
            restricted = FixtureSharedMemory(restored, publisher=self.p)
            with self.assertRaises(PublicationDenied):
                restricted.publish(self.p, artifact_id="fixture-note", source_sha256=self.pin,
                                   recipient=self.q, purpose="fixture-review", expected_epoch=0)
