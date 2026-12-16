"""Owner-side Q04 lab authority. One fresh, no-effect scope per private store.

Run this adapter OUTSIDE the candidate, behind an independently administered
boundary. Only a trusted operator supplies paths, release and manifest pins,
the external registration pin, clock (UTC seconds), and E/K/W review inputs.
Do not expose these methods to a candidate. The program cannot establish OS
identity, independent provenance, non-rollback, or the absence of old effects.
Protect the directory, ancestors, journals and runtime against substitution.
A store restore (even with a matching registration pin), missing state or
uncertain creation requires external reconciliation, never re-enrollment.

The records concern only review of a new isolated exercise. They are not a
business authorization, signer, NC05 input, or an independent role credential.
"""
import hashlib
import json
import os
import sqlite3
import time
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .personal_rt_custody import CustodyError, _safe_path
from .verify import (_MAX_T, _PROFILE, _SHA, _STAGES, _int_range, _matches,
                     _shape, reconcile_q04)


class AuthorityHold(RuntimeError):
    """Missing, stale, uncertain or unusable control state. Do not retry effects."""


def _require(condition):
    if not condition:
        raise AuthorityHold("authority HOLD")


def _wall_clock():
    return time.time_ns() // 1_000_000_000


def _read_clock(clock):
    try:
        now = clock()
    except Exception as exc:
        raise AuthorityHold("clock HOLD") from exc
    _require(_int_range(now, _MAX_T))
    return now


def _wire(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _registration(seed):
    """Commit to the exact review interval and issue a new, non-importable scope."""
    _require(_shape(seed, ("nonce", "release", "manifest", "issued", "ttl")))
    nonce, issued = seed["nonce"], seed["issued"]
    _require(all(_matches(_SHA, seed[key]) for key in ("nonce", "release", "manifest")))
    _require(_int_range(issued, _MAX_T) and _int_range(seed["ttl"], 86400))
    expires = issued + seed["ttl"]
    _require(expires <= _MAX_T)
    head = _sha(b"Q04.future.no-effect.v1:" + _wire(seed))
    facts = dict(project="future.lab." + nonce, task="future.task." + nonce,
                 attempt="future.attempt." + nonce, effect_scope="future.no-effect." + nonce,
                 epoch=1, release_sha256=seed["release"], manifest_sha256=seed["manifest"],
                 grant_id="future.grant." + nonce, authority_head=head,
                 revocation_head=_sha(b"unrevoked:" + head.encode("ascii")))
    enrollment = _record(facts, 0, issued)
    grant = _record(facts, 1, issued, expires=expires)
    return facts, expires, enrollment, grant


def _record(facts, index, at, **extra):
    stage, role = _STAGES[index]
    source = "future." + role + "." + facts["authority_head"]
    if stage == "authority.tip":
        source += "." + str(at) + "." + extra["decision"]
    return _wire(dict(facts, profile=_PROFILE, stage=stage, role=role,
                      source=source, at=at, **extra))


def _tip(facts, cut, decision):
    if decision == "REVOKED":
        # Local tombstone only; the last trusted cut is NOT a revocation time.
        return _wire(dict(decision=decision, authority_head=facts["authority_head"],
                          previous_trusted_cut=cut, revoked_at=None))
    return _record(facts, 5, cut, decision=decision)


def _binding(raw):
    record = json.loads(raw)
    fields = {k: record[k] for k in ("task", "attempt", "stage", "role", "source")}
    return dict(fields, kind="original", access="private", sha256=_sha(raw), size=len(raw))


# Exact bounded schema; neither schema migration nor missing-state creation on open.
_SCHEMA = (
    "CREATE TABLE authority (id INTEGER PRIMARY KEY CHECK(id=1), "
    "seed BLOB NOT NULL, enrollment BLOB NOT NULL, grant_raw BLOB NOT NULL, "
    "cut INTEGER NOT NULL, decision TEXT NOT NULL, tip BLOB NOT NULL)",
    "CREATE TRIGGER advance BEFORE UPDATE ON authority WHEN "
    "OLD.decision!='ACTIVE' OR NEW.cut<OLD.cut OR NEW.seed!=OLD.seed OR "
    "NEW.enrollment!=OLD.enrollment OR NEW.grant_raw!=OLD.grant_raw "
    "BEGIN SELECT RAISE(ABORT,'sealed authority'); END",
    "CREATE TRIGGER retain BEFORE DELETE ON authority "
    "BEGIN SELECT RAISE(ABORT,'sealed authority'); END",
)


@dataclass(frozen=True)
class FutureAuthority:
    """Trusted control process only; registration_sha256 belongs in separate custody."""

    _path: Path
    registration_sha256: str
    _clock: Callable[[], int]

    @classmethod
    def create(cls, path, *, release_sha256, manifest_sha256, ttl_seconds, clock=_wall_clock):
        """Exclusively provision registration + limited review grant in a single commit."""
        issued = _read_clock(clock)
        try:
            path = Path(path)
            seed = dict(nonce=os.urandom(32).hex(), release=release_sha256,
                        manifest=manifest_sha256, issued=issued, ttl=ttl_seconds)
            facts, _, enrollment, grant = _registration(seed)
            _safe_path(path, creating=True)
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except (OSError, CustodyError, ValueError, TypeError) as exc:
            raise AuthorityHold("provision HOLD") from exc
        instance = cls(path, _sha(enrollment), clock)
        with instance._tx() as db:
            for stmt in _SCHEMA:
                db.execute(stmt)
            tip = _tip(facts, issued, "ACTIVE")
            db.execute("INSERT INTO authority VALUES(1,?,?,?,?,?,?)",
                       (_wire(seed), enrollment, grant, issued, "ACTIVE", tip))
            instance._read(db)
        return instance

    @classmethod
    def open(cls, path, *, registration_sha256, clock=_wall_clock):
        """Reopen only a previously pinned store. Opening is not an active verdict."""
        _require(_matches(_SHA, registration_sha256))
        try:
            instance = cls(Path(path), registration_sha256, clock)
        except (TypeError, ValueError) as exc:
            raise AuthorityHold("path HOLD") from exc
        with instance._tx() as db:
            instance._read(db)
        return instance

    @contextmanager
    def _tx(self):
        try:
            _safe_path(self._path)
            uri = self._path.as_uri() + "?mode=rw"
            with closing(sqlite3.connect(uri, uri=True, timeout=2, isolation_level=None)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                _require(db.execute("PRAGMA journal_mode").fetchone() == ("delete",))
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
                yield db
                db.execute("COMMIT")
        except (sqlite3.Error, OSError, CustodyError, TypeError, ValueError,
                RecursionError, OverflowError) as exc:
            raise AuthorityHold("storage HOLD") from exc

    def _read(self, db):
        schema = db.execute("SELECT sql FROM sqlite_master ORDER BY rowid LIMIT 4")
        _require(tuple(row[0] for row in schema) == _SCHEMA)
        rows = db.execute("SELECT * FROM authority LIMIT 2").fetchall()
        _require(len(rows) == 1)
        key, raw, enrollment, grant, cut, decision, tip = rows[0]
        _require(key == 1 and type(raw) is bytes and len(raw) <= 1024)
        seed = json.loads(raw)
        facts, expires, expected_enrollment, expected_grant = _registration(seed)
        _require(raw == _wire(seed) and enrollment == expected_enrollment
                 and grant == expected_grant and _sha(enrollment) == self.registration_sha256)
        _require(_int_range(cut, _MAX_T) and cut >= seed["issued"])
        _require(decision == "REVOKED" or decision == ("EXPIRED" if cut >= expires else "ACTIVE"))
        _require(tip == _tip(facts, cut, decision))
        return facts, expires, cut, decision, (enrollment, grant, tip)

    def _advance(self, db, revoke=False):
        facts, expires, floor, decision, _ = self._read(db)
        _require(decision == "ACTIVE")
        if revoke:
            # Denial must still commit if the clock is down or has regressed.
            cut, decision = floor, "REVOKED"
        else:
            cut = _read_clock(self._clock)
            _require(cut >= floor)
            decision = "EXPIRED" if cut >= expires else "ACTIVE"
        tip = _tip(facts, cut, decision)
        db.execute("UPDATE authority SET cut=?, decision=?, tip=? WHERE id=1",
                   (cut, decision, tip))
        _, _, persisted, status, records = self._read(db)
        _require((persisted, status) == (cut, decision))
        if status != "ACTIVE":
            return None  # commit expiry before reporting HOLD, even across restart
        pins = tuple(_binding(raw) for raw in records)
        return dict(facts=facts, cutoff=cut, bindings=pins,
                    originals=tuple((pin.copy(), raw) for pin, raw in zip(pins, records)))

    def revoke(self):
        """Serialized irreversible denial in the intact store; no timestamp claim."""
        with self._tx() as db:
            self._advance(db, revoke=True)

    def snapshot(self):
        """Private point-in-time export for capture, never proof of future freshness."""
        with self._tx() as db:
            state = self._advance(db)
        _require(state is not None)
        return state

    def review(self, *, pins=(), originals=()):
        """Re-read live authority; external trusted host supplies E/K/W separately.

        Serialize the current cut and reconciliation with revoke. The returned
        R53 verdict only describes the read cut, never permission to act.
        """
        try:
            with self._tx() as db:
                state = self._advance(db)
                if (state is not None and type(pins) in (list, tuple)
                        and type(originals) in (list, tuple) and len(pins) == len(originals) == 3):
                    left, right = state["bindings"], state["originals"]
                    return reconcile_q04(
                        expected=dict(state["facts"], bindings=(*left[:2], *pins, left[2])),
                        originals=(*right[:2], *originals, right[2]), cutoff=state["cutoff"])
        except AuthorityHold:
            pass
        # Same conservative R53 denial, including every non-authorization flag.
        return reconcile_q04(expected=None, originals=(), cutoff=None)
