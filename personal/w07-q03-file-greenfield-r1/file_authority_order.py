"""FILE authority ordering core; callable only inside an authenticated authority.

An ALLOW here is local ordering, not a signed response, remote attestation, or
proof that ReadFile happened. Never map it directly to an E1/current verdict.
"""
import os
import sqlite3
from contextlib import closing

SCHEMA = """
CREATE TABLE anchor(id INTEGER PRIMARY KEY CHECK(id=1), epoch BLOB NOT NULL,
                    ordinal INTEGER NOT NULL, clock_floor INTEGER NOT NULL);
CREATE TABLE grants(ticket BLOB PRIMARY KEY, binding BLOB NOT NULL,
                    begin_ms INTEGER NOT NULL, end_ms INTEGER NOT NULL,
                    phase INTEGER NOT NULL CHECK(phase BETWEEN 0 AND 4));
CREATE TABLE seen(challenge BLOB PRIMARY KEY);
"""

def pin(x):
    return type(x) is bytes and len(x) == 32 and any(x)

def tick(t):
    return type(t) is int and 0 <= t < 2**63-1

class Authority:
    def __init__(self, path, epoch):
        if not pin(epoch):
            raise ValueError("exact provisioned epoch required")
        from pathlib import Path
        self.uri = Path(path).absolute().as_uri() + "?mode=rw"
        self.epoch = epoch

    @staticmethod
    def create_new(path, epoch):
        """Offline provisioning only; an existing database is never reset."""
        obj = Authority(path, epoch)
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb"):
            pass
        # Preserve a partial file on error; never delete and recreate silently.
        with closing(sqlite3.connect(obj.uri, uri=True)) as db:
            db.executescript(SCHEMA)
            db.execute("INSERT INTO anchor VALUES (1,?,0,0)", (epoch,))
            db.commit()
        return obj

    def _transition(self, apply, now, floor):
        # 'now' is a trusted clock callback sampled under the write lock; 'floor'
        # is authenticated outside this module. Neither is supplied
        # by the observer. A monotonic persisted floor is not cross-domain proof.
        if not callable(now) or not tick(floor):
            return None
        try:
            with closing(sqlite3.connect(self.uri, uri=True, timeout=3)) as db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
                try:
                    sampled = now()
                except Exception:
                    return None
                if not tick(sampled):
                    return None
                head = db.execute("SELECT epoch,ordinal,clock_floor FROM anchor WHERE id=1").fetchone()
                if not head or head[0] != self.epoch or head[1] < floor or head[1] >= 2**63-2 or sampled < head[2]:
                    return None
                if not apply(db,sampled):
                    return None
                ordinal = head[1] + 1
                db.execute("UPDATE anchor SET ordinal=?,clock_floor=? WHERE id=1", (ordinal, sampled))
                db.commit()
                return ordinal
        except sqlite3.Error:
            # Operationally unknown, including ambiguous commit: no automatic
            # retry or fallback. Inspect authenticated durable state out of band.
            return None

    def grant(self, ticket, binding, begin_ms, end_ms, *, now, floor):
        # The authenticated operator/issuer, not the observer, calls this.
        if (not pin(ticket) or not pin(binding) or not tick(begin_ms) or not tick(end_ms)
                or begin_ms >= end_ms):
            return None
        def apply(db, sampled):
            if not begin_ms <= sampled < end_ms:
                return False
            return db.execute("INSERT OR IGNORE INTO grants VALUES(?,?,?,?,0)",
                              (ticket,binding,begin_ms,end_ms)).rowcount == 1
        return self._transition(apply, now, floor)

    def step(self, phase, ticket, binding, challenge, *, now, floor):
        # 'binding' is the digest of the authenticated complete enrolled scope:
        # host/boot, FileId + terminal length/hash, attempt/generation, the
        # exact lease, reader image and SID. Challenge checked by the adapter.
        phases = {"borrow": (0,1), "before_read": (1,2), "after_read": (2,3)}
        if type(phase) is not str or phase not in phases or not all(map(pin,(ticket,binding,challenge))):
            return None
        before, after = phases[phase]
        def apply(db, sampled):
            if not db.execute("INSERT OR IGNORE INTO seen VALUES(?)",(challenge,)).rowcount:
                return False
            return db.execute(
                "UPDATE grants SET phase=? WHERE ticket=? AND binding=? AND phase=? AND begin_ms<=? AND end_ms>?",
                (after,ticket,binding,before,sampled,sampled)).rowcount == 1
        return self._transition(apply, now, floor)

    def revoke(self, ticket, binding, *, now, floor):
        # If accepted before the final decision, no publication is allowed.
        # If a read was already admitted it might still execute; this does
        # not revoke issued OS I/O or publish an external result atomically.
        if not pin(ticket) or not pin(binding):
            return None
        def apply(db, sampled):
            return db.execute("UPDATE grants SET phase=4 WHERE ticket=? AND binding=? AND phase<3",
                              (ticket,binding)).rowcount == 1
        return self._transition(apply, now, floor)
