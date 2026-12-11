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
   AND (SELECT count(*) FROM grant_ a WHERE a.role='observer'
      AND a.source=:source AND a.slot=:slot AND a.attempt=:attempt AND a.build=:build AND a.epoch=:epoch)=1
   AND (SELECT max(a.epoch) FROM grant_ a WHERE a.role='observer'
      AND a.source=:source AND a.slot=:slot AND a.attempt=:attempt AND a.build=:build)=:epoch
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
    def __init__(self, conn, verifier):
        self.db=conn
        self.verifier=verifier  # separate fixture ledger; no source DB mutation
        conn.execute("PRAGMA query_only=ON")
        verifier.execute("CREATE TABLE IF NOT EXISTS consumed (challenge TEXT PRIMARY KEY)")
        verifier.commit()
    def read(self, role, pin, challenge, epoch, now, proof):
        if role!="observer" or pin!=PIN or type(epoch) is not int or type(now) is not int or not (0 <= epoch < 2**63 and 0 <= now < 2**63):
            return None
        if type(challenge) is not str or len(challenge)!=64 or challenge!=NONCE:
            return None
        if type(proof) is not tuple or proof!=(role,pin,challenge,epoch):
            return None
        try:
            with self.verifier:
                self.verifier.execute("INSERT INTO consumed VALUES(?)",(challenge,))
            p=dict(zip(("source","slot","attempt","build"),pin),epoch=epoch,now=now)
            rows=self.db.execute(SQL,p).fetchall()
        except sqlite3.Error:
            return None  # no automatic repeat after a committed reservation, even on read failure
        if len(rows)!=1 or rows[0][3:]!=(1,1):
            return None
        rid,raw,n,*_=rows[0]
        if type(raw) is not bytes or n!=len(raw) or sha(raw)!=sha(RAW):
            return None
        return dict(row_id=rid,raw=raw,nbytes=n,sha256=sha(raw),complete=True,
                    effect_count=1,receipt_count=1,challenge=challenge)

class Test(unittest.TestCase):
    def setUp(self):
        if os.environ.get("CAR_MEMORY_ONLY"):
            uri="file:car-calibration?mode=memory&cache=shared"
            ro=uri
            self.verifier_path=":memory:"
        else:
            temp=tempfile.TemporaryDirectory()
            self.addCleanup(temp.cleanup)
            uri=(Path(temp.name)/"car.sqlite").as_uri()
            ro=uri+"?mode=ro"
            self.verifier_path=str(Path(temp.name)/"verifier.sqlite")
        self.writer=sqlite3.connect(uri,uri=True)
        self.addCleanup(self.writer.close)
        self.writer.executescript(SCHEMA)
        with self.writer:
            self.writer.execute("INSERT INTO receipt VALUES('r1','slot-1','attempt-1','build-1',?)",(RAW,))
        conn=sqlite3.connect(ro,uri=True)
        self.addCleanup(conn.close)
        self.verifier=sqlite3.connect(self.verifier_path)
        self.addCleanup(self.verifier.close)
        self.reader=Reader(conn,self.verifier)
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
    def test_superseded_active_old_epoch_is_denied(self):
        with self.writer:
            self.writer.execute("INSERT INTO grant_ VALUES('observer','source-v1','slot-1','attempt-1','build-1',8,10,0)")
        self.assertIsNone(self.call())
    def test_conflicting_current_epoch_is_denied(self):
        with self.writer:
            self.writer.execute("INSERT INTO grant_ VALUES('observer','source-v1','slot-1','attempt-1','build-1',7,10,0)")
        self.assertIsNone(self.call())
    def test_second_reader_same_ledger_denied(self):
        self.assertIsNotNone(self.call())
        verifier=self.verifier
        if self.verifier_path!=":memory:":
            verifier=sqlite3.connect(self.verifier_path)
            self.addCleanup(verifier.close)
        self.assertIsNone(Reader(self.reader.db,verifier).read("observer",PIN,NONCE,7,9,("observer",PIN,NONCE,7)))
    def test_read_error_closed_consumes_challenge(self):
        with self.writer: self.writer.execute("DROP TABLE receipt")
        self.assertIsNone(self.call())
        self.assertEqual(self.verifier.execute("SELECT count(*) FROM consumed").fetchone(),(1,))
        self.assertIsNone(self.call())
    def test_modified_blob_is_not_pinned_original(self):
        with self.writer: self.writer.execute("UPDATE receipt SET raw=?",(b"x"*10,))
        self.assertIsNone(self.call())
    def test_time_and_epoch_shape(self):
        for now,epoch in [(False,7),(9,True),(9,-7),(9,2**63),(2**63,7),(9.5,7)]:
            self.assertIsNone(self.call(now=now,epoch=epoch))
        self.assertIsNotNone(self.call())
    def test_reader_sql_write_denied(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.reader.db.execute("DELETE FROM receipt")
        self.assertEqual(self.writer.execute("SELECT raw FROM receipt").fetchone()[0],RAW)

if __name__=="__main__":
    unittest.main()
