"""R2a fixture add-on. Synthetic CONSUME only; no tokens, dispatch or rearming.
Use only in a fresh private temporary test universe. Cross-process observers
retain the original Pin. Same-controller rollback/replacement is out of scope.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
import secrets
import sqlite3
import custody as c

DDL = "CREATE TABLE fence(n INTEGER PRIMARY KEY, item TEXT NOT NULL) STRICT"
STATE = {(), ('R',), ('P',), ('P','R'), ('P','C'), ('P','C','R')}
UNKNOWN = (c.HOLD, None, None, None)
FAULTS = (OSError, ValueError, sqlite3.Error, TypeError, AttributeError, IndexError)

@dataclass(frozen=True)
class Pin:
    history: Path
    hid: tuple
    fence: Path
    fid: tuple
    epoch: str

def _match(pin):
    return (type(pin) is Pin and pin.hid and pin.fid and pin.hid != pin.fid
            and c._identity(pin.history) == pin.hid and c._identity(pin.fence) == pin.fid)

def _check(db,pin):
    if db.execute("SELECT type,name,sql FROM sqlite_schema WHERE sql IS NOT NULL").fetchall() != [('table','fence',DDL)]:
        raise ValueError('schema')
    rows=db.execute('SELECT n,item FROM fence ORDER BY n LIMIT 5').fetchall()
    if not rows or rows[0] != (0,pin.epoch) or [r[0] for r in rows] != list(range(len(rows))):
        raise ValueError('registration')
    states=tuple(r[1] for r in rows[1:])
    if states not in STATE:
        raise ValueError('phase')
    return states

@contextmanager
def fixture():
    with c.fixture() as w:
        f=w.path.with_name('synthetic-issuer.db')
        with f.open('xb'):
            pass
        fid=c._identity(f)
        pin=Pin(w.path,w.w.identity,f,fid,c.q.digest('R2b-synthetic',secrets.token_hex(16),w.w.identity,fid,c.HEADS[1]))
        with closing(c._connect(f,'rw')) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute(DDL)
            db.execute('INSERT INTO fence VALUES (0,?)',(pin.epoch,))
            db.execute('COMMIT')
        yield pin,w

def _append(db,states,letter):
    if states+(letter,) not in STATE:
        raise ValueError('invalid transition')
    db.execute('INSERT INTO fence VALUES (?,?)',(len(states)+1,letter))
    db.execute('COMMIT')

def revoke(pin):
    """Serializes against P/C; failure is UNKNOWN, never assume the revoke took."""
    try:
        if not _match(pin):
            return c.HOLD
        with closing(c._connect(pin.fence,'rw')) as db:
            db.execute('BEGIN IMMEDIATE')
            states=_check(db,pin)
            if 'R' in states or not _match(pin):
                return c.HOLD
            _append(db,states,'R')
        return 'SYNTHETIC_REVOKED' if _match(pin) else c.HOLD
    except FAULTS:
        return c.HOLD

def consume(pin,w,fault=None):
    """No writer reconstruction. Must use only this wrapper, never raw R2a for dispatch."""
    try:
        if fault not in (None,'after_intent','before_commit','lost_ack') or not _match(pin):
            return c.HOLD
        if w.path != pin.history or w.w.identity != pin.hid or w.closed or w.expected != 0:
            return c.HOLD
        with closing(c._connect(pin.fence,'rw')) as db:
            db.execute('BEGIN IMMEDIATE')
            if _check(db,pin) or not _match(pin) or c.describe(w.path,w.w)!=('MATCHED_PREFIX_NO_SHARED_PENDING_OBSERVED',0,False):
                return c.HOLD
            _append(db,(),'P')
            if fault=='after_intent':
                return c.HOLD
            db.execute('BEGIN IMMEDIATE')
            if _check(db,pin)!=('P',) or not _match(pin):
                return c.HOLD
            if not w._once('CONSUME',0,fault) or not _match(pin):
                return c.HOLD
            _append(db,('P',),'C')
        return 'SYNTHETIC_COMMIT_ONLY' if inspect(pin)==(c.HOLD,('P','C'),1,False) else c.HOLD
    except FAULTS:
        return c.HOLD

def inspect(pin):
    """Diagnostic snapshots without shared memory; never issue or restore a writer."""
    try:
        if not _match(pin):
            return UNKNOWN
        with closing(c._connect(pin.fence,'ro')) as db:
            db.execute('BEGIN')
            states=_check(db,pin)
            with closing(c._connect(pin.history,'ro')) as ledger:
                ledger.execute('BEGIN')
                n=c._verify(ledger)
            if not _match(pin) or n>1 or ('C' in states and n!=1) or ('P' not in states and n!=0):
                return UNKNOWN
            return c.HOLD,states,n,'R' in states
    except FAULTS:
        return UNKNOWN

if __name__=='__main__':
    raise SystemExit(79)
