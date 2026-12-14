"""Local synthetic reconciliation cannot authorize registration or a replay."""
import contextlib
from pathlib import Path
import sqlite3
import tempfile
import unittest

from admission_journal import Fields, SyntheticJournal


class Reconcile(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.dbfile = self.root / "nc05-synthetic-outer.sqlite"
        self.j = SyntheticJournal(self.root)
        self.pin = dict(zip(Fields, (str(i)*64 for i in range(1, 7))))

    def check(self, reason, phase=None, pin=None):
        row = SyntheticJournal(self.root).reconcile_attempt(
            self.pin if pin is None else pin)
        self.assertEqual(row, dict(state="HOLD", reason=reason, phase=phase,
                                   listener_allowed=False, dispatch=False,
                                   retry=False, qualification=False))

    def test_missing_store_not_created(self):
        self.check("BAD_OR_UNAVAILABLE_JOURNAL")
        self.assertFalse(self.dbfile.exists())

    def test_empty_local_is_not_absence(self):
        self.j.provision_fixture()
        self.check("LOCAL_NO_MATCH_NOT_ABSENCE")

    def test_all_binding_changes_are_unresolved(self):
        self.j.provision_fixture()
        self.j.record_prearm(self.pin)
        self.j.record_mock_receipt(self.pin)
        for key in Fields:
            with self.subTest(key=key):
                self.check("LOCAL_MARKER_CONFLICT", pin=self.pin | {key: "f"*64})

    def test_exact_both_phases_no_writes(self):
        self.j.provision_fixture()
        self.j.record_prearm(self.pin)
        for name, phase in (("LOCAL_PREARM_READBACK_ONLY", "PREARMED_UNRESOLVED"),
                            ("LOCAL_MOCK_RECEIPT_READBACK_ONLY", "RECEIVED_UNRESOLVED")):
            if phase == "RECEIVED_UNRESOLVED":
                self.j.record_mock_receipt(self.pin)
            before = self.dbfile.read_bytes()
            self.check(name, phase)
            self.check(name, phase)
            self.assertEqual(self.dbfile.read_bytes(), before)
            self.assertEqual(list(self.root.iterdir()), [self.dbfile])

    def test_reserved_writer_allows_only_committed_snapshot(self):
        self.j.provision_fixture()
        self.j.record_prearm(self.pin)
        with contextlib.closing(sqlite3.connect(self.dbfile)) as writer:
            writer.execute("BEGIN IMMEDIATE")
            writer.execute("INSERT INTO received SELECT lineage, wire FROM prearm")
            self.check("LOCAL_PREARM_READBACK_ONLY", "PREARMED_UNRESOLVED")
            writer.commit()
            self.check("LOCAL_MOCK_RECEIPT_READBACK_ONLY", "RECEIVED_UNRESOLVED")

    def test_exclusive_writer_fails_without_retry(self):
        self.j.provision_fixture()
        with contextlib.closing(sqlite3.connect(self.dbfile)) as writer:
            writer.execute("BEGIN EXCLUSIVE")
            self.check("BAD_OR_UNAVAILABLE_JOURNAL")

    def test_inconsistent_mock_rows_do_not_advance(self):
        self.j.provision_fixture()
        self.j.record_prearm(self.pin)
        self.j.record_mock_receipt(self.pin)
        with contextlib.closing(sqlite3.connect(self.dbfile)) as db:
            db.execute("UPDATE received SET wire='inconsistent fixture'")
            db.commit()
            self.check("LOCAL_RECEIPT_CONFLICT")
            db.execute("DELETE FROM prearm")
            db.commit()
            self.check("LOCAL_MARKER_CONFLICT")

    def test_closed_wal_is_not_a_read_only_fixture(self):
        self.j.provision_fixture()
        self.j.record_prearm(self.pin)
        with contextlib.closing(sqlite3.connect(self.dbfile)) as db:
            self.assertEqual(db.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
        self.assertEqual(list(self.root.iterdir()), [self.dbfile])
        before = self.dbfile.read_bytes()
        self.check("BAD_OR_UNAVAILABLE_JOURNAL")
        self.assertEqual(list(self.root.iterdir()), [self.dbfile])
        self.assertEqual(before, self.dbfile.read_bytes())

    def test_invalid_input_unavailable(self):
        self.j.provision_fixture()
        for value in ("0"*64, "A"*64, 3, True, "f"*64+"\n"):
            with self.subTest(value=value):
                self.check("BAD_OR_UNAVAILABLE_JOURNAL", pin=self.pin | {"request": value})


if __name__ == "__main__":
    unittest.main()
