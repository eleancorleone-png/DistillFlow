# Synthetic offline contract only; role tokens aren't real authentication.
import hashlib, hmac, json, os, sqlite3, tempfile, unittest
from pathlib import Path

PLAN = ("car-web-fixture-v2", "synthetic-web-session", "fixed-sum/slot-1", 100)
REQUEST = b'{"op":"sum","terms":[4,5]}'
RAW = b'{"expected":9, "actual":9, "outcome":"pass"}\n'
WRITER, READER = b"fixture-writer", b"fixture-reader"
def digest(raw):
    return hashlib.sha256(raw).hexdigest()

class Fixture:
    def __init__(self, db):
        self.db = db
        db.executescript("""
        CREATE TABLE slot(id TEXT PRIMARY KEY, plan TEXT NOT NULL,
          sess TEXT NOT NULL, until_ns INTEGER NOT NULL,
          req TEXT NOT NULL, token TEXT NOT NULL);
        CREATE TABLE effect(slot TEXT PRIMARY KEY REFERENCES slot(id),
          payload BLOB NOT NULL, sha TEXT NOT NULL);
        """)
    def reserve(self, who, plan, now):
        if who != WRITER or plan != PLAN or now >= PLAN[3]:
            return None
        name, sess, slot, expiry = PLAN
        req = digest(REQUEST)
        token = hmac.digest(b"fixture-server-key",
            json.dumps([name,sess,slot,expiry,req]).encode(), "sha256").hex()
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO slot VALUES(?,?,?,?,?,?)",
                (slot,name,sess,expiry,req,token))
        return token
    def execute(self, who, plan, request, token, now):
        if who != WRITER or plan != PLAN or not isinstance(token,str):
            return False
        name, sess, slot, _ = plan
        with self.db:
            cur = self.db.execute("""
                INSERT OR IGNORE INTO effect
                SELECT id, ?, ? FROM slot
                  WHERE id = ? AND plan = ? AND sess = ?
                  AND until_ns > ? AND req = ? AND token = ?
                """, (RAW,digest(RAW),slot,name,sess,now,digest(request),token))
            return cur.rowcount == 1
    def observe(self, who, plan):
        if who != READER or plan != PLAN:
            return None
        name, sess, slot, expiry = plan
        seen = self.db.execute("""
            SELECT e.slot, e.payload,e.sha FROM effect e JOIN slot s ON e.slot=s.id
             WHERE s.id=? AND s.plan=? AND s.sess=? AND s.until_ns=?
            """, (slot,name,sess,expiry)).fetchall()
        if len(seen) != 1 or digest(seen[0][1]) != seen[0][2]:
            return None
        rid, raw, sha = seen[0]
        return {"row_id":rid, "raw":raw, "sha":sha, "length":len(raw), "complete_rows":1}

class Test(unittest.TestCase):
    def setUp(self):
        if os.environ.get("CAR_MEMORY_ONLY"):
            path = ":memory:"
        else:
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            path = str(Path(tmp.name)/"fixture.sqlite")
        db = sqlite3.connect(path)
        self.addCleanup(db.close)
        self.f = Fixture(db)
        self.ticket = self.f.reserve(WRITER, PLAN, 1)
    def run_it(self, who=WRITER, plan=PLAN, req=REQUEST, now=2, token=None):
        return self.f.execute(who, plan, req, self.ticket if token is None else token, now)
    def test_original(self):
        self.assertIsNone(self.f.observe(READER, PLAN))
        self.assertTrue(self.run_it())
        self.assertEqual(self.f.observe(READER, PLAN), {
            "row_id": PLAN[2], "raw": RAW, "sha":digest(RAW),
            "length":len(RAW), "complete_rows":1})
    def test_replay(self):
        self.assertTrue(self.run_it())
        self.assertFalse(self.run_it())
        self.assertEqual(self.ticket, self.f.reserve(WRITER, PLAN, 3))
        self.assertFalse(self.run_it())
    def test_changed_request(self):
        self.assertFalse(self.run_it(req=REQUEST+b" "))
        self.assertTrue(self.run_it())
        self.assertFalse(self.run_it(req=REQUEST+b" "))
    def test_roles_and_slot(self):
        bad = PLAN[:2] + ("different", PLAN[3])
        self.assertIsNone(self.f.reserve(READER, PLAN, 1))
        self.assertFalse(self.run_it(who=READER))
        self.assertIsNone(self.f.reserve(WRITER, bad, 1))
        self.assertFalse(self.run_it(plan=bad))
        self.assertTrue(self.run_it())
        self.assertIsNone(self.f.observe(WRITER, PLAN))
        self.assertIsNone(self.f.observe(READER, bad))
    def test_session_and_expiry(self):
        bad = (PLAN[0], "wrong-session", *PLAN[2:])
        self.assertFalse(self.run_it(plan=bad))
        self.assertFalse(self.run_it(now=100))
        self.assertFalse(self.run_it(token="forged"))
        self.assertIsNone(self.f.observe(READER, PLAN))
    def test_payload_tamper_fails_closed(self):
        self.assertTrue(self.run_it())
        self.f.db.execute("UPDATE effect SET payload=?", (RAW+b"x",))
        self.assertIsNone(self.f.observe(READER, PLAN))

if __name__ == "__main__":
    unittest.main()
