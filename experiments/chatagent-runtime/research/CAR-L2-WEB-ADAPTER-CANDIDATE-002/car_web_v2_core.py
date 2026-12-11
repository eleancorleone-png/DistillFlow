"""Offline synthetic reference only. Fixture labels are not real identities."""
from dataclasses import asdict, dataclass, replace
import hashlib, hmac, json, os, secrets, sqlite3, tempfile, unittest
from pathlib import Path

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

BODY = b'{"op":"fixed_sum","terms":[4,5]}'
RAW = b'{"outcome":"pass", "expected":9, "actual":9}\n'
WRITER, OBSERVER, CONTROL = "fixture-writer", "fixture-observer", "fixture-control"

@dataclass(frozen=True)
class Plan:
    host: str = "fixture-web"
    actor: str = WRITER
    csm: str = "fixture-csm"
    slot: str = "fixture/whole-effect/1"
    build: str = "car-v2-offline"
    body_hash: str = sha(BODY)
    epoch: int = 1
    expires: int = 100

def seal(plan):
    return sha(json.dumps(asdict(plan), sort_keys=True, separators=(",",":")).encode())

class Writer:
    def __init__(self, conn, frozen, clock):
        self.db, self.frozen, self.clock = conn, frozen, clock
    def _start(self):
        self.db.execute("BEGIN IMMEDIATE")
    def init_schema(self):
        self.db.executescript("""
          CREATE TABLE authority(id INTEGER PRIMARY KEY CHECK(id=1),
            epoch INTEGER NOT NULL, executable INTEGER NOT NULL,
            observer_can_read INTEGER NOT NULL);
          INSERT INTO authority VALUES(1,1,1,1);
          CREATE TABLE ticket(slot TEXT PRIMARY KEY, plan_hash TEXT NOT NULL,
            nonce_hash TEXT NOT NULL, epoch INTEGER NOT NULL, expires INTEGER NOT NULL);
          CREATE TABLE effect(slot TEXT PRIMARY KEY);
          CREATE TABLE receipt(slot TEXT PRIMARY KEY, raw BLOB NOT NULL, sha TEXT NOT NULL);
        """)
    def arm(self, actor, plan):
        if actor != CONTROL or plan != self.frozen:
            return None
        nonce = secrets.token_hex(32)
        with self.db:
            self._start()
            if self.clock() >= plan.expires:
                return None
            cur = self.db.execute("""
              INSERT INTO ticket
              SELECT ?,?,?,?,? FROM authority WHERE id=1 AND epoch=? AND executable=1
              ON CONFLICT(slot) DO NOTHING
            """, (plan.slot,seal(plan),sha(nonce.encode()),plan.epoch,plan.expires,plan.epoch))
            return nonce if cur.rowcount == 1 else None
    def commit(self, actor, plan, body, nonce):
        if actor != WRITER or actor != plan.actor or plan != self.frozen:
            return False
        if type(body) is not bytes or type(nonce) is not str or len(nonce) != 64:
            return False
        if sha(body) != plan.body_hash or not nonce.isascii():
            return False
        with self.db:
            self._start()
            ticket = self.db.execute("""
              SELECT t.nonce_hash FROM ticket t JOIN authority a ON a.id=1
              WHERE t.slot=? AND t.plan_hash=? AND t.epoch=? AND t.expires=?
              AND ?>? AND a.epoch=t.epoch AND a.executable=1
            """, (plan.slot,seal(plan),plan.epoch,plan.expires,plan.expires,self.clock())).fetchone()
            if not ticket or not hmac.compare_digest(ticket[0],sha(nonce.encode())):
                return False
            cur = self.db.execute("INSERT INTO effect VALUES(?) ON CONFLICT(slot) DO NOTHING",(plan.slot,))
            if cur.rowcount != 1:
                return False
            self.db.execute("INSERT INTO receipt VALUES(?,?,?)",(plan.slot,RAW,sha(RAW)))
            return True
    def revoke(self, actor, read=False):
        if actor != CONTROL:
            return False
        with self.db:
            self._start()
            if read:
                self.db.execute("UPDATE authority SET observer_can_read=0 WHERE id=1")
            else:
                self.db.execute("UPDATE authority SET executable=0,epoch=epoch+1 WHERE id=1")
        return True

class Observer:
    def __init__(self, conn, frozen):
        self.db, self.frozen = conn, frozen
        conn.execute("PRAGMA query_only=ON")
    def read(self, actor, plan):
        if actor != OBSERVER or plan != self.frozen:
            return None
        row = self.db.execute("""
          SELECT r.slot,r.raw,r.sha,(SELECT count(*) FROM effect e WHERE e.slot=?),
            (SELECT count(*) FROM receipt rr WHERE rr.slot=?)
          FROM ticket t JOIN receipt r ON r.slot=t.slot JOIN authority a ON a.id=1
          WHERE a.observer_can_read=1 AND t.slot=? AND t.plan_hash=?
        """, (plan.slot,plan.slot,plan.slot,seal(plan))).fetchone()
        if not row:
            return None
        rid, raw, stored, effects, rows = row
        if effects != 1 or rows != 1 or type(raw) is not bytes or sha(raw) != stored:
            return None
        return {"slot":rid,"raw":raw,"bytes":len(raw),"sha256":stored,
                "effect_count":effects,"receipt_count":rows,"complete":True}

class Test(unittest.TestCase):
    def setUp(self):
        if os.getenv("CAR_MEMORY_ONLY"):
            uri = "file:" + secrets.token_hex(16) + "?mode=memory&cache=shared"
            ro = uri
        else:
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            uri = (Path(tmp.name)/"car.sqlite").as_uri()
            ro = uri + "?mode=ro"
        self.now, self.p = 1, Plan()
        db = sqlite3.connect(uri, uri=True)
        self.addCleanup(db.close)
        self.w = Writer(db,self.p,lambda:self.now)
        self.w.init_schema()
        reader = sqlite3.connect(ro, uri=True)
        self.addCleanup(reader.close)
        self.r = Observer(reader,self.p)
        self.nonce = self.w.arm(CONTROL,self.p)
    def call(self, p=None, actor=WRITER, body=BODY, nonce=None):
        return self.w.commit(actor, p or self.p, body, self.nonce if nonce is None else nonce)
    def test_exact_raw_and_duplicate(self):
        self.assertIsNone(self.r.read(OBSERVER,self.p))
        self.assertTrue(self.call())
        self.assertFalse(self.call())
        self.assertIsNone(self.w.arm(CONTROL,self.p))
        self.assertEqual(self.r.read(OBSERVER,self.p), dict(slot=self.p.slot,raw=RAW,
          bytes=len(RAW),sha256=sha(RAW),effect_count=1,receipt_count=1,complete=True))
    def test_changed_binding_and_body(self):
        for field in ("host","actor","csm","slot","build","body_hash","epoch","expires"):
            with self.subTest(field=field):
                self.assertFalse(self.call(replace(self.p, **{field:"different"})))
        self.assertFalse(self.call(body=BODY+b" "))
        self.assertFalse(self.call(nonce="0"*64))
        self.assertTrue(self.call())
    def test_nonce_hash_only(self):
        stored = self.w.db.execute("SELECT nonce_hash FROM ticket").fetchone()[0]
        self.assertEqual(stored,sha(self.nonce.encode()))
        self.assertNotEqual(stored,self.nonce)
    def test_expiry_blocks(self):
        self.now = self.p.expires
        self.assertFalse(self.call())
        self.assertIsNone(self.r.read(OBSERVER,self.p))
    def test_revoke_before_commit(self):
        self.assertTrue(self.w.revoke(CONTROL))
        self.assertFalse(self.call())
        self.assertIsNone(self.r.read(OBSERVER,self.p))
    def test_revoke_after_commit(self):
        self.assertTrue(self.call())
        self.assertTrue(self.w.revoke(CONTROL))
        self.assertFalse(self.call())
        self.assertEqual(self.r.read(OBSERVER,self.p)["raw"],RAW)
    def test_read_revoked_separate_from_execution(self):
        self.assertTrue(self.w.revoke(CONTROL,read=True))
        self.assertTrue(self.call())
        self.assertIsNone(self.r.read(OBSERVER,self.p))
    def test_roles_and_tamper(self):
        self.assertIsNone(self.w.arm(OBSERVER,self.p))
        self.assertIsNone(self.w.arm(WRITER,self.p))
        self.assertFalse(self.call(actor=OBSERVER))
        self.assertFalse(self.call(actor=CONTROL))
        self.assertFalse(self.w.revoke(OBSERVER))
        self.assertFalse(self.w.revoke(WRITER,read=True))
        self.assertTrue(self.call())
        self.assertIsNone(self.r.read(WRITER,self.p))
        self.assertIsNone(self.r.read(CONTROL,self.p))
        self.assertIsNone(self.r.read(OBSERVER,replace(self.p,slot="foreign")))
        with self.assertRaises(sqlite3.OperationalError):
            self.r.db.execute("UPDATE effect SET slot='foreign'")
        with self.w.db:
            self.w.db.execute("UPDATE receipt SET raw=?",(RAW+b"x",))
        self.assertIsNone(self.r.read(OBSERVER,self.p))
    def test_receipt_failure_rolls_back_effect(self):
        self.w.db.execute("""CREATE TRIGGER abort_receipt BEFORE INSERT ON receipt
                            BEGIN SELECT RAISE(ABORT, 'injected'); END;""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.call()
        self.assertEqual(self.w.db.execute("SELECT count(*) FROM effect").fetchone(),(0,))
        self.assertIsNone(self.r.read(OBSERVER,self.p))

if __name__ == "__main__":
    unittest.main()
