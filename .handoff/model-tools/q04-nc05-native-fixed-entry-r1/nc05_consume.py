"""NC05 offline issuer-side consumption record. No native ABI implementation.

Adapted from q04-issuer-fence-r2b: commit PENDING before checking the
consumption point, keep it on uncertainty, never resume an existing intent.
One existing protected local SQLite file per pre-enrolled attempt. No creation,
registration, key, effect, cleanup, grant generation or retry interface.

Trusted caller prerequisites (not provided by this module):
* Authenticate the original signed grant, its full binding and roles independently
  of this store. The raw bytes and their authenticated digest are BOTH required.
  Verify canonical principal equality, actual role tokens, held root, lease and
  observer readiness. Pins are digests, not proof. identity is the canonical
  observed identity digest (including process birth and token), not struct padding.
* Pin the one authoritative non-replaceable store and its file identity across
  all callers/restarts, exclude aliases, backups and re-enrollment. All revokers
  use this same store. A same-controller rollback is outside this guard.
* Supply a trusted monotonic clock from host_epoch. An outer durable intake must
  forbid resubmission after any uncertainty BEFORE our first PENDING commit.
  This ledger cannot know about work that never reached it.
* The committed digest is NOT a reusable bearer ticket. Revocation serializes
  against consumption, not against later Windows effects. Do not use this as
  permission to launch; a qualified provider must fence the actual effect.
"""
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import stat

PROFILE = "d0100cedfe806f81c4b5f3c983dc9964961f655e7258386e397a6b052ad1b978"
SCHEDULE = "7194fb951e4ff76704b9f08da48e6e389817a73bfdd61dba22bd2a5d8e88fc83"
MAX = 2**63 - 1
DDL = ("CREATE TABLE nc05(id INTEGER PRIMARY KEY CHECK(id=1), binding BLOB NOT NULL,"
       " generation INTEGER NOT NULL, revoked INTEGER NOT NULL,"
       " phase TEXT NOT NULL, tick INTEGER, receipt BLOB) STRICT")


@dataclass(frozen=True, repr=False)
class Pins:
    abi: int
    profile: bytes
    schedule: bytes
    release: bytes
    host_epoch: bytes
    attempt: bytes
    registration: bytes
    prearmed_observer: bytes
    protected_fixture: bytes
    identity: bytes
    issuer: bytes
    executor: bytes
    custodian: bytes
    observer: bytes
    grant_hash: bytes
    generation: int
    not_before: int
    expires: int


@dataclass(frozen=True, repr=False)
class StorePin:
    path: str
    device: int
    inode: int


def _require(ok):
    if not ok:
        raise ValueError("hold")


def _number(v):
    return type(v) is int and 0 < v <= MAX


def _binding(p):
    _require(type(p) is Pins and type(p.abi) is int and p.abi == 1)
    _require(_number(p.generation) and p.generation < MAX and
             _number(p.not_before) and _number(p.expires) and p.not_before < p.expires)
    parts = []
    for name in ("profile", "schedule", "release", "host_epoch", "attempt",
                 "registration", "prearmed_observer", "protected_fixture", "identity",
                 "issuer", "executor", "custodian", "observer", "grant_hash"):
        v = getattr(p, name)
        _require(type(v) is bytes and len(v) == 32 and any(v))
        parts.append(v.hex())
    _require(parts[:2] == [PROFILE, SCHEDULE])
    _require(len({p.issuer,p.executor,p.custodian,p.observer}) == 4)
    vector = ["NC05.consume.v1", p.abi, *parts, p.generation, p.not_before, p.expires]
    return sha256(json.dumps(vector, separators=(",",":")).encode("ascii")).digest()


def _path(s):
    _require(type(s) is StorePin and type(s.path) is str and
             type(s.device) is int and type(s.inode) is int and s.inode > 0)
    path = Path(s.path)
    _require(path.is_absolute() and path.resolve(strict=True) == path)
    st = path.lstat()
    _require(stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
             (st.st_dev,st.st_ino) == (s.device,s.inode))
    return path


def _receipt(binding, tick):
    return sha256(b"NC05.committed.v1" + binding + tick.to_bytes(8,"big")).digest()


def _read(db,p,key):
    _require(db.execute("SELECT type,name,sql FROM sqlite_schema LIMIT 2").fetchall()
             == [("table","nc05",DDL)])
    [(i,b,g,r,phase,t,d)] = db.execute("SELECT * FROM nc05 LIMIT 2").fetchall()
    _require(i == 1 and b == key and r in (0,1) and g == p.generation + r)
    _require(phase in ("READY","PENDING","CONSUMED"))
    if phase == "CONSUMED":
        _require(_number(t) and p.not_before <= t < p.expires and d == _receipt(key,t))
    else:
        _require(t is None and d is None)
    return phase,r


def _result(state, digest=None):
    return dict(state=state, record_sha256=digest, authority=False,
                dispatch=False, retry=False, qualified=False)


def _transaction(s,p,action,clock=None,original=None):
    key = _binding(p)
    if action == "consume":
        _require(type(original) is bytes and 0 < len(original) <= 1048576 and
                 sha256(original).digest() == p.grant_hash and callable(clock))
    path = _path(s)
    ro = action == "read"
    uri = path.as_uri() + ("?mode=ro" if ro else "?mode=rw")
    with closing(sqlite3.connect(uri, uri=True, isolation_level=None, timeout=5)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA synchronous=FULL")
        _require(db.execute("PRAGMA synchronous").fetchone()==(2,))
        _require(db.execute("PRAGMA journal_mode").fetchone()==("delete",))
        db.execute("BEGIN" if ro else "BEGIN IMMEDIATE")
        _path(s)
        phase,revoked = _read(db,p,key)
        if ro:
            return _result("HOLD_" + phase + ("_REVOKED" if revoked else ""))
        if revoked:
            return _result("HOLD_REVOKED")
        record = None
        if action == "revoke":
            sql = "UPDATE nc05 SET generation=generation+1,revoked=1"
            args,state = (), "REVOKED_" + phase
        else:
            _require(action == "consume" and phase == "READY")
            _require(db.execute("UPDATE nc05 SET phase='PENDING'").rowcount == 1)
            db.execute("COMMIT")
            db.execute("BEGIN IMMEDIATE")
            _path(s)
            _require(_read(db,p,key) == ("PENDING",0))
            now = clock()
            _require(_number(now) and p.not_before <= now < p.expires)
            record = _receipt(key,now)
            sql = "UPDATE nc05 SET phase='CONSUMED',tick=?,receipt=?"
            args,state = (now,record), "CONSUMED_RECORD_ONLY"
        _require(db.execute(sql,args).rowcount == 1)
        db.execute("COMMIT")
        _path(s)
        return _result(state, record.hex() if record else None)


def consume(s,p,original,clock):
    """One invocation only. Require separate issuer authentication before calling."""
    try:
        return _transaction(s,p,"consume",clock,original)
    except Exception:
        return _result("HOLD_UNKNOWN")


def reconcile(s,p):
    """Read only; never returns an actuation credential or resumes a pending call."""
    try:
        return _transaction(s,p,"read")
    except Exception:
        return _result("HOLD_UNKNOWN")


def revoke(s,p):
    """Trusted revoker only. An earlier commit remains consumed after revocation."""
    try:
        return _transaction(s,p,"revoke")
    except Exception:
        return _result("HOLD_UNKNOWN")
