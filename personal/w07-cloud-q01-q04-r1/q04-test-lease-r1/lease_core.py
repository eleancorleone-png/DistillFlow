"""Q04 isolated TEST_LEASE. No dispatch, keys, product credentials or live ports.
A trusted test harness retains Pin in a private fresh directory for one generation.
Both databases share the same admin. A rolled-back pair is NOT detectable here.
The only effect is one inert SQLite marker; this cannot authorize a Windows action.
"""
from contextlib import closing, contextmanager
from dataclasses import astuple, dataclass
import hashlib
import json
from pathlib import Path
import secrets
import sqlite3
import stat
import time

# Exact DDL and transition set from .handoff/model-tools/q04-issuer-fence-r2b/
# issuer_delta.py @44d42bdb4715061fc2e6781b1be38fd371aca6a0, Git blob
# c00ea1f9bdc6bac7f1da1d3f3ff8b1e7c0393974. No original writer imported.
DDL = "CREATE TABLE fence(n INTEGER PRIMARY KEY, item TEXT NOT NULL) STRICT"
STATE = {(), ('R',), ('P',), ('P','R'), ('P','C'), ('P','C','R')}
EFFECT = "CREATE TABLE effect(n INTEGER PRIMARY KEY CHECK(n=1), item TEXT NOT NULL) STRICT"
HEAD = "CREATE TABLE head(n INTEGER PRIMARY KEY CHECK(n=1), item TEXT NOT NULL) STRICT"
HOLD = "HOLD_READ_ONLY_RECONCILE"
FAULT = (OSError, ValueError, TypeError, OverflowError, sqlite3.Error, AttributeError)


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class Scope:
    epoch: str
    attempt: str
    generation: int
    stage: str
    role: str
    image: str
    source: str
    expected: str
    start: int
    expiry: int


@dataclass(frozen=True)
class Pin:
    journal: Path
    jid: tuple
    current: Path
    cid: tuple
    scope: Scope


def _id(path):
    s = path.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or not s.st_ino:
        raise ValueError('unbound file')
    return s.st_dev, s.st_ino


def _bind(p):
    if (type(p) is not Pin or not p.jid or p.jid == p.cid or
            _id(p.journal) != p.jid or _id(p.current) != p.cid):
        raise ValueError('unbound head or journal')
    return digest('Q04-TEST-LEASE-1', p.jid, p.cid, astuple(p.scope))


@contextmanager
def _db(p, write):
    _bind(p)
    mode = '?mode=rw' if write else '?mode=ro'
    with closing(sqlite3.connect(p.journal.as_uri()+mode, uri=True,
                                 timeout=5, isolation_level=None)) as db:
        db.execute('PRAGMA trusted_schema=OFF')
        db.execute('ATTACH DATABASE ? AS witness', (p.current.as_uri()+mode,))
        for schema in ('main','witness'):
            if db.execute(f'PRAGMA {schema}.journal_mode').fetchone() != ('delete',):
                raise ValueError('rollback journal required')
            if write:
                db.execute(f'PRAGMA {schema}.synchronous=FULL')
        db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        _bind(p)
        yield db
        # closing an uncommitted connection rolls it back


def _state(db, p):
    binding = _bind(p)
    for schema, expected in [('main', [EFFECT, DDL]), ('witness', [HEAD])]:
        if [r[0] for r in db.execute(
                f'SELECT sql FROM {schema}.sqlite_schema ORDER BY name LIMIT 3')] != expected:
            raise ValueError('schema drift')
    rows = db.execute('SELECT n,item FROM main.fence ORDER BY n LIMIT 5').fetchall()
    states = tuple(row[1] for row in rows[1:])
    if (states not in STATE or rows != list(enumerate((binding,)+states)) or
            db.execute('SELECT * FROM witness.head LIMIT 2').fetchall() !=
            [(1, digest('head', binding, states))]):
        raise ValueError('head or transition mismatch')
    markers = db.execute('SELECT * FROM main.effect LIMIT 2').fetchall()
    if markers != ([(1, digest('inert', binding))] if 'C' in states else []):
        raise ValueError('marker mismatch')
    return states


def issue(folder, *, ttl_ns=60_000_000_000):
    """Fresh registration only. A failed issue is terminal for this directory."""
    if type(ttl_ns) is not int or not 0 < ttl_ns <= 60_000_000_000:
        raise ValueError('ttl')
    root = Path(folder).resolve(strict=True)
    j, c = root/'journal.db', root/'current.db'
    for f in (j,c):
        with f.open('xb'):
            pass
    start = time.monotonic_ns()
    attempt = secrets.token_hex(16)
    scope = Scope(secrets.token_hex(16), attempt, 1, 'TEST_MARKER_ONLY', 'test-broker',
                  digest('inert-image'), digest('inert-stream', attempt),
                  digest('inert-payload', attempt), start, start+ttl_ns)
    p = Pin(j,_id(j),c,_id(c),scope)
    binding = _bind(p)
    with _db(p, True) as db:
        db.execute(DDL)
        db.execute(EFFECT)
        db.execute(HEAD.replace('TABLE head', 'TABLE witness.head'))
        db.execute('INSERT INTO fence VALUES(0,?)', (binding,))
        db.execute('INSERT INTO witness.head VALUES(1,?)', (digest('head',binding,()),))
        _state(db,p)
        db.execute('COMMIT')
    return p


def _append(db,p,states,letter):
    updated = states+(letter,)
    if updated not in STATE:
        raise ValueError('illegal transition')
    db.execute('INSERT INTO fence VALUES(?,?)', (len(updated),letter))
    db.execute('UPDATE witness.head SET item=? WHERE n=1', (digest('head',_bind(p),updated),))
    if _state(db,p) != updated:
        raise ValueError('drift')
    db.execute('COMMIT')


def revoke(p):
    try:
        with _db(p,True) as db:
            state = _state(db,p)
            if 'R' in state:
                return 'ALREADY_REVOKED'
            _append(db,p,state,'R')
            return 'REVOKED_AFTER_MARKER' if 'C' in state else 'REVOKED'
    except FAULT:
        return HOLD


def reconcile(p):
    """No write/reopen/rearm. A current trusted Pin is required even for readback."""
    try:
        with _db(p,False) as db:
            state = _state(db,p)
            if state == ('P',):
                return HOLD, 0
            return {(): 'ISSUED_ONLY', ('R',): 'REVOKED', ('P','R'): 'REVOKED',
                    ('P','C'): 'MARKER_ONLY', ('P','C','R'): 'MARKER_THEN_REVOKED'}[state], int('C' in state)
    except FAULT:
        return HOLD, None


def claim_at_use(p,scope,*,fault=None):
    """One intent and one modeled transition. Never accept an effect callback."""
    try:
        if type(scope) is not Scope or type(p) is not Pin or digest(astuple(scope)) != digest(astuple(p.scope)):
            return 'DENY_SCOPE'
        if fault not in (None, 'interrupted', 'revoke_between', 'before_commit', 'lost_ack'):
            return HOLD
        with _db(p,True) as db:
            state = _state(db,p)
            if 'R' in state:
                return 'DENY_REVOKED'
            if 'C' in state:
                return 'DENY_SPENT'
            if state:
                return HOLD
            if not scope.start <= time.monotonic_ns() < scope.expiry:
                return 'DENY_TIME'
            _append(db,p,(),'P')
        if fault == 'interrupted':
            return HOLD
        if fault == 'revoke_between' and revoke(p) != 'REVOKED':
            return HOLD
        with _db(p,True) as db:
            state = _state(db,p)
            if state == ('P','R'):
                return 'DENY_REVOKED'
            if state != ('P',):
                return HOLD
            marker = digest('inert', _bind(p))
            if not scope.start <= time.monotonic_ns() < scope.expiry:
                return HOLD
            db.execute('INSERT INTO main.effect VALUES(1,?)', (marker,))
            if fault == 'before_commit':
                return HOLD
            _append(db,p,state,'C')
        return HOLD if fault == 'lost_ack' else 'TEST_MARKER_COMMITTED'
    except FAULT:
        return HOLD
