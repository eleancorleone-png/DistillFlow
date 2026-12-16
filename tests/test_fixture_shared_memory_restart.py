import copy
import tempfile
import unittest
from pathlib import Path

from distillflow.contracts import Command
from distillflow.fixture_shared_memory import FixtureSharedMemory, PublicationDenied, ROUTES
from distillflow.fixture_shared_memory_restart import RestartReview, revoke, seal
from distillflow.state import FixtureAuthority, Session, State, canonical, digest


class SyntheticRestart(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.p = Session("fixture-publisher", "fixture-project-a")
        self.q = Session("fixture-recipient", "fixture-project-b")
        self.other = Session("fixture-other", "fixture-project-b")
        self.a = self.authority()
        self.db = State(Path(tmp)/"live.db", self.a, create=True)
        self.addCleanup(self.db.close)
        self.db.create_project(self.p)
        self.raw = b"synthetic exact restart publication"
        self.db.submit(self.p, Command(
            "1", "fixture-insert", self.p.principal_id, self.p.project_id, "0",
            "put_artifact", {"id":"fixture-memory", "bytes_hex":self.raw.hex(),
                             "content_type":"text/plain", "source":"fixture-w08",
                             "retention_class":"synthetic_exportable"}))
        self.memory = FixtureSharedMemory(self.db, publisher=self.p)
        self.publication = self.memory.publish(
            self.p, artifact_id="fixture-memory", source_sha256=digest(self.raw),
            recipient=self.q, purpose="fixture-review", expected_epoch=0)
        self.held = None
        self.archive = seal(self.memory, self.p, self.publication,
                            current=self.current, retain=self.retain)

    def authority(self, *, actual_recipient=True):
        a = FixtureAuthority()
        a.set_grant(self.p, read=True, write=True, export=True, backup=True)
        a.set_grant(self.q, read=actual_recipient)
        a.set_grant(self.other, read=True)
        return a

    def current(self):
        return copy.deepcopy(self.held)

    def retain(self, value):
        self.held = copy.deepcopy(value)

    def review(self, archive=None, authority=None, *, current=None):
        return RestartReview(authority or self.authority(),
                             self.archive if archive is None else archive,
                             current=self.current if current is None else current)

    def derive(self, review, route, actor=None, purpose="fixture-review"):
        return review.derive(actor or self.q, purpose=purpose, route=route)

    def check_read(self, review, reference, route, actor=None, purpose="fixture-review"):
        return review.consume(actor or self.q, reference, purpose=purpose, route=route)

    def test_active_fresh_authority_rereads_fixed_bytes_all_routes(self):
        a = self.authority()
        review = self.review(authority=a)
        for route in ROUTES:
            with self.subTest(route=route):
                ref = self.derive(review, route)
                self.assertEqual(self.check_read(review, ref, route), self.raw)
                self.assertNotIn(self.raw.hex(), str(ref))
        self.assertIsNone(a._active)
        self.assertIsNone(a._high_water)
        self.assertEqual(a._restricted, {})

    def test_wrong_principal_project_purpose_and_route(self):
        review = self.review()
        reference = self.derive(review, "ref")
        wrong_project = Session(self.q.principal_id, "fixture-other-project")
        for actor, purpose in [(self.other,"fixture-review"),
                               (wrong_project,"fixture-review"),
                               (self.q,"fixture-different")]:
            with self.subTest(actor=actor, purpose=purpose):
                with self.assertRaises(PublicationDenied):
                    self.derive(review, "ref", actor, purpose)
                with self.assertRaises(PublicationDenied):
                    self.check_read(review, reference, "ref", actor, purpose)
        with self.assertRaises(PublicationDenied):
            self.check_read(review, reference, "restore")

    def test_active_checkpoint_alone_does_not_substitute_current_acl(self):
        same_epoch_wrong_grants = self.authority(actual_recipient=False)
        self.assertEqual(same_epoch_wrong_grants.acl_revision, self.a.acl_revision)
        with self.assertRaises(PublicationDenied):
            self.derive(self.review(authority=same_epoch_wrong_grants), "cache")
        newer_grants = self.authority()
        newer_grants.set_grant(self.q, read=True)
        with self.assertRaises(PublicationDenied):
            self.derive(self.review(authority=newer_grants), "cache")

    def test_authority_missing_mismatched_unknown_and_callback_failure(self):
        def failure():
            raise OSError("unavailable")
        wrong = self.current()
        wrong["binding"]["lineage"] = "0"*32
        unknown = self.current()
        unknown.update(status="UNKNOWN", current_epoch=2)
        for current in (lambda: None, lambda: wrong, lambda: unknown, failure,
                        lambda: {"not":"the held checkpoint"}):
            with self.subTest(current=current):
                with self.assertRaises(PublicationDenied):
                    self.derive(self.review(current=current), "restore")

    def test_revocation_denies_old_and_fresh_references_after_archive_replay(self):
        earlier_archive = copy.deepcopy(self.archive)
        early = self.review()
        refs = {route:self.derive(early, route) for route in ROUTES}
        with self.assertRaises(PublicationDenied):
            self.memory.revoke(self.p, artifact_id="fixture-memory", expected_epoch=1)
        committed = revoke(self.memory, self.p, self.publication,
                           current=self.current, retain=self.retain)
        self.assertEqual(committed["status"], "REVOKED")
        self.assertEqual(committed["current_epoch"], 2)
        self.assertEqual(earlier_archive, self.archive)
        self.assertEqual(self.db.read_artifact(self.p, "fixture-memory"), self.raw)
        later = self.review(archive=earlier_archive)
        for route, ref in refs.items():
            with self.subTest(route=route):
                with self.assertRaises(PublicationDenied):
                    self.check_read(later, ref, route)
                with self.assertRaises(PublicationDenied):
                    self.derive(later, route)

    def test_interrupted_revocation_retains_unknown_before_local_mutation(self):
        early = self.review()
        ref = self.derive(early, "index")
        live_ref = self.memory.derive(self.q, self.publication, purpose="fixture-review",
                                      route="index")
        def interrupted(value):
            self.retain(value)
            raise OSError("lost completion after UNKNOWN was retained")
        with self.assertRaises(PublicationDenied):
            revoke(self.memory, self.p, self.publication, current=self.current,
                   retain=interrupted)
        self.assertEqual(self.held["status"], "UNKNOWN")
        self.assertIs(self.memory._records["fixture-memory"], self.publication)
        with self.assertRaises(PublicationDenied):
            self.memory.consume(self.q, live_ref, purpose="fixture-review", route="index")
        later = self.review()
        with self.assertRaises(PublicationDenied):
            self.check_read(later, ref, "index")
        with self.assertRaises(PublicationDenied):
            self.derive(later, "index")

    def test_keeper_failure_before_write_leaves_authoritative_active(self):
        early = self.review()
        old = self.derive(early, "index")
        live = self.memory.derive(self.q, self.publication, purpose="fixture-review", route="index")
        def before_write(checkpoint):
            self.assertEqual(checkpoint["status"], "UNKNOWN")
            raise OSError("definitely failed before keeper write")
        with self.assertRaises(PublicationDenied):
            revoke(self.memory, self.p, self.publication, current=self.current, retain=before_write)
        self.assertEqual(self.current()["status"], "ACTIVE")
        self.assertIs(self.memory._records["fixture-memory"], self.publication)
        with self.assertRaises(PublicationDenied):
            self.memory.consume(self.q, live, purpose="fixture-review", route="index")
        independent = self.review()
        self.assertEqual(self.check_read(independent, old, "index"), self.raw)
        fresh = self.derive(independent, "index")
        self.assertEqual(self.check_read(independent, fresh, "index"), self.raw)

    def test_archive_binding_changed_under_current_authority_is_denied(self):
        for mutator in (
            lambda a: a["binding"].update(source_sha256="f"*64),
            lambda a: a["binding"].update(recipient=["fixture-other", "fixture-project-b"]),
            lambda a: a["backup"]["manifest"].update(backup_id="fixture-resealed"),
            lambda a: a["backup"]["categories"]["user_data"][0].update(bytes_hex="00"),
        ):
            archive = copy.deepcopy(self.archive)
            mutator(archive)
            with self.assertRaises(PublicationDenied):
                self.derive(self.review(archive=archive), "ref")

    def test_held_checkpoint_is_rechecked_after_w02_read(self):
        count = 0
        active = self.current()
        revoked = dict(active, status="REVOKED", current_epoch=2)
        def change():
            nonlocal count
            count += 1
            return active if count == 1 else revoked
        with self.assertRaises(PublicationDenied):
            self.derive(self.review(current=change), "restore")
        self.assertEqual(count, 2)

    def test_no_cross_project_backup_substitution(self):
        other_archive = copy.deepcopy(self.archive)
        backup = other_archive["backup"]
        backup["manifest"]["project_id"] = self.q.project_id
        other_archive["binding"]["backup_sha256"] = digest(canonical(backup))
        checkpoint = self.current()
        checkpoint["binding"] = other_archive["binding"]
        with self.assertRaises(PublicationDenied):
            self.derive(self.review(archive=other_archive, current=lambda: checkpoint), "ref")
