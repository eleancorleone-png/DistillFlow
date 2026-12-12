"""Synthetic SQLite custody protocol. No credentials, callbacks, commands or native entry."""
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import multiprocessing as mp
import runpy
import sqlite3
from types import SimpleNamespace

q=SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name('projection.py'))))
CTX=mp.get_context('spawn')
HOLD='HOLD_UNKNOWN_NO_RETRY_NO_REENROLL'
GATE=79
DDL='CREATE TABLE history(n INTEGER PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL, head TEXT NOT NULL UNIQUE) STRICT'
GENESIS=q.digest('NC05-R2',q.BASE)

def _plan():
    rows=[]
    def add(kind,data):
        n=len(rows)+1
        prior=rows[-1][-1] if rows else GENESIS
        raw=q.pack(data).decode('ascii')
        rows.append((n,kind,raw,q.digest('R2-row',prior,n,kind,raw)))
    add('CONSUME',q.WIRE)
    prior=q.CONSUME
    entries=[]
    for seq in range(1,16):
        claim=q.reservation(seq,q.NS,prior)
        add('RESERVE',[seq,q.PLAN[seq-1],claim])
        raw=q.sample(seq,claim).decode('ascii')
        seal=q.digest('custody',q.ROLE_PINS[5],claim,raw)
        add('SEAL',[seq,raw,seal])
        prior=q.digest('reader',q.ROLE_PINS[6],seal)
        add('READBACK',[seq,prior])
        entries.append((claim,q.NS,raw,seal,prior))
    state=q.State(phase='READY',consumed=q.CONSUME,entries=tuple(entries))
    if not q.checked_prefix(state):
        raise ValueError('projection inconsistent')
    add('TERMINAL',q.terminal(state))
    return tuple(rows)

PLAN=_plan()
HEADS=(GENESIS,)+tuple(row[3] for row in PLAN)
ACTIVE='active'
PENDING='pending'

def _identity(path):
    st=path.lstat()
    return (st.st_dev,st.st_ino) if path.is_file() and not path.is_symlink() and st.st_nlink==1 else None

class _Witness:
    """Simulated out-of-db head, held by live test coordinator across worker exits."""
    def __init__(self,path):
        self.path=path
        self.identity=_identity(path)
        if self.identity is None:
            raise RuntimeError('bad synthetic root')
        self.lock=CTX.Lock()
        self.writer_gate=CTX.Lock()
        self.cell=CTX.RawArray('c',256)
        self._set(ACTIVE,0,False)

    def _set(self,phase,n,revoked):
        self.cell.value=q.pack([phase,n,HEADS[n],revoked])

    def _get(self):
        phase,n,head,revoked=json.loads(self.cell.value)
        if (phase not in (ACTIVE,PENDING) or not q.uint(n) or n>len(PLAN)
                or head!=HEADS[n] or type(revoked) is not bool
                or (phase==PENDING and n==0)):
            raise ValueError('anchor fault')
        return phase,n,head,revoked

    def revoke(self):
        if not self.lock.acquire(timeout=2):
            return False
        try:
            phase,n,_,revoked=self._get()
            if revoked:
                return False
            self._set(phase,n,True)
            return True
        finally:
            self.lock.release()

def _connect(path,mode):
    db=sqlite3.connect(path.as_uri()+'?mode='+mode,uri=True,timeout=0,isolation_level=None,
                       cached_statements=0)
    try:
        db.execute('PRAGMA trusted_schema=OFF')
        if mode=='ro':
            db.execute('PRAGMA query_only=ON')
        else:
            db.execute('PRAGMA synchronous=FULL')
            if db.execute('PRAGMA journal_mode').fetchone()!=('delete',):
                raise ValueError('wrong journal mode')
        return db
    except BaseException:
        db.close()
        raise

def _verify(db):
    if db.execute('SELECT type,name,sql FROM sqlite_schema WHERE sql IS NOT NULL').fetchall()!=[('table','history',DDL)]:
        raise ValueError('schema mismatch')
    rows=db.execute('SELECT n,kind,payload,head FROM history ORDER BY n LIMIT 49').fetchall()
    if len(rows)>len(PLAN) or tuple(rows)!=PLAN[:len(rows)]:
        raise ValueError('not exact fixed transcript')
    return len(rows)

def _bound(path,w):
    return (type(w) is _Witness and path==w.path and w.identity is not None
            and _identity(path)==w.identity)

def _snapshot(path,w):
    if not _bound(path,w) or not w.lock.acquire(timeout=2):
        return None
    try:
        return w._get()
    finally:
        w.lock.release()

def reconcile(path,w):
    """Read only. Never produces a writer, changes the head or repairs incomplete work."""
    fail=(HOLD,None)
    try:
        snap=_snapshot(path,w)
        if snap is None:
            return fail
        phase,n,_,revoked=snap
        with closing(_connect(path,'ro')) as db:
            db.execute('BEGIN')
            count=_verify(db)
            db.execute('ROLLBACK')
        if _snapshot(path,w)!=snap:
            return fail
        if phase==PENDING:
            return (HOLD,count) if count in (n-1,n) else fail
        if count!=n:
            return fail
        if n==len(PLAN):
            return ('SYNTHETIC_TERMINAL_READBACK_ONLY',count)
        return (HOLD,n)
    except (OSError,ValueError,sqlite3.Error,TypeError,AttributeError,IndexError):
        return fail

def describe(path,w):
    """Scope diagnostic, never a right to execute. Count alone is not a latch."""
    unavailable=('UNKNOWN_ANCHOR_OR_LEDGER_NO_RETRY',None,None)
    try:
        before=_snapshot(path,w)
        if before is None:
            return unavailable
        _,count=reconcile(path,w)
        if count is None or _snapshot(path,w)!=before:
            return unavailable
        phase,n,head,revoked=before
        if phase==PENDING:
            return ('SHARED_PENDING_NO_RETRY',count,revoked)
        if revoked:
            label='REVOKED_HISTORICAL_TERMINAL_ONLY' if n==len(PLAN) else 'SHARED_REVOKED_NO_REARM'
        elif n==len(PLAN):
            label='HISTORICAL_TERMINAL_ONLY'
        else:
            label='MATCHED_PREFIX_NO_SHARED_PENDING_OBSERVED'
        return (label,count,revoked)
    except (OSError,ValueError,sqlite3.Error,TypeError,AttributeError,IndexError):
        return unavailable

class _Writer:
    """Live synthetic baton only. No from-database recovery, rebinding or retry API."""
    def __init__(self,path,w):
        self.path=path
        self.w=w
        self.expected=0
        self.closed=False
        self.last_local="NEVER_CALLED"

    def consume(self):
        return self._once('CONSUME',0)

    def reserve(self,sequence):
        return self._once('RESERVE',sequence)

    def seal(self,sequence):
        return self._once('SEAL',sequence)

    def confirm(self,sequence):
        return self._once('READBACK',sequence)

    def finish(self):
        return self._once('TERMINAL',0)

    def _once(self,kind,sequence,fault=None):
        if self.closed:
            return False
        self.closed=True
        self.last_local="LOCAL_CLOSED_NO_SHARED_INFERENCE"
        w=self.w
        if type(w) is not _Witness or not w.writer_gate.acquire(False):
            return False
        try:
            return self._exclusive(kind,sequence,fault)
        finally:
            w.writer_gate.release()

    def _exclusive(self,kind,sequence,fault):
        n=self.expected
        if not q.uint(n) or n>=len(PLAN) or not q.uint(sequence):
            return False
        row=PLAN[n]
        need=0 if kind in ('CONSUME','TERMINAL') else (n-1)//3+1
        if row[1]!=kind or sequence!=need or fault not in (None,'before_commit','lost_ack'):
            return False
        w=self.w
        try:
            expected=(ACTIVE,n,HEADS[n],False)
            if _snapshot(self.path,w)!=expected:
                return False
            if kind=='READBACK' and reconcile(self.path,w)!=(HOLD,n):
                return False
            with closing(_connect(self.path,'rw')) as db:
                try:
                    db.execute('BEGIN IMMEDIATE')
                except sqlite3.OperationalError as e:
                    code=getattr(e,'sqlite_errorcode',None)
                    if type(code) is int and code & 255 in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED):
                        self.last_local="LOCAL_BEGIN_BUSY_NO_RESERVATION"
                    raise
                if _verify(db)!=n or not _bound(self.path,w) or not w.lock.acquire(timeout=2):
                    return False
                try:
                    if w._get()!=expected:
                        return False
                    # Linearize against revoke. Never clear PREPARE on error.
                    w._set(PENDING,n+1,False)
                    self.last_local="RESERVATION_PENDING_NO_RETRY"
                finally:
                    w.lock.release()
                db.execute('INSERT INTO history VALUES (?,?,?,?)',row)
                if fault=='before_commit':
                    return False
                db.execute('COMMIT')
            if fault=='lost_ack':
                return False
            if not _bound(self.path,w) or not w.lock.acquire(timeout=2):
                return False
            try:
                if w._get()!=(PENDING,n+1,HEADS[n+1],False):
                    return False
                w._set(ACTIVE,n+1,False)
                self.last_local="SYNTHETIC_ACK_ONLY"
                self.expected=n+1
                self.closed=(self.expected==len(PLAN))
                return True
            finally:
                w.lock.release()
        except (OSError,ValueError,sqlite3.Error,TypeError,AttributeError,IndexError):
            return False

@contextmanager
def fixture():
    """New isolated test universe only. Never opens an existing path or restores authority."""
    with TemporaryDirectory(prefix='nc05-synthetic-') as d:
        path=Path(d).resolve()/'synthetic.db'
        with path.open('xb'):
            pass
        with closing(_connect(path,'rw')) as db:
            db.execute(DDL)
        witness=_Witness(path)
        yield _Writer(path,witness)

if __name__=='__main__':
    raise SystemExit(GATE)
