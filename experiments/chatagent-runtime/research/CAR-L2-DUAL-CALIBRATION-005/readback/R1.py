"""CAR offline only: no transport, credentials, identity, or cryptographic PoP."""
import hashlib, os, sqlite3, tempfile, unittest
from pathlib import Path

RAW=b"fixture\x00\xff\n"
PIN=("source-v1","slot-1","attempt-1","build-1")
NONCE="12"*32  # deterministic non-secret synthetic challenge
SQL="""
 SELECT r.rid,r.raw,length(r.raw),
   (SELECT count(*) FROM effect e WHERE e.slot=:slot),
   (SELECT count(*) FROM receipt x WHERE x.slot=:slot)
 FROM receipt r
 WHERE r.slot=:slot AND r.attempt=:attempt AND r.build=:build
   AND typeof(r.raw)='blob' AND length(r.raw) BETWEEN 1 AND 4096
   AND EXISTS(SELECT 1 FROM effect e WHERE e.slot=:slot AND e.attempt=:attempt)
   AND (SELECT count(*) FROM grant_ a WHERE a.role='observer'
      AND a.source=:source AND a.slot=:slot AND a.attempt=:attempt AND a.build=:build
      AND a.epoch=:epoch AND a.expires>:now AND a.active=1)=1
 LIMIT 2
"""
SCHEMA="""
 CREATE TABLE grant_(role,source,slot,attempt,build,epoch,expires,active);
 CREATE TABLE effect(slot,attempt);
 CREATE TABLE receipt(rid,slot,attempt,build,raw);
 INSERT INTO grant_ VALUES('observer','source-v1','slot-1','attempt-1','build-1',7,10,1);
 INSERT INTO effect VALUES('slot-1','attempt-1');
"""
def sha(x): return hashlib.sha256(x).hexdigest()

class Reader:
    def __init__(self, conn):
        self.db=conn
        conn.execute("PRAGMA query_only=ON")
        self.challenge_open=True  # verifier-local state, not source database
    def read(self, role, pin, challenge, epoch, now, proof):
        if not self.challenge_open or role!="observer" or pin!=PIN:
            return None
        if type(challenge) is not str or len(challenge)!=64 or challenge!=NONCE:
            return None
        if type(proof) is not tuple or proof!=(role,pin,challenge,epoch):
            return None
        self.challenge_open=False  # no automatic repeat after admission, even on failure
        p=dict(zip(("source","slot","attempt","build"),pin),epoch=epoch,now=now)
        rows=self.db.execute(SQL,p).fetchall()
        if len(rows)!=1 or rows[0][3:]!=(1,1):
            return None
        rid,raw,n,*_=rows[0]
        if type(raw) is not bytes or n!=len(raw):
            return None
        return dict(row_id=rid,raw=raw,nbytes=n,sha256=sha(raw),complete=True,
                    effect_count=1,receipt_count=1,challenge=challenge)

class Test(unittest.TestCase):
    def setUp(self):
        if os.environ.get("CAR_MEMORY_ONLY"):
            uri="file:car-calibration?mode=memory&cache=shared"
            ro=uri
        else:
            temp=tempfile.TemporaryDirectory()
            self.addCleanup(temp.cleanup)
            uri=(Path(temp.name)/"car.sqlite").as_uri()
            ro=uri+"?mode=ro"
        self.writer=sqlite3.connect(uri,uri=True)
        self.addCleanup(self.writer.close)
        self.writer.executescript(SCHEMA)
        with self.writer:
            self.writer.execute("INSERT INTO receipt VALUES('r1','slot-1','attempt-1','build-1',?)",(RAW,))
        conn=sqlite3.connect(ro,uri=True)
        self.addCleanup(conn.close)
        self.reader=Reader(conn)
    def call(self,role="observer",pin=PIN,challenge=NONCE,epoch=7,now=9,proof=None):
        if proof is None: proof=(role,pin,challenge,epoch)
        return self.reader.read(role,pin,challenge,epoch,now,proof)
    def test_binary_and_no_mutation_or_replay(self):
        before=list(self.writer.iterdump())
        r=self.call()
        self.assertEqual(r,dict(row_id="r1",raw=RAW,nbytes=10,sha256=sha(RAW),
                                complete=True,effect_count=1,receipt_count=1,challenge=NONCE))
        self.assertIsNone(self.call())
        self.assertEqual(before,list(self.writer.iterdump()))
    def test_mismatches_can_never_read(self):
        for i, label in enumerate(("source","slot","attempt","build")):
            p=list(PIN); p[i]="wrong-"+label
            self.assertIsNone(self.call(pin=tuple(p)))
        for role in ("writer","control","anonymous"): self.assertIsNone(self.call(role=role))
        for n in ("", "bad", "34"*32, "A"*1024): self.assertIsNone(self.call(challenge=n))
        self.assertIsNone(self.call(proof=("copied",PIN,NONCE,7)))
        self.assertTrue(self.call()["complete"])
    def test_old_epoch(self): self.assertIsNone(self.call(epoch=6))
    def test_expired(self): self.assertIsNone(self.call(now=10))
    def test_revoked(self):
        with self.writer: self.writer.execute("UPDATE grant_ SET epoch=8,active=0")
        self.assertIsNone(self.call())
    def test_second_effect_other_attempt(self):
        with self.writer: self.writer.execute("INSERT INTO effect VALUES('slot-1','attempt-2')")
        self.assertIsNone(self.call())
    def test_second_receipt_other_attempt(self):
        with self.writer:
            self.writer.execute("INSERT INTO receipt VALUES('r2','slot-1','attempt-2','build-1',?)",(RAW,))
        self.assertIsNone(self.call())
    def test_missing_effect(self):
        with self.writer: self.writer.execute("DELETE FROM effect")
        self.assertIsNone(self.call())
    def test_text_is_not_blob(self):
        with self.writer: self.writer.execute("UPDATE receipt SET raw='fixture'")
        self.assertIsNone(self.call())
    def test_oversize_blob(self):
        with self.writer: self.writer.execute("UPDATE receipt SET raw=?",(b"x"*4097,))
        self.assertIsNone(self.call())
    def test_reader_sql_write_denied(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.reader.db.execute("DELETE FROM receipt")
        self.assertEqual(self.writer.execute("SELECT raw FROM receipt").fetchone()[0],RAW)

if __name__=="__main__":
    unittest.main()
