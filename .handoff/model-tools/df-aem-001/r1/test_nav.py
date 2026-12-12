import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import nav


class TestNavigation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "journal.db"
        self.heads = {b: pin for b,pin in nav.BASELINES.values()}
        self.heads["main"] = "d" * 40
        self.initial = self.read()["token"]

    def read(self):
        return nav.status(self.db, "W07", self.heads)

    def put(self, nxt="T1", token=None, archive="pending"):
        return nav.publish(self.db, self.heads, "W07", self.heads["dev-handoff"],
                           token or self.initial, "T0", nxt, "actual_run", archive)

    def test_branch_omitted(self):
        del self.heads["dev-handoff"]
        self.assertFalse(nav.index(self.heads)["tracks"]["W07"]["available"])
        with self.assertRaises(KeyError):
            self.read()

    def test_history(self):
        self.heads["dev-handoff"] = "1"*40
        self.assertTrue(nav.select(self.heads,"W07","audit")["historical_only"])
        for path in nav.HISTORICAL:
            self.assertTrue(nav.select(self.heads,"W07","observed",path)["historical_only"])
        self.assertNotEqual(nav.select(self.heads,"W07","observed")["commit"],
                            nav.select(self.heads,"W07","audit")["commit"])
        self.assertEqual(len(nav.index(self.heads)["branches"]), 3)

    def test_movement(self):
        self.put()
        pin = self.heads["dev-handoff"]
        self.heads["dev-handoff"] = "2"*40
        self.assertTrue(self.read()["stale"])
        self.assertIsNone(self.read()["next_task"])
        with self.assertRaises(ValueError):
            nav.publish(self.db,self.heads,"W07",pin,self.initial,"T","X","failed","blocked")

    def test_invalid(self):
        with self.assertRaises(ValueError):
            nav.select(self.heads,"CAR","observed","../private")
        with self.assertRaises(ValueError):
            nav.select(self.heads,"W07","main")
        with self.assertRaises(ValueError):
            nav.index({"main": "abc"})

    def test_duplicate_and_isolation(self):
        first = self.put()
        self.assertEqual(first, self.put())
        self.assertEqual(self.read()["revision"], 1)
        self.assertIsNone(nav.status(self.db, "CAR", self.heads)["state"])
        self.assertEqual(self.put("T2", first["token"])["revision"], 2)

    def test_no_qualification(self):
        self.assertFalse(self.put()["closed"])
        with self.assertRaises(ValueError):
            self.put(archive="verified")

    def test_concurrent(self):
        def update(i):
            try:
                return self.put("T"+str(i))["revision"]
            except ValueError as exc:
                self.assertIn("concurrent", str(exc))
                return 0
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(update,[1,2])),[0,1])

    def test_damaged_index(self):
        self.put()
        db = sqlite3.connect(self.db)
        with db:
            db.execute("UPDATE journal SET digest='bad'")
        db.close()
        with self.assertRaises(ValueError):
            self.read()


if __name__ == "__main__":
    unittest.main()
