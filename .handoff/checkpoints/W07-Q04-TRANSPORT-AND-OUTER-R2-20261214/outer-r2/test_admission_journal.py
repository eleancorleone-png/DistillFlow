import tempfile
import unittest
from pathlib import Path
import sqlite3
from admission_journal import SyntheticJournal, Fields


class JournalTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.p = Path(self.tmp.name)
        self.x = SyntheticJournal(self.p)
        self.x.provision_fixture()
        self.pin = dict(zip(Fields, (str(i) * 64 for i in range(1, 7))))

    def reason(self, receipt, expected, phase=None):
        self.assertEqual(receipt["state"], "HOLD")
        self.assertEqual(receipt["reason"], expected)
        self.assertEqual(receipt["phase"], phase)
        self.assertFalse(any(receipt[x] for x in ("listener_allowed", "dispatch", "retry", "qualification")))

    def test_prearm_and_repeat_across_restart(self):
        self.reason(self.x.record_prearm(self.pin), "LOCAL_MARKER_ONLY", "PREARMED_UNRESOLVED")
        self.reason(SyntheticJournal(self.p).record_prearm(self.pin), "LINEAGE_UNRESOLVED", "PREARMED_UNRESOLVED")

    def test_reopen_new_boot_release_attempt_cannot_wash_unknown(self):
        self.x.record_prearm(self.pin)
        for f in Fields[1:]:
            with self.subTest(f=f):
                self.reason(SyntheticJournal(self.p).record_prearm(self.pin|{f:"a"*64}),
                            "LINEAGE_UNRESOLVED", "PREARMED_UNRESOLVED")

    def test_receipt_requires_exact_pins(self):
        self.x.record_prearm(self.pin)
        for f in Fields:
            with self.subTest(f=f):
                self.reason(self.x.record_mock_receipt(self.pin|{f:"a"*64}), "NOT_EXACT_PREARM")

    def test_prearm_is_not_a_receipt(self):
        self.x.record_prearm(self.pin)
        c=sqlite3.connect(self.p/"nc05-synthetic-outer.sqlite")
        try:
            self.assertEqual(c.execute("SELECT count(*) FROM received").fetchone(), (0,))
        finally:
            c.close()

    def test_distinct_receipt_and_duplicate(self):
        self.x.record_prearm(self.pin)
        self.reason(self.x.record_mock_receipt(self.pin), "MOCK_RECEIPT_ONLY", "RECEIVED_UNRESOLVED")
        self.reason(SyntheticJournal(self.p).record_mock_receipt(self.pin),
                    "MOCK_RECEIPT_ALREADY_RECORDED", "RECEIVED_UNRESOLVED")
        self.reason(self.x.record_prearm(self.pin), "LINEAGE_UNRESOLVED", "RECEIVED_UNRESOLVED")

    def test_no_database_does_not_provision(self):
        z=self.p/"does-not-exist"
        self.reason(SyntheticJournal(z).record_prearm(self.pin), "BAD_OR_UNAVAILABLE_JOURNAL")
        self.assertFalse(z.exists())

    def test_invalid_pins(self):
        for v in (True, "0"*64, "A"*64, "f"*63):
            self.reason(self.x.record_prearm(self.pin|{"attempt":v}), "BAD_OR_UNAVAILABLE_JOURNAL")

    def test_provision_does_not_truncate(self):
        self.x.record_prearm(self.pin)
        with self.assertRaises(FileExistsError):
            self.x.provision_fixture()
        self.reason(self.x.record_prearm(self.pin), "LINEAGE_UNRESOLVED", "PREARMED_UNRESOLVED")

    def test_busy_no_retry(self):
        c=sqlite3.connect(self.p/"nc05-synthetic-outer.sqlite")
        try:
            c.execute("BEGIN IMMEDIATE")
            self.reason(self.x.record_prearm(self.pin), "BAD_OR_UNAVAILABLE_JOURNAL")
        finally:
            c.close()


if __name__ == "__main__":
    unittest.main()
