"""Dual-store synthetic readback; no system role, endpoint, or original."""
from contextlib import closing
from dataclasses import replace
import multiprocessing as mp
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
if not (HERE / "nc05_consume.py").is_file():
    sys.path.insert(0, str(HERE.parents[2] / "model-tools" / "q04-nc05-native-fixed-entry-r1"))
import nc05_consume as issuer
import test_nc05_consume as fixture
from admission_journal import SyntheticJournal
from reconcile_pair import fixture_pair_reference, reconcile_pair


def outer_commit_probe(path):
    """Exercise the OS lock, not the parent's in-process SQLite lock table."""
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=0.0)) as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("INSERT INTO received SELECT lineage, wire FROM prearm").rowcount != 1:
            raise AssertionError("missing synthetic prearm")
        try:
            db.commit()
        except sqlite3.OperationalError as exc:
            code = getattr(exc, "sqlite_errorcode", None)
            # Keep the existing Python 3.10 fallback for SQLITE_BUSY only.
            if not (str(exc) == "database is locked" if code is None else
                    (code & 0xff) == sqlite3.SQLITE_BUSY):
                raise
            db.rollback()
            raise SystemExit(43)


class Pair(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.store, self.p = fixture.setup(self.root)
        self.journal = SyntheticJournal(self.root)
        self.journal.provision_fixture()
        self.pin = dict(lineage=fixture.digest("lineage").hex(),
                        attempt=self.p.attempt.hex(), boot=self.p.host_epoch.hex(),
                        registration=self.p.registration.hex(), release=self.p.release.hex(),
                        request=fixture.digest("request").hex())
        self.ref = fixture_pair_reference(self.pin, self.p)

    def prearm(self):
        self.assertEqual(self.journal.record_prearm(self.pin)["reason"], "LOCAL_MARKER_ONLY")

    def check(self, reason, outer=None, inner=None, **override):
        args = dict(scratch=self.root, outer=self.pin, store=self.store, pins=self.p,
                    expected_reference=self.ref)
        result = reconcile_pair(**(args | override))
        self.assertEqual(result, dict(
            state="HOLD", history="UNKNOWN", reason=reason, outer_phase=outer,
            issuer_state=inner, authority=False, dispatch=False, retry=False,
            qualification=False, permits_registration=False, listener_allowed=False))

    def child(self, target, code, *args):
        child = mp.get_context("spawn").Process(target=target, args=args or (self.store, self.p))
        try:
            child.start()
            child.join(15)
            self.assertEqual(child.exitcode, code)
        finally:
            if child.is_alive():
                child.kill()
                child.join(5)
            child.close()

    def test_pending_process_exit(self):
        self.prearm()
        self.child(fixture.stop_at_pending, 17)
        self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_PENDING")

    def test_lost_consumed_ack_never_resubmits(self):
        self.prearm()
        self.child(fixture.lost_ack, 0)
        before = {p.name:p.read_bytes() for p in self.root.iterdir()}
        for _ in range(2):
            self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_CONSUMED")
        self.assertEqual(before, {p.name:p.read_bytes() for p in self.root.iterdir()})

    def test_retained_record_matches_cng_vector_and_survives_revocation(self):
        # Known answer #5, W07-R2-NATIVE-COMPILE-AND-DEFENSIVE-20261214/
        # q04/test_nc05_control_hash_r1.c. This test does not invoke Windows.
        ref = "9b568c354a17f36be78a086034c44a47ebd5ba3a2293554e1bbc0bc81c8b353a"
        self.prearm()
        self.assertEqual(fixture.use(self.store, self.p, 12)["record_sha256"], ref)
        self.check("LOCAL_PAIR_RECORD_MATCH_ONLY", "PREARMED_UNRESOLVED", "HOLD_CONSUMED",
                   expected_record_sha256=ref)
        issuer.revoke(self.store, self.p)
        self.journal.record_mock_receipt(self.pin)
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        with patch.object(issuer, "consume") as consume, patch.object(issuer, "revoke") as revoke:
            self.check("LOCAL_PAIR_RECORD_MATCH_ONLY", "RECEIVED_UNRESOLVED",
                       "HOLD_CONSUMED_REVOKED", expected_record_sha256=ref)
            consume.assert_not_called()
            revoke.assert_not_called()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_same_binding_different_commit_is_not_the_retained_record(self):
        # A different fixture can have identical #17 inputs and state but
        # a different in-window tick. Never retry on either store.
        self.prearm()
        other = self.root / "other"
        other.mkdir()
        store, pins = fixture.setup(other)
        self.assertEqual(pins, self.p)
        ref = fixture.use(store, pins, 11)["record_sha256"]
        ack = fixture.use(self.store, self.p, 12)["record_sha256"]
        self.assertNotEqual(ref, ack)
        self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_CONSUMED")
        self.check("ISSUER_RECORD_CONFLICT", "PREARMED_UNRESOLVED", "HOLD_CONSUMED",
                   expected_record_sha256=ref)
        # A matching column alone must not hide a broken tick/receipt join.
        with closing(sqlite3.connect(self.store.path)) as db:
            db.execute("UPDATE nc05 SET receipt=?", (bytes.fromhex(ref),))
            db.commit()
        self.check("ISSUER_UNRESOLVED", "PREARMED_UNRESOLVED", expected_record_sha256=ref)

    def test_unconfirmed_record_does_not_fill_in_pending_or_ready(self):
        self.prearm()
        kw = dict(expected_record_sha256=fixture.digest("unconfirmed").hex())
        self.check("ISSUER_RECORD_UNCONFIRMED", "PREARMED_UNRESOLVED", "HOLD_READY", **kw)
        fixture.use(self.store, self.p, self.p.expires)
        self.check("ISSUER_RECORD_UNCONFIRMED", "PREARMED_UNRESOLVED", "HOLD_PENDING", **kw)
        issuer.revoke(self.store, self.p)
        self.check("ISSUER_RECORD_UNCONFIRMED", "PREARMED_UNRESOLVED",
                   "HOLD_PENDING_REVOKED", **kw)

    def test_missing_or_noncanonical_receipt_cannot_downgrade_to_phase_only(self):
        with patch.object(issuer, "reconcile") as read:
            for bad in (None, False, b"a"*64, "", "a"*63, "A"*64, "0"*64, "a"*64+"\n"):
                with self.subTest(value=bad):
                    self.check("PAIR_RECORD_INPUT", expected_record_sha256=bad)
            read.assert_not_called()

    def test_record_comparison_holds_issuer_snapshot(self):
        self.prearm()
        ref = fixture.use(self.store, self.p)["record_sha256"]
        read = issuer._read
        tail = []

        def while_held(db, pins, key):
            observed = read(db, pins, key)
            self.assertTrue(db.in_transaction)
            # Check the receipt query follows _read on this connection
            # before any COMMIT/ROLLBACK, not on a fresh snapshot.
            db.set_trace_callback(tail.append)
            with closing(sqlite3.connect(self.store.path, timeout=0.0)) as writer:
                writer.execute("BEGIN IMMEDIATE")
                writer.execute("UPDATE nc05 SET revoked=1, generation=generation+1")
                with self.assertRaisesRegex(sqlite3.OperationalError, "database is locked"):
                    writer.commit()
                writer.rollback()
            return observed

        with patch.object(issuer, "_read", side_effect=while_held) as nested:
            self.check("LOCAL_PAIR_RECORD_MATCH_ONLY", "PREARMED_UNRESOLVED", "HOLD_CONSUMED",
                       expected_record_sha256=ref)
            nested.assert_called_once()
        self.assertRegex(tail[0].lower(), r"^select .*receipt")
        self.assertEqual(issuer.revoke(self.store, self.p)["state"], "REVOKED_CONSUMED")

    def test_no_outer_history_never_inferred_from_ready(self):
        with patch.object(issuer, "reconcile") as read:
            self.check("LOCAL_NO_MATCH_NOT_ABSENCE")
            read.assert_not_called()

    def test_prearm_and_mock_not_os_terminals(self):
        self.prearm()
        self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_READY")
        self.journal.record_mock_receipt(self.pin)
        self.check("LOCAL_PAIR_READBACK_ONLY", "RECEIVED_UNRESOLVED", "HOLD_READY")
        fixture.use(self.store, self.p)
        self.check("LOCAL_PAIR_READBACK_ONLY", "RECEIVED_UNRESOLVED", "HOLD_CONSUMED")

    def test_revocation_does_not_erase_prearm(self):
        self.prearm()
        issuer.revoke(self.store, self.p)
        self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_READY_REVOKED")

    def test_revocation_does_not_erase_pending(self):
        self.prearm()
        fixture.use(self.store, self.p, self.p.expires)
        issuer.revoke(self.store, self.p)
        self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_PENDING_REVOKED")

    def test_revocation_does_not_erase_consumed(self):
        self.prearm()
        fixture.use(self.store, self.p)
        issuer.revoke(self.store, self.p)
        self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_CONSUMED_REVOKED")

    def test_wrong_outer_inputs_remain_mismatched_even_with_recomputed_pair(self):
        self.prearm()
        for name in self.pin:
            with self.subTest(name=name):
                other = self.pin | {name:fixture.digest("different").hex()}
                result = reconcile_pair(self.root, other, self.store, self.p, self.ref)
                self.assertEqual(result["reason"], "PAIR_REFERENCE_MISMATCH")
                why = ("LOCAL_MARKER_CONFLICT" if name in ("lineage", "request")
                       else "PAIR_SCOPE_MISMATCH")
                result = reconcile_pair(self.root, other, self.store, self.p,
                                        fixture_pair_reference(other, self.p))
                self.assertEqual(result["reason"], why)
                self.assertEqual(result["history"], "UNKNOWN")
                self.assertFalse(result["retry"])

    def test_unshared_grant_digest_is_bound(self):
        self.prearm()
        p = replace(self.p, grant_hash=fixture.digest("different"))
        self.check("PAIR_REFERENCE_MISMATCH", pins=p)
        self.check("ISSUER_UNRESOLVED", "PREARMED_UNRESOLVED", pins=p,
                   expected_reference=fixture_pair_reference(self.pin, p))

    def test_mismatched_store_identity(self):
        self.prearm()
        self.check("ISSUER_UNRESOLVED", "PREARMED_UNRESOLVED",
                   store=replace(self.store, inode=self.store.inode+1))

    def test_missing_store_not_recreated(self):
        self.prearm()
        Path(self.store.path).unlink()
        self.check("PAIR_UNAVAILABLE")
        self.assertFalse(Path(self.store.path).exists())

    def test_outer_writer_cannot_commit_during_nested_read(self):
        self.prearm()
        read = issuer.reconcile
        attempted = []
        def while_held(store, pins):
            with closing(sqlite3.connect(self.journal._path, timeout=0.0)) as db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("INSERT INTO received SELECT lineage, wire FROM prearm")
                with self.assertRaises(sqlite3.OperationalError):
                    db.commit()
                db.rollback()
            attempted.append(True)
            return read(store, pins)
        with patch.object(issuer, "reconcile", side_effect=while_held):
            self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_READY")
        self.assertEqual(attempted, [True])
        self.assertEqual(self.journal.record_mock_receipt(self.pin)["reason"], "MOCK_RECEIPT_ONLY")

    def test_spawned_writer_blocked_only_during_unicode_pair_read(self):
        # Preserve the ordinary fixture as a separate negative control. The
        # nested directory exercises URI escaping and Windows wide paths.
        root = self.root / "合成 # %23"
        root.mkdir()
        store, pins = fixture.setup(root)
        self.assertEqual(pins, self.p)
        journal = SyntheticJournal(root)
        journal.provision_fixture()
        self.assertEqual(journal.record_prearm(self.pin)["reason"], "LOCAL_MARKER_ONLY")
        before = {p.name: p.read_bytes() for p in root.iterdir()}
        self.assertEqual(set(before), {journal._path.name, Path(store.path).name})
        read = issuer.reconcile

        def while_held(s, p):
            self.child(outer_commit_probe, 43, journal._path)
            return read(s, p)

        with patch.object(issuer, "reconcile", side_effect=while_held) as nested:
            self.check("LOCAL_PAIR_READBACK_ONLY", "PREARMED_UNRESOLVED", "HOLD_READY",
                       scratch=root, store=store)
            nested.assert_called_once_with(store, pins)
        self.assertEqual(before, {p.name: p.read_bytes() for p in root.iterdir()})

        # A fresh positive control distinguishes exclusion from a permanently
        # unwritable fixture. This writes a mock receipt, never a real effect.
        self.child(outer_commit_probe, 0, journal._path)
        self.check("LOCAL_PAIR_READBACK_ONLY", "RECEIVED_UNRESOLVED", "HOLD_READY",
                   scratch=root, store=store)
        self.check("LOCAL_NO_MATCH_NOT_ABSENCE")
        # Windows normally refuses rename while a SQLite handle is still open.
        for path in (journal._path, Path(store.path)):
            path.rename(path.with_suffix(".closed")).rename(path)

    def test_outer_wal_cannot_guarantee_shared_rollback_lock(self):
        self.prearm()
        with closing(sqlite3.connect(self.journal._path)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
            self.check("PAIR_UNAVAILABLE")

    def test_closed_wal_fixture_does_not_create_sidecars(self):
        self.prearm()
        for path, why, phase in (
                (self.journal._path, "PAIR_UNAVAILABLE", None),
                (Path(self.store.path), "ISSUER_UNRESOLVED", "PREARMED_UNRESOLVED")):
            with self.subTest(store=path.name):
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
                before = {p.name: p.read_bytes() for p in self.root.iterdir()}
                self.assertEqual(set(before), {self.journal._path.name, Path(self.store.path).name})
                try:
                    self.check(why, phase)
                    self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})
                finally:
                    with closing(sqlite3.connect(path)) as db:
                        self.assertEqual(db.execute("PRAGMA journal_mode=DELETE").fetchone(), ("delete",))

    def test_receipt_cannot_fill_a_lost_marker_on_reopen(self):
        self.prearm()
        self.assertEqual(self.journal.record_mock_receipt(self.pin)["reason"], "MOCK_RECEIPT_ONLY")
        with closing(sqlite3.connect(self.journal._path)) as db:
            db.execute("DELETE FROM prearm")
            db.commit()
        before = {p.name: p.read_bytes() for p in self.root.iterdir()}
        self.check("LOCAL_MARKER_CONFLICT")
        for pin in (self.pin, self.pin | {"lineage": fixture.digest("other").hex()}):
            result = SyntheticJournal(self.root).record_prearm(pin)
            self.assertEqual(result["reason"], "LOCAL_MARKER_CONFLICT")
            self.assertIsNone(result["phase"])
            self.assertFalse(result["retry"])
        with patch.object(issuer, "reconcile") as read:
            self.check("LOCAL_MARKER_CONFLICT")
            read.assert_not_called()
        self.assertEqual(before, {p.name: p.read_bytes() for p in self.root.iterdir()})

    def test_unrelated_orphan_does_not_block_distinct_scope(self):
        other = self.pin | {"lineage": fixture.digest("other").hex(),
                            "attempt": fixture.digest("other attempt").hex()}
        self.assertEqual(self.journal.record_prearm(other)["reason"], "LOCAL_MARKER_ONLY")
        self.assertEqual(self.journal.record_mock_receipt(other)["reason"], "MOCK_RECEIPT_ONLY")
        with closing(sqlite3.connect(self.journal._path)) as db:
            db.execute("DELETE FROM prearm")
            db.commit()
        self.prearm()
        self.assertEqual(self.journal.record_mock_receipt(self.pin)["reason"], "MOCK_RECEIPT_ONLY")
        self.check("LOCAL_PAIR_READBACK_ONLY", "RECEIVED_UNRESOLVED", "HOLD_READY")
        self.assertEqual(self.journal.reconcile_attempt(other)["reason"], "LOCAL_MARKER_CONFLICT")

    def test_conflicting_receipt_not_reported_as_recorded(self):
        self.prearm()
        self.journal.record_mock_receipt(self.pin)
        with closing(sqlite3.connect(self.journal._path)) as db:
            db.execute("UPDATE received SET wire='inconsistent'")
            db.commit()
        for op in (self.journal.record_prearm, self.journal.record_mock_receipt):
            row = op(self.pin)
            self.assertEqual(row["reason"], "LOCAL_RECEIPT_CONFLICT")
            self.assertIsNone(row["phase"])
        self.check("LOCAL_RECEIPT_CONFLICT")

    def test_wrong_attempt_column_is_not_exact_prearm(self):
        self.prearm()
        with closing(sqlite3.connect(self.journal._path)) as db:
            db.execute("UPDATE prearm SET attempt=?", (fixture.digest("wrong").hex(),))
            db.commit()
        before = self.journal._path.read_bytes()
        other = self.pin | {"lineage": fixture.digest("other").hex()}
        self.assertEqual(self.journal.record_prearm(other)["reason"], "LOCAL_MARKER_CONFLICT")
        self.assertEqual(self.journal.record_mock_receipt(self.pin)["reason"], "LOCAL_MARKER_CONFLICT")
        self.assertEqual(before, self.journal._path.read_bytes())
        self.check("LOCAL_MARKER_CONFLICT")

    def test_missing_ref_duplicated_fixture_not_valid(self):
        self.prearm()
        self.check("PAIR_INPUT", expected_reference=None)
        self.check("PAIR_REFERENCE_MISMATCH", expected_reference=b"0" * 32)
        self.check("PAIR_FIXTURE_STORE", store=replace(self.store, path=str(self.journal._path)))


if __name__ == "__main__":
    unittest.main()
