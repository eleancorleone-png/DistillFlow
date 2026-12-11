"""Synthetic reader split only. No live custody or identity attestation."""
import hashlib, hmac, json, sqlite3, unittest
from pathlib import Path
BASE="384dcb38fc4873924d621ba0726b17a519f520b3"
CORE_SHA="c8640c46e3a677f69307851df9df8d95282e4ec3ea336879ab2dada1a38f2705"
def sha(b): return hashlib.sha256(b).hexdigest()
def canon(v): return json.dumps(v,sort_keys=True,separators=(",",":")).encode()
def mac(k,domain,data): return hmac.digest(k,domain+b"\0"+canon(data),"sha256").hex()
def valid(k,d,p,s): return type(s) is str and s.isascii() and hmac.compare_digest(mac(k,d,p),s)
def snap(path):
    if any(Path(str(path)+s).exists() for s in ("-wal","-shm","-journal")):
        raise ValueError("source is not sealed")
    with path.open("rb") as f: data=f.read(1_000_001)
    if not 0 < len(data) <= 1_000_000: raise ValueError("source too large")
    return data
def exact_row(conn,scope):
    slot=scope["slot"]
    rows=conn.execute("""SELECT r.rowid,r.raw,r.sha,
      (SELECT count(*) FROM effect WHERE slot=?),(SELECT count(*) FROM receipt WHERE slot=?)
      FROM receipt r JOIN ticket t ON r.slot=t.slot WHERE r.slot=? AND t.plan_hash=?""",
      (slot,slot,slot,scope["plan_hash"])).fetchall()
    if len(rows)!=1: return None
    row_id,raw,digest,effects,receipts=rows[0]
    if effects!=1 or receipts!=1 or type(raw) is not bytes or sha(raw)!=digest or digest!=scope["raw_sha"]:
        return None
    return dict(row_id=row_id,raw_hex=raw.hex(),nbytes=len(raw),sha256=digest,
                effect_count=effects,receipt_count=receipts,complete=True)
def witness(ledger,key,wkey,expected,grant,grant_sig,challenge,now,read):
    req={"scope","expires","epoch","reader"}
    if (type(grant) is not dict or set(grant)!=req or type(grant["expires"]) is not int
        or type(grant["epoch"]) is not int or type(now) is not int or type(grant["reader"]) is not str):
        return None
    if grant["scope"]!=expected or expected["baseline"]!=BASE or expected["core_sha"]!=CORE_SHA:
        return None
    if not valid(key,b"grant",grant,grant_sig) or not now<grant["expires"]: return None
    if type(challenge) is not str or len(challenge)!=64 or any(c not in "0123456789abcdef" for c in challenge):
        return None
    with ledger:
        ledger.execute("BEGIN IMMEDIATE")
        state=ledger.execute("SELECT epoch,active FROM reader WHERE principal=? AND key_id=?",
                             (grant["reader"],sha(key))).fetchone()
        if state!=(grant["epoch"],1): return None
        try: row=read(expected)
        except (OSError,sqlite3.Error,ValueError): return None
        if not row or row.get("complete") is not True: return None
        data=dict(scope=expected,reader=grant["reader"],key_id=sha(key),epoch=grant["epoch"],
                  challenge=challenge,result=row)
        return data,mac(wkey,b"witness",data)
def sealed_reader(path,expected):
    # Trusted fixture directory; deserialize exactly the hash-checked snapshot bytes.
    from contextlib import closing
    data=snap(path)
    if sha(data)!=expected["source_sha"]: return None
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.deserialize(data)
        conn.execute("PRAGMA query_only=ON")
        return exact_row(conn,expected)
def revoke(ledger,principal):
    with ledger:
        ledger.execute("BEGIN IMMEDIATE")
        ledger.execute("UPDATE reader SET epoch=epoch+1,active=0 WHERE principal=?",(principal,))
def verify(ledger,wkey,expected,result,challenge):
    if not result: return False
    data,sig=result
    if data["scope"]!=expected or data["challenge"]!=challenge or not valid(wkey,b"witness",data,sig): return False
    state=ledger.execute("SELECT epoch,active FROM reader WHERE principal=? AND key_id=?",
                         (data["reader"],data["key_id"])).fetchone()
    return state==(data["epoch"],1)
SCHEMA="""CREATE TABLE ticket(slot TEXT PRIMARY KEY,plan_hash TEXT);
CREATE TABLE effect(slot TEXT PRIMARY KEY);
CREATE TABLE receipt(slot TEXT PRIMARY KEY,raw BLOB,sha TEXT);"""
RAW=b'{"synthetic": true}\n'
SCOPE=dict(baseline=BASE,core_sha=CORE_SHA,source_sha="fixture-only",slot="slot-1",
           version="v2",attempt="attempt-1",plan_hash=sha(b"frozen plan"),raw_sha=sha(RAW))
def populate(db):
    db.executescript(SCHEMA)
    with db:
        db.execute("INSERT INTO ticket VALUES(?,?)",(SCOPE["slot"],SCOPE["plan_hash"]))
        db.execute("INSERT INTO effect VALUES(?)",(SCOPE["slot"],))
        db.execute("INSERT INTO receipt VALUES(?,?,?)",(SCOPE["slot"],RAW,sha(RAW)))
class Test(unittest.TestCase):
    def setUp(self):
        self.key,self.wkey=b"observer-fixture-grant",b"separate-fixture-witness"
        self.ledger=sqlite3.connect(":memory:")
        self.source=sqlite3.connect(":memory:")
        self.addCleanup(self.ledger.close)
        self.addCleanup(self.source.close)
        self.ledger.execute("CREATE TABLE reader(principal TEXT PRIMARY KEY,key_id TEXT,epoch INTEGER,active INTEGER)")
        with self.ledger: self.ledger.execute("INSERT INTO reader VALUES(?,?,1,1)",("observer",sha(self.key)))
        populate(self.source)
        self.scope=SCOPE.copy()
        self.grant=dict(reader="observer",epoch=1,expires=20,scope=self.scope.copy())
        self.challenge="ac"*32
    def call(self,grant=None,key=None,now=1,reader=None):
        grant=self.grant if grant is None else grant
        key=self.key if key is None else key
        reader=(lambda scope:exact_row(self.source,scope)) if reader is None else reader
        return witness(self.ledger,self.key,self.wkey,self.scope,grant,mac(key,b"grant",grant),
                       self.challenge,now,reader)
    def test_original_signed(self):
        result=self.call()
        self.assertTrue(verify(self.ledger,self.wkey,self.scope,result,self.challenge))
        self.assertEqual(bytes.fromhex(result[0]["result"]["raw_hex"]),RAW)
        self.assertFalse(verify(self.ledger,self.wkey,self.scope,result,"ad"*32))
    def test_grant_denials(self):
        self.assertIsNone(self.call(key=b"wrong"))
        self.assertIsNone(self.call(now=20))
        for field in ("slot","version","attempt","source_sha"):
            self.assertIsNone(self.call(dict(self.grant,scope=dict(self.scope,**{field:"wrong"}))))
        for field in ("reader","epoch","expires"):
            invalid=dict(self.grant); invalid.pop(field)
            self.assertIsNone(self.call(grant=invalid))
    def test_revocation_epoch(self):
        result=self.call()
        revoke(self.ledger,"observer")
        with self.subTest("revoked reader never opens source"):
            self.assertIsNone(self.call(reader=lambda _: self.fail("revoked read callback reached")))
        self.assertFalse(verify(self.ledger,self.wkey,self.scope,result,self.challenge))
        with self.ledger: self.ledger.execute("UPDATE reader SET active=1")
        self.assertIsNone(self.call())
        self.assertIsNotNone(self.call(dict(self.grant,epoch=2)))
    def test_incomplete_and_tampered(self):
        self.source.execute("UPDATE receipt SET raw=?",(RAW+b"x",))
        self.assertIsNone(self.call())
        self.source.rollback()
        self.source.execute("DELETE FROM effect")
        self.assertIsNone(self.call())
    def test_sealed_file(self):
        from tempfile import TemporaryDirectory
        from contextlib import closing
        with TemporaryDirectory() as d:
            path=Path(d)/"sealed.sqlite"
            with closing(sqlite3.connect(path)) as db: populate(db)
            pin=dict(SCOPE,source_sha=sha(snap(path)))
            row=sealed_reader(path,pin)
            self.assertEqual(bytes.fromhex(row["raw_hex"]),RAW)
            self.assertIsNone(sealed_reader(path,dict(pin,source_sha="wrong")))
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("DELETE FROM receipt")
            Path(str(path)+"-wal").touch()
            with self.assertRaises(ValueError): sealed_reader(path,pin)

if __name__=="__main__": unittest.main()
