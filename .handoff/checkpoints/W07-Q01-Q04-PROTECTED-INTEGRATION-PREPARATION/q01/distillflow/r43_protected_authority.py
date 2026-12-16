"""Opt-in R43 role-side exact authorization gate for one prospective Q01 case.

Invoke only inside the independently controlled authority process. Its operator
must provision the bound database, supply the authority-only signing adapter
and enroll facts obtained through a trusted workflow (never a candidate echo).
This module does not configure ACLs, sign keys, capture receipts or dispatch.
"""
import os
from pathlib import Path
import sqlite3
from contextlib import closing, contextmanager

from ._ollama import digest, is_digest, wire
from .r43_external_q01 import Signed, _now, _parse

_OPS = ("PREPARE", "SEND", "READBACK")
_COLUMNS = {
    "PREPARE": {"scope_sha256", "manifest", "event", "campaign", "endpoint", "plan_sha256"},
    "SEND": {"event", "attempt_id", "request_sha256", "request_bytes", "binding_sha256",
             "ready_sha256", "prepare_sha256", "prepared_at_ms"},
    "READBACK": {"event", "attempt_id", "request_sha256", "request_bytes", "binding_sha256",
                 "custody_sha256"},
}
_ATTEMPT = ("event", "attempt_id", "request_sha256", "request_bytes", "binding_sha256")

def _require(condition, reason):
    if not condition:
        raise ValueError("Q01_ROLE_" + reason)

def _facts(operation, facts):
    _require(type(facts) is dict and set(facts) == _COLUMNS[operation], "FACT_FIELDS")
    _require(all(is_digest(v) for k, v in facts.items() if k.endswith("_sha256"))
             and all(type(facts[k]) is str and 0 < len(facts[k]) <= 128
                     for k in ("event", "attempt_id") if k in facts), "FACT_VALUE")
    if operation != "PREPARE":
        _require(type(facts["request_bytes"]) is int and 0 < facts["request_bytes"] <= 262144,
                 "REQUEST_SIZE")
    if operation == "SEND":
        _require(type(facts["prepared_at_ms"]) is int and facts["prepared_at_ms"] > 0, "TIMELINE")
    if operation == "PREPARE":
        ep = facts["endpoint"]
        _require(type(ep) is dict and set(ep) == {"model", "artifact", "port"}
                 and type(ep["model"]) is str and 0 < len(ep["model"]) <= 128
                 and is_digest(ep["artifact"]) and type(ep["port"]) is int
                 and 0 < ep["port"] <= 65535
                 and is_digest(facts["manifest"]) and is_digest(facts["campaign"]), "ENDPOINT")
    return wire(facts)

class ProtectedAuthority:
    """A bounded callable behind an already authenticated authority transport.

    Database ownership, file identities, the transport deadline/principal and
    signing key custody must be enforced outside this library. Exact facts are
    registered in phase order on the trusted side, not through the exchange.
    A SEND decision reflects this DB transaction, not the eventual model POST.
    A revoke strictly after an issued lease requires an observer/backend
    interlock to stop a later POST. This adapter does not supply that interlock
    or protect against rollback/replacement of its database or trusted clock.
    """
    def __init__(self, path, deployment, signer, *, lease_ms=1000, clock=_now):
        self._path = Path(path)
        _require(self._path.is_absolute() and is_digest(deployment) and callable(signer)
                 and callable(clock) and type(lease_ms) is int and 0 < lease_ms <= 30000,
                 "CONFIG")
        self._deployment, self._sign, self._lease, self._clock = deployment, signer, lease_ms, clock

    @contextmanager
    def _open(self, *, write, read_clock=True):
        mode = "rw" if write else "ro"
        with closing(sqlite3.connect(self._path.as_uri() + "?mode=" + mode,
                                     uri=True, timeout=.25, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            try:
                rows = db.execute("SELECT deployment, revoked, watermark_ms FROM meta").fetchall()
                _require(len(rows) == 1 and rows[0][0] == self._deployment, "DB_BINDING")
                now = None
                if read_clock:
                    try:
                        now = self._clock()
                    except Exception:
                        raise ValueError("Q01_ROLE_CLOCK_UNAVAILABLE") from None
                    _require(type(now) is int and now > 0 and now >= rows[0][2], "CLOCK")
                yield db, rows[0][1], now
                db.execute("COMMIT")
            except BaseException:
                if db.in_transaction:
                    try:
                        db.execute("ROLLBACK")
                    except sqlite3.Error:
                        pass  # Preserve the original refusal or storage failure.
                raise

    def provision_empty(self):
        """Trusted operator only: create once; never replace an existing path."""
        fd = os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        os.close(fd)
        with closing(sqlite3.connect(self._path, isolation_level=None)) as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE meta(deployment TEXT PRIMARY KEY, revoked INTEGER NOT NULL, "
                       "watermark_ms INTEGER NOT NULL)")
            db.execute("CREATE TABLE allowed(op TEXT PRIMARY KEY, facts BLOB NOT NULL, "
                       "expires_ms INTEGER NOT NULL, consumed INTEGER NOT NULL, proof_sha256 TEXT)")
            db.execute("INSERT INTO meta VALUES (?,0,0)", (self._deployment,))
            db.execute("COMMIT")

    def enroll(self, operation, facts, *, expires_ms):
        _require(type(operation) is str and operation in _OPS, "OPERATION")
        encoded = _facts(operation, facts)
        with self._open(write=True) as (db, revoked, now):
            _require(revoked == 0 and type(expires_ms) is int and now < expires_ms, "NOT_CURRENT")
            index = _OPS.index(operation)
            if index:
                prev = db.execute("SELECT facts, consumed, proof_sha256 FROM allowed WHERE op=?",
                                  (_OPS[index-1],)).fetchone()
                _require(prev is not None and prev[1] == 1 and is_digest(prev[2]), "NO_PRIOR_DECISION")
                previous = _parse(prev[0])
                bound = ("event",) if operation == "SEND" else _ATTEMPT
                _require(all(previous[k] == facts[k] for k in bound), "OCCURRENCE")
            if operation == "SEND":
                _require(facts["prepare_sha256"] == prev[2], "PREPARE_PIN")
            db.execute("INSERT INTO allowed VALUES (?,?,?,0,NULL)", (operation, encoded, expires_ms))
            db.execute("UPDATE meta SET watermark_ms=?", (now,))

    def revoke(self):
        # Revocation is monotonic and remains available if the clock fails.
        with self._open(write=True, read_clock=False) as (db, _, _):
            db.execute("UPDATE meta SET revoked=1")

    def __call__(self, raw):
        try:
            return self._decide(raw)
        except sqlite3.Error:
            # Unchanged R43 maps ValueError to authority-unavailable/HOLD.
            raise ValueError("Q01_ROLE_STORAGE_UNAVAILABLE") from None

    def _decide(self, raw):
        row = _parse(raw)
        _require(set(row) == {"profile", "nonce", "operation", "deployment", "facts"}
                 and row["profile"] == "Q01-EXTERNAL-CHALLENGE/1"
                 and row["deployment"] == self._deployment and is_digest(row["nonce"])
                 and type(row["operation"]) is str and row["operation"] in _OPS, "CHALLENGE")
        operation = row["operation"]
        exact = _facts(operation, row["facts"])
        writable = operation != "READBACK"
        failure = None
        with self._open(write=writable) as (db, revoked, now):
            pin = db.execute("SELECT facts, expires_ms, consumed FROM allowed WHERE op=?",
                             (operation,)).fetchone()
            _require(revoked == 0 and pin is not None and pin[0] == exact and now < pin[1]
                     and pin[2] == 0, "NOT_CURRENT")
            if operation == "SEND":
                _require(row["facts"]["prepared_at_ms"] <= now, "TIMELINE")
            response = wire(dict(profile="Q01-EXTERNAL-DECISION/1", challenge=row,
                                 decision="ALLOW", issued_ms=now,
                                 expires_ms=min(now + self._lease, pin[1])))
            if writable:
                # Never export proof before commit. A normal signer failure
                # still commits consumption, without marking a proof issued.
                db.execute("UPDATE allowed SET consumed=1 WHERE op=?", (operation,))
                db.execute("UPDATE meta SET watermark_ms=?", (now,))
            try:
                signature = self._sign(response)
                _require(type(signature) is bytes and 0 < len(signature) <= 4096, "SIGNATURE")
            except Exception:
                failure = ValueError("Q01_ROLE_SIGNING_UNCONFIRMED")
            else:
                if writable:
                    db.execute("UPDATE allowed SET proof_sha256=? WHERE op=?",
                               (digest(response), operation))
        if failure is not None:
            raise failure
        return Signed(response, signature)
