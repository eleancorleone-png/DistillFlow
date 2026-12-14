"""Synthetic-only NC05 outer admission journal; always HOLD, no OS effects."""
import contextlib
import json
from pathlib import Path
import re
import sqlite3

Fields = ("lineage", "attempt", "boot", "registration", "release", "request")
Digest = re.compile(r"[0-9a-f]{64}\Z")


def _hold(reason: str, phase: str | None = None) -> dict:
    return dict(state="HOLD", reason=reason, phase=phase,
                listener_allowed=False, dispatch=False, retry=False,
                qualification=False)


def _wire(pin: dict) -> str:
    if (type(pin) is not dict or set(pin) != set(Fields)
            or any(type(v) is not str or not Digest.fullmatch(v)
                   or not any(c != "0" for c in v) for v in pin.values())):
        raise ValueError("invalid pins")
    return json.dumps(pin, sort_keys=True, separators=(",", ":"))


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
        uri = self._path.resolve().as_uri() + "?mode=ro"
        with contextlib.closing(sqlite3.connect(
                uri, uri=True, isolation_level=None, timeout=0.0)) as db:
            db.execute("BEGIN")
            # The paired read needs rollback-journal locking, not a WAL
            # snapshot that can advance while the other store is sampled.
            if paired and db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
                raise ValueError("unsupported fixture journal mode")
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
            lineage = pin["lineage"]
            with self._transaction() as db:
                old = db.execute("SELECT wire FROM prearm WHERE lineage=?", (lineage,)).fetchone()
                if old is not None:
                    seen = db.execute("SELECT 1 FROM received WHERE lineage=?", (lineage,)).fetchone()
                    return _hold("LINEAGE_UNRESOLVED", "RECEIVED_UNRESOLVED" if seen else "PREARMED_UNRESOLVED")
                moved = db.execute("SELECT lineage FROM prearm WHERE attempt=?", (pin["attempt"],)).fetchone()
                if moved is not None:
                    return _hold("ATTEMPT_OTHER_LINEAGE")
                db.execute("INSERT INTO prearm VALUES(?,?,?)", (lineage, pin["attempt"], wire))
            return _hold("LOCAL_MARKER_ONLY", "PREARMED_UNRESOLVED")
        except (ValueError, sqlite3.Error):
            return _hold("BAD_OR_UNAVAILABLE_JOURNAL")

    def record_mock_receipt(self, pin: dict) -> dict:
        # The caller supplies an ordinary fixture. It proves no real receipt.
        try:
            wire = _wire(pin)
            lineage = pin["lineage"]
            with self._transaction() as db:
                old = db.execute("SELECT wire FROM prearm WHERE lineage=?", (lineage,)).fetchone()
                if old != (wire,):
                    return _hold("NOT_EXACT_PREARM")
                if db.execute("SELECT 1 FROM received WHERE lineage=?", (lineage,)).fetchone():
                    return _hold("MOCK_RECEIPT_ALREADY_RECORDED", "RECEIVED_UNRESOLVED")
                db.execute("INSERT INTO received VALUES(?,?)", (lineage, wire))
            return _hold("MOCK_RECEIPT_ONLY", "RECEIVED_UNRESOLVED")
        except (ValueError, sqlite3.Error):
            return _hold("BAD_OR_UNAVAILABLE_JOURNAL")
