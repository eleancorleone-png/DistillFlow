"""Synthetic-only NC05 outer admission journal; always HOLD, no OS effects."""
import contextlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys

Fields = ("lineage", "attempt", "boot", "registration", "release", "request")
Digest = re.compile(r"[0-9a-f]{64}\Z")


def _hold(reason: str, phase: str | None = None) -> dict:
    return dict(state="HOLD", reason=reason, phase=phase,
                listener_allowed=False, dispatch=False, retry=False,
                qualification=False)


def _wire(pin: dict) -> str:
    if type(pin) is not dict:
        raise ValueError("invalid pins")
    pin = pin.copy()
    if (set(pin) != set(Fields)
            or any(type(v) is not str or not Digest.fullmatch(v)
                   or not any(c != "0" for c in v) for v in pin.values())):
        raise ValueError("invalid pins")
    return json.dumps(pin, sort_keys=True, separators=(",", ":"))


def _rollback_header(path: Path) -> bool:
    """Reject static WAL fixtures before even a mode=ro open can create sidecars.

    SQLite fileformat2 §1.3.3, wal §5, howtocorrupt §2.2: perform the raw
    read in its own process so close() cannot drop this process's POSIX
    locks. A format screen only, not a replacement for SQLite locking or
    protection against concurrent file replacement or format conversion.
    """
    if not path.is_file():
        return False
    check = """
import sys
with open(sys.argv[1], 'rb', buffering=0) as f:
    header = f.read(20)
if header[:16] == b'SQLite format 3' + bytes(1) and header[18:20] == bytes((1, 1)):
    print('rollback')
"""
    try:
        proc = subprocess.run([sys.executable, "-B", "-I", "-S", "-c", check, str(path)],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, timeout=10)
        return proc.returncode == 0 and proc.stdout.strip() == b"rollback"
    except (OSError, subprocess.SubprocessError):
        return False


def _scope_conflict(db, lineage, attempt):
    # Check both stored keys and canonical bytes in the same transaction.
    # An orphan or mismatched row cannot erase its original attempt by
    # changing one indexed column; unrelated intact scopes remain usable.
    def decode(raw):
        if type(raw) is not str:
            raise ValueError("invalid fixture record")
        pin = json.loads(raw)
        if _wire(pin) != raw:
            raise ValueError("invalid fixture record")
        return pin["lineage"], pin["attempt"]

    for owner, key, wire in db.execute("SELECT lineage,attempt,wire FROM prearm"):
        original, request = decode(wire)
        if ((owner, key) != (original, request)
                and (lineage in (owner, original) or attempt in (key, request))):
            return _hold("LOCAL_MARKER_CONFLICT")
    for owner, key, raw in db.execute(
            "SELECT r.lineage,p.attempt,r.wire FROM received AS r "
            "LEFT JOIN prearm AS p ON p.lineage=r.lineage "
            "WHERE p.lineage IS NULL OR r.wire IS NOT p.wire"):
        if owner != lineage and key != attempt:
            original, request = decode(raw)
            if original != lineage and request != attempt:
                continue
        return _hold("LOCAL_MARKER_CONFLICT" if key is None else "LOCAL_RECEIPT_CONFLICT")


class SyntheticJournal:
    """Single temporary local store. No protected identity or rollback claim.

    Provisioning is separate from reopening. No close/retry/dispatch method.
    Do not add these tables to the real #17 consumer database.
    """
    def __init__(self, scratch: Path):
        if not isinstance(scratch, Path):
            raise TypeError("scratch must be a pathlib path")
        self._path = scratch / "nc05-synthetic-outer.sqlite"

    @contextlib.contextmanager
    def _transaction(self, *, create=False):
        uri = self._path.resolve().as_uri() + ("?mode=rwc" if create else "?mode=rw")
        with contextlib.closing(sqlite3.connect(uri, uri=True, isolation_level=None,
                                               timeout=0.0)) as db:
            db.execute("PRAGMA synchronous=EXTRA")
            db.execute("BEGIN IMMEDIATE")
            try:
                yield db
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    db.execute("ROLLBACK")
                raise

    def provision_fixture(self):
        # Exclusively create; a restart must call record/read without provisioning.
        with self._path.open("xb"):
            pass
        with self._transaction(create=True) as db:
            db.execute("CREATE TABLE prearm(lineage TEXT PRIMARY KEY, attempt TEXT NOT NULL UNIQUE, wire TEXT NOT NULL)")
            db.execute("CREATE TABLE received(lineage TEXT PRIMARY KEY, wire TEXT NOT NULL)")

    @contextlib.contextmanager
    def _read_marker(self, wire: str, *, paired=False):
        """Keep the outer SQLite read transaction alive across a nested read."""
        # Derive lookup keys from the same canonical bytes being compared.
        frozen = json.loads(wire)
        lineage, attempt = frozen["lineage"], frozen["attempt"]
        path = self._path.resolve(strict=True)
        if not _rollback_header(path):
            raise ValueError("unsupported fixture format")
        uri = path.as_uri() + "?mode=ro"
        with contextlib.closing(sqlite3.connect(
                uri, uri=True, isolation_level=None, timeout=0.0)) as db:
            db.execute("BEGIN")
            # Keep the paired keyword for the R2 adapter. Both read paths
            # require rollback mode; a paired read must retain this lock.
            if db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
                raise ValueError("unsupported fixture journal mode")
            conflict = _scope_conflict(db, lineage, attempt)
            if conflict:
                yield conflict
                db.execute("ROLLBACK")
                return
            markers = db.execute(
                "SELECT lineage, attempt, wire FROM prearm "
                "WHERE lineage=? OR attempt=? LIMIT 2",
                (lineage, attempt)).fetchall()
            receipts = db.execute(
                "SELECT wire FROM received WHERE lineage=? LIMIT 2",
                (lineage,)).fetchall()
            if not markers and not receipts:
                result = _hold("LOCAL_NO_MATCH_NOT_ABSENCE")
            elif markers != [(lineage, attempt, wire)]:
                result = _hold("LOCAL_MARKER_CONFLICT")
            elif not receipts:
                result = _hold("LOCAL_PREARM_READBACK_ONLY", "PREARMED_UNRESOLVED")
            elif receipts != [(wire,)]:
                result = _hold("LOCAL_RECEIPT_CONFLICT")
            else:
                result = _hold("LOCAL_MOCK_RECEIPT_READBACK_ONLY", "RECEIVED_UNRESOLVED")
            yield result
            db.execute("ROLLBACK")

    def reconcile_attempt(self, pin: dict) -> dict:
        """Read local markers for one exact synthetic request after a lost ACK.

        Never insert a marker, acknowledge an effect, or infer absence from a
        missing row. Use a single read-only snapshot of both existing tables.
        Even a matching mock receipt has no external terminal meaning.
        """
        try:
            wire = _wire(pin)
            with self._read_marker(wire) as result:
                return result
        except (ValueError, sqlite3.Error, OSError, RuntimeError):
            return _hold("BAD_OR_UNAVAILABLE_JOURNAL")

    def record_prearm(self, pin: dict) -> dict:
        try:
            wire = _wire(pin)
            frozen = json.loads(wire)
            lineage, attempt = frozen["lineage"], frozen["attempt"]
            with self._transaction() as db:
                conflict = _scope_conflict(db, lineage, attempt)
                if conflict:
                    return conflict
                old = db.execute("SELECT attempt,wire FROM prearm WHERE lineage=?", (lineage,)).fetchone()
                if old is not None:
                    seen = db.execute("SELECT 1 FROM received WHERE lineage=?", (lineage,)).fetchone()
                    return _hold("LINEAGE_UNRESOLVED", "RECEIVED_UNRESOLVED" if seen else "PREARMED_UNRESOLVED")
                moved = db.execute("SELECT lineage FROM prearm WHERE attempt=?", (attempt,)).fetchone()
                if moved is not None:
                    return _hold("ATTEMPT_OTHER_LINEAGE")
                db.execute("INSERT INTO prearm VALUES(?,?,?)", (lineage, attempt, wire))
            return _hold("LOCAL_MARKER_ONLY", "PREARMED_UNRESOLVED")
        except (ValueError, sqlite3.Error, OSError, RuntimeError):
            return _hold("BAD_OR_UNAVAILABLE_JOURNAL")

    def record_mock_receipt(self, pin: dict) -> dict:
        # The caller supplies an ordinary fixture. It proves no real receipt.
        try:
            wire = _wire(pin)
            frozen = json.loads(wire)
            lineage, attempt = frozen["lineage"], frozen["attempt"]
            with self._transaction() as db:
                conflict = _scope_conflict(db, lineage, attempt)
                if conflict:
                    return conflict
                old = db.execute("SELECT attempt,wire FROM prearm WHERE lineage=?", (lineage,)).fetchone()
                if old != (attempt, wire):
                    return _hold("NOT_EXACT_PREARM")
                if db.execute("SELECT 1 FROM received WHERE lineage=?", (lineage,)).fetchone():
                    return _hold("MOCK_RECEIPT_ALREADY_RECORDED", "RECEIVED_UNRESOLVED")
                db.execute("INSERT INTO received VALUES(?,?)", (lineage, wire))
            return _hold("MOCK_RECEIPT_ONLY", "RECEIVED_UNRESOLVED")
        except (ValueError, sqlite3.Error, OSError, RuntimeError):
            return _hold("BAD_OR_UNAVAILABLE_JOURNAL")
