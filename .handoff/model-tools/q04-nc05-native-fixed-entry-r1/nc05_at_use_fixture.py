"""Single-process, in-memory NC05 at-use fixture, NOT a native provider.

Reuse the #17 ledger's exact phase row, binding, and consumption digest.
An in-process lock covers each revocation and the entire consume-to-fixed-
effect interval (including the two SQLite commits). An effect is only a
single integer increment in this fixture; no callback, path, OS effect,
process, grant, or real authority exists. Each instance is a disposable
synthetic model. Recreating it does not replay or recover a real attempt.

A real authority provider must enforce revocation at actual effect under
one authoritative fence including an independent current clock, a durable
replay-proof admission/ledger and verified original observer. The in-memory
control here has no restart, rollback, or cross-process qualification.
"""
from enum import Enum, auto
from hashlib import sha256
import sqlite3
from threading import Lock

import nc05_consume as ledger

ORIGINAL = b"fixed synthetic unsigned NC05 at-use fixture"
NOW = 12
OPENS = 10
EXPIRES = 20
GEN = 4


class Fault(Enum):
    NONE = auto()
    AFTER_PENDING = auto()
    AFTER_CONSUME = auto()
    AFTER_EFFECT_BEFORE_ACK = auto()


def _pins():
    def fixture_pin(number):
        return sha256(("NC05_AT_USE_FIXTURE:" + str(number)).encode("ascii")).digest()

    return ledger.Pins(1, bytes.fromhex(ledger.PROFILE), bytes.fromhex(ledger.SCHEDULE),
                       *(fixture_pin(i) for i in range(11)), sha256(ORIGINAL).digest(),
                       GEN, OPENS, EXPIRES)


def _state(status, ack=None):
    return {"state": status, "synthetic_ack_sha256": ack,
            "disposition": "HOLD_NO_EFFECT", "authority": False,
            "dispatch": False, "retry": False, "qualified": False, "native_effects": 0}


class AtUseFixture:
    def __init__(self):
        self._lock = Lock()
        self._pins = _pins()
        self._binding = ledger._binding(self._pins)
        self._memory = sqlite3.connect(":memory:", isolation_level=None, check_same_thread=False)
        self._memory.execute("PRAGMA trusted_schema=OFF")
        self._memory.execute("PRAGMA temp_store=MEMORY")
        self._memory.execute(ledger.DDL)
        self._memory.execute("INSERT INTO nc05 VALUES(1,?, ?,0,'READY',NULL,NULL)",
                             (self._binding, GEN))
        self._outcome = None
        self._ack = None
        self._count = 0
        self._controller_hold = False

    def close(self):
        with self._lock:
            self._memory.close()

    def _phase(self):
        return ledger._read(self._memory, self._pins, self._binding)

    def _uncertain(self):
        self._controller_hold = True
        self._outcome = "HOLD_UNKNOWN"
        if self._memory.in_transaction:
            try:
                self._memory.execute("ROLLBACK")
            except sqlite3.Error:
                pass  # Already held permanently for this fixture.
        return _state("HOLD_UNKNOWN")

    def attempt(self, original, tick=NOW, use_tick=NOW, fault=Fault.NONE):
        with self._lock:
            if self._controller_hold:
                return _state("HOLD_UNKNOWN")
            if type(original) is not bytes or original != ORIGINAL or type(fault) is not Fault:
                return _state("HOLD_INPUT")
            try:
                phase, revoked = self._phase()
                if revoked:
                    return _state("HOLD_REVOKED")
                if phase != "READY":
                    return _state("HOLD_ALREADY_FENCED")

                db = self._memory
                db.execute("BEGIN IMMEDIATE")
                db.execute("UPDATE nc05 SET phase='PENDING'")
                db.execute("COMMIT")
                if fault is Fault.AFTER_PENDING:
                    return self._uncertain()
                if not ledger._number(tick) or not OPENS <= tick < EXPIRES:
                    self._outcome = "HOLD_CONSUME_WINDOW"
                    return _state(self._outcome)

                consumed = ledger._receipt(self._binding, tick)
                db.execute("BEGIN IMMEDIATE")
                db.execute("UPDATE nc05 SET phase='CONSUMED',tick=?,receipt=?", (tick, consumed))
                db.execute("COMMIT")
                if fault is Fault.AFTER_CONSUME:
                    return self._uncertain()
                # Read consume and revocation at actual use while revoke()
                # is still excluded by the same controller, not a bearer token.
                if self._phase() != ("CONSUMED", 0):
                    return self._uncertain()
                if not ledger._number(use_tick) or not tick <= use_tick < EXPIRES:
                    self._outcome = "HOLD_EFFECT_WINDOW"
                    return _state(self._outcome)
                if self._count != 0:
                    return self._uncertain()

                # The only fixed synthetic action; cannot invoke any target.
                self._count += 1
                if fault is Fault.AFTER_EFFECT_BEFORE_ACK:
                    return self._uncertain()
                self._ack = sha256(b"NC05.synthetic.ack.v1" + consumed +
                                   use_tick.to_bytes(8, "big")).hexdigest()
                self._outcome = "HOLD_SYNTHETIC_ACK_ONLY"
                return _state(self._outcome, self._ack)
            except (ValueError, sqlite3.Error):
                return self._uncertain()

    def revoke(self):
        with self._lock:
            try:
                phase, revoked = self._phase()
                if revoked:
                    return _state("HOLD_REVOKED")
                self._memory.execute("BEGIN IMMEDIATE")
                self._memory.execute("UPDATE nc05 SET generation=generation+1,revoked=1")
                self._memory.execute("COMMIT")
                return _state("HOLD_REVOKED_" + phase)
            except (ValueError, sqlite3.Error):
                return self._uncertain()

    def reconcile(self):
        """Read only: no reissue, mutation, historical completion or action."""
        with self._lock:
            try:
                phase, revoked = self._phase()
            except (ValueError, sqlite3.Error):
                return _state("HOLD_UNKNOWN")
            visible_ack = self._ack if self._outcome == "HOLD_SYNTHETIC_ACK_ONLY" else None
            return {**_state(self._outcome or "HOLD_" + phase, visible_ack),
                    "ledger_phase": phase, "revoked": bool(revoked)}

    def fixture_only_count(self):
        """Counter observed by the isolated test, not an authority receipt."""
        with self._lock:
            return self._count
