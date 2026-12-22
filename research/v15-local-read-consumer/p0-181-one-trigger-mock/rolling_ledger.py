"""Trusted serial parent budget journal; no transport, no credentials, no resume."""
import os, sqlite3, time, hashlib, json, re, stat
from pathlib import Path

U=100_000_000
MAX_INPUT=1_048_576
MAX_OUTPUT=8192
RESERVE=MAX_INPUT*200+MAX_OUTPUT*800  # official context bound + chosen output, fixed peak rates
LANES=("BASELINE","TREATMENT")
RATES={"prompt_cache_hit_tokens":4,"prompt_cache_miss_tokens":200,"completion_tokens":800}
USAGE={"prompt_tokens","prompt_cache_hit_tokens","prompt_cache_miss_tokens","completion_tokens","total_tokens"}
class Hold(RuntimeError): pass
def need(x):
    if not x: raise Hold("HOLD")
def hx(x):return type(x)is str and re.fullmatch("[0-9a-f]{64}",x) is not None
def c(x):return json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False).encode()+b"\n"
def uint(x):return type(x)is int and x>=0
class Ledger:
    def __init__(self,db,cap,occurrence,start_ns,clock):
        self.db=db;self.cap=cap;self.occurrence=occurrence;self.start_ns=start_ns;self.clock=clock;self.stopped=False
    @classmethod
    def create(cls,directory,cap_units,occurrence,clock=time.monotonic_ns):
        need(type(cap_units)is int and 0<cap_units<=100*U and hx(occurrence))
        p=Path(directory);p.mkdir(mode=0o700,exist_ok=False)
        f=p/"ledger.sqlite";fd=os.open(f,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600);os.close(fd)
        d=sqlite3.connect(f,isolation_level=None);d.execute("PRAGMA synchronous=FULL")
        d.executescript("""
        CREATE TABLE config(occurrence TEXT NOT NULL,cap INTEGER NOT NULL);
        CREATE TABLE attempts(id INTEGER PRIMARY KEY,lane TEXT NOT NULL,stage INTEGER NOT NULL,request_sha TEXT NOT NULL,start_ns INTEGER NOT NULL,reserve INTEGER NOT NULL,UNIQUE(lane,request_sha));
        CREATE TABLE receipts(id INTEGER PRIMARY KEY REFERENCES attempts(id),status TEXT NOT NULL,usage TEXT,estimate INTEGER,model TEXT, fingerprint TEXT,response_sha TEXT,elapsed_ns INTEGER,disposition TEXT);
        CREATE TRIGGER attempt_immutable BEFORE UPDATE ON attempts BEGIN SELECT RAISE(ABORT,'immutable'); END;
        CREATE TRIGGER attempt_no_delete BEFORE DELETE ON attempts BEGIN SELECT RAISE(ABORT,'immutable'); END;
        CREATE TRIGGER receipt_immutable BEFORE UPDATE ON receipts BEGIN SELECT RAISE(ABORT,'immutable'); END;
        CREATE TRIGGER receipt_no_delete BEFORE DELETE ON receipts BEGIN SELECT RAISE(ABORT,'immutable'); END;
        """)
        d.execute("INSERT INTO config VALUES (?,?)",(occurrence,cap_units))
        pd=os.open(p,os.O_DIRECTORY|os.O_RDONLY);os.fsync(pd);os.close(pd)
        return cls(d,cap_units,occurrence,clock(),clock)
    def _pending(self):
        return self.db.execute("SELECT a.id,a.reserve,a.start_ns FROM attempts a LEFT JOIN receipts r ON r.id=a.id WHERE r.id IS NULL").fetchall()
    def _spent(self):
        return self.db.execute("SELECT COALESCE(SUM(CASE WHEN r.status='COMPLETE' THEN r.estimate ELSE a.reserve END),0) FROM attempts a LEFT JOIN receipts r ON r.id=a.id").fetchone()[0]
    def admit(self,lane,stage,request_sha):
        need(not self.stopped and lane in LANES and type(stage)is int and 1<=stage<=4 and hx(request_sha))
        d=self.db
        try:
            d.execute("BEGIN IMMEDIATE")
            need(not self._pending() and d.execute("SELECT COUNT(*) FROM receipts WHERE status='UNKNOWN'").fetchone()[0]==0)
            now=self.clock();need(type(now)is int and self.start_ns<=now<self.start_ns+90*60*1_000_000_000)
            n=d.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
            lane_n,last=d.execute("SELECT COUNT(*),COALESCE(MAX(stage),0) FROM attempts WHERE lane=?",(lane,)).fetchone()
            stage_n=d.execute("SELECT COUNT(*) FROM attempts WHERE lane=? AND stage=?",(lane,stage)).fetchone()[0]
            lane_spent=d.execute("SELECT COALESCE(SUM(CASE WHEN r.status='COMPLETE' THEN r.estimate ELSE a.reserve END),0) FROM attempts a LEFT JOIN receipts r ON r.id=a.id WHERE a.lane=?",(lane,)).fetchone()[0]
            need(n<120 and lane_n<60 and stage_n<15 and last<=stage<=last+1 and self._spent()+RESERVE<=self.cap and lane_spent+RESERVE<=self.cap//2)
            need(d.execute("SELECT COUNT(*) FROM attempts WHERE lane=? AND request_sha=?",(lane,request_sha)).fetchone()[0]==0)
            ident=n+1;d.execute("INSERT INTO attempts VALUES (?,?,?,?,?,?)",(ident,lane,stage,request_sha,now,RESERVE));d.commit()
            return ident
        except Hold:
            try:d.rollback()
            except Exception:self.stopped=True;raise
            raise
        except BaseException:
            self.stopped=True
            try:d.rollback()
            except Exception:pass
            raise
    def complete(self,ident,receipt,*,disposition="USABLE"):
        need(not self.stopped and type(ident)is int)
        p=self._pending()
        if not (len(p)==1 and p[0][0]==ident):
            self.stopped=True;raise Hold("UNKNOWN_ATTEMPT_BINDING")
        try:
            need(disposition in ("USABLE","METERED_TRUNCATED"))
            need(type(receipt)is dict and set(receipt)=={"model","fingerprint","response_sha","usage"})
            need(receipt["model"]=="deepseek-flash" and type(receipt["fingerprint"])is str and 0<len(receipt["fingerprint"])<=256 and hx(receipt["response_sha"]))
            u=receipt["usage"];need(type(u)is dict and set(u)==USAGE and all(uint(v) for v in u.values()) and u["prompt_tokens"]==u["prompt_cache_hit_tokens"]+u["prompt_cache_miss_tokens"]<=MAX_INPUT and u["completion_tokens"]<=MAX_OUTPUT and u["total_tokens"]==u["prompt_tokens"]+u["completion_tokens"])
            fps={x[0] for x in self.db.execute("SELECT DISTINCT fingerprint FROM receipts WHERE status='COMPLETE'")};need(not fps or fps=={receipt["fingerprint"]})
            estimate=sum(u[k]*v for k,v in RATES.items());need(estimate<=RESERVE)
            need(disposition!="METERED_TRUNCATED" or u["completion_tokens"]==MAX_OUTPUT)
            now=self.clock();need(type(now)is int and now>=p[0][2])
        except Exception:
            self.unknown(ident)
            raise Hold("UNKNOWN_STOP")
        try:
            self.db.execute("INSERT INTO receipts VALUES (?,?,?,?,?,?,?,?,?)",(ident,"COMPLETE",c(u).decode(),estimate,receipt["model"],receipt["fingerprint"],receipt["response_sha"],now-p[0][2],disposition))
        except Exception:
            self.stopped=True
            raise
        return estimate
    def unknown(self,ident):
        need(type(ident)is int and len(self._pending())==1 and self._pending()[0][0]==ident)
        self.stopped=True;self.db.execute("INSERT INTO receipts(id,status) VALUES (?,?)",(ident,"UNKNOWN"))
    def close(self):self.db.close()
def audit(path):
    p=Path(path)/"ledger.sqlite";need(stat.S_ISREG(p.lstat().st_mode))
    d=sqlite3.connect(p.absolute().as_uri()+"?mode=ro",uri=True)
    try:
        occurrence,cap=d.execute("SELECT occurrence,cap FROM config").fetchone()
        rows=d.execute("SELECT a.id,a.lane,a.stage,a.request_sha,a.reserve,r.status,r.estimate FROM attempts a LEFT JOIN receipts r ON r.id=a.id ORDER BY a.id").fetchall()
        need(all(r[0]==i and r[4]==RESERVE for i,r in enumerate(rows,1)))
        obligation=sum(r[6] if r[5]=="COMPLETE" else r[4] for r in rows)
        known=sum(r[6] for r in rows if r[5]=="COMPLETE")
        return dict(occurrence=occurrence,cap_units=cap,attempts=len(rows),complete=sum(r[5]=="COMPLETE" for r in rows),unknown_or_pending=sum(r[5]!="COMPLETE" for r in rows),known_peak_estimate_units=known,conservative_obligation_units=obligation,metered_truncated=d.execute("SELECT COUNT(*) FROM receipts WHERE status='COMPLETE' AND disposition='METERED_TRUNCATED'").fetchone()[0],actual_billed_cny=None,resume_authorized=False)
    finally:d.close()
