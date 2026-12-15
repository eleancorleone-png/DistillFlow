"""Separate-domain FILE service adapter. Never install in the application.

Only independent offline custody may populate the dedicated store. The slot
is exactly the one calculated by R26 respond. NEW requires independent proof
of original issuance and non-use, including before migration. Absence is
never that proof. A copy of this SQLite database has NO rollback resistance.
"""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3

from channel_r27 import (FRAME_BYTES, LiveAuthority, Profile, close_authority,
                         require)
import state_continuity_r26 as r26


# Offline schema contract only. No creation, registration or migration at runtime.
SCHEMA = """
CREATE TABLE installation(id INTEGER PRIMARY KEY CHECK(id=1),
 domain BLOB NOT NULL, store_id BLOB NOT NULL, public_key BLOB NOT NULL,
 server_pin BLOB NOT NULL, client_pin BLOB NOT NULL) STRICT;
CREATE TABLE tickets(slot BLOB PRIMARY KEY CHECK(length(slot)=32),
 binding BLOB NOT NULL CHECK(length(binding)=32), floor INTEGER NOT NULL,
 phase TEXT NOT NULL, head BLOB,
 CHECK((phase='NEW' AND head IS NULL) OR
       (phase IN ('RESERVED','COMMITTED') AND head IS NOT NULL AND length(head)=32)))
 STRICT, WITHOUT ROWID;
"""
_INSTALL, _TICKETS = SCHEMA.strip().rstrip(";").split(";\n")


@dataclass(frozen=True, slots=True)
class _Register:
    path: Path
    profile: Profile
    live: LiveAuthority

    def _run(self, slot, *, read, expected=None, desired=None):
        p, path = self.profile, self.path
        require(r26._pin(slot) and type(path) is type(Path()) and path.is_absolute()
                and path.resolve(strict=True) == path and path.is_file())
        mode = "?mode=ro" if read else "?mode=rw"
        with closing(sqlite3.connect(path.as_uri() + mode, uri=True, timeout=2,
                                     isolation_level=None)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            require(db.execute("PRAGMA journal_mode").fetchone() in
                    (("delete",), ("wal",), ("persist",), ("truncate",)))
            db.execute("BEGIN" if read else "BEGIN IMMEDIATE")
            require(db.execute("SELECT type,name,sql FROM sqlite_schema ORDER BY name LIMIT 3")
                    .fetchall() == [("table", "installation", _INSTALL),
                                    ("table", "tickets", _TICKETS)])
            require(db.execute("SELECT * FROM installation LIMIT 2").fetchall() == [
                (1, p.domain, p.store_id, p.public_key, p.server_der_sha256, p.client_der_sha256)])
            where = " WHERE slot=? AND binding=? AND floor=?"
            args = (slot, p.binding, p.floor)
            query = "SELECT phase,head FROM tickets" + where + " LIMIT 2"
            self.live.remaining()  # including time waiting for the writer lock
            if read:
                rows = db.execute(query, args).fetchall()
                require(len(rows) == 1 and rows[0][0] == "COMMITTED" and r26._pin(rows[0][1]))
                result = rows[0][1]
            else:
                # R26's expected=None means consume explicit NEW here. Never INSERT.
                require(r26._pin(desired))
                if expected is None:
                    phase, compare, extra = "RESERVED", " AND phase='NEW' AND head IS NULL", ()
                else:
                    require(r26._pin(expected))
                    phase, compare, extra = "COMMITTED", " AND phase='RESERVED' AND head=?", (expected,)
                cursor = db.execute("UPDATE tickets SET phase=?,head=?" + where + compare,
                                    (phase, desired, *args, *extra))
                require(cursor.rowcount == 1 and db.total_changes == 1)
                require(db.execute(query, args).fetchall() == [(phase, desired)])
                result = True
            self.live.remaining()
            db.execute("COMMIT")
            return result

    def read(self, slot):
        return self._run(slot, read=True)

    def compare_exchange(self, slot, expected, desired):
        return self._run(slot, read=False, expected=expected, desired=desired)


def serve(*, profile, live, path, sign):
    """One independently admitted session. Failure closes without a receipt.

    sign is the protected R26 service signer. No key handling here. The
    launcher supplies the path, admitted operations and cut before wire I/O.
    """
    try:
        require(type(profile) is Profile and type(live) is LiveAuthority and callable(sign))
        live.check(profile, live.operations, server=True)
        register = _Register(path, profile, live)
        for step in live.operations:
            frame = live.receive(FRAME_BYTES, live.expires_ns)
            live.check(profile, live.operations, server=True)
            reply = r26.respond(frame, cut=profile.cut(bytes([step])), read=register.read,
                                compare_exchange=register.compare_exchange, sign=sign)
            live.remaining()
            live.send(reply)
    finally:
        close_authority(live)
