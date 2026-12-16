"""Synthetic egress seam only; never opens a socket, uses a key or dispatches."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
import tempfile
from threading import Event
import unittest

from distillflow._ollama import digest, wire
from distillflow.r43_external_q01 import Signed
from distillflow.r43_protected_authority import ProtectedAuthority

D, H = "a" * 64, "b" * 64
P = b'{"fixture":"exact request"}'
A = dict(event="c" * 32, attempt_id="fixture-1", request_sha256=digest(P),
         request_bytes=len(P), binding_sha256=H)
PREP = dict(scope_sha256=H, manifest=H, event=A["event"], campaign=H,
            endpoint=dict(model="test:fixture", artifact=H, port=12345), plan_sha256=H)


def challenge(op, facts):
    return wire(dict(profile="Q01-EXTERNAL-CHALLENGE/1", deployment=D,
                     nonce=H, operation=op, facts=facts))


class ProtectedEffectTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "authority.sqlite"
        self.now = 1000
        self.writes = []
        self.gate = self.gate_factory()
        self.gate.provision_empty()
        self.gate.enroll("PREPARE", PREP, expires_ms=2000)
        prepared = self.gate(challenge("PREPARE", PREP))
        self.ready = Signed(wire(dict(A, profile="Q01-EXTERNAL-RECEIVER-READY/1",
                                     deployment=D, issued_ms=1000, expires_ms=1300)), b"fixture")
        send = dict(A, ready_sha256=digest(self.ready.raw), prepare_sha256=digest(prepared.raw),
                    prepared_at_ms=1000)
        self.gate.enroll("SEND", send, expires_ms=2000)
        self.decision = self.gate(challenge("SEND", send))

    def gate_factory(self, *, writer=None, cls=ProtectedAuthority):
        return cls(self.path, D, lambda _: b"fixture", clock=lambda: self.now,
                   effect_writer=self._write if writer is None else writer)

    def _write(self, body, expiry):
        self.writes.append((body, expiry))
        return "fake write completed"

    def emit(self, *, gate=None, decision=None, ready=None, body=P):
        return (gate or self.gate).emit_once(decision=self.decision if decision is None else decision,
                                            ready=self.ready if ready is None else ready, body=body)

    def test_valid_calls_fixed_writer_once_and_durable_duplicate_fails(self):
        self.assertEqual(self.emit(), "fake write completed")
        with self.assertRaisesRegex(ValueError, "ALREADY_RESERVED"):
            self.emit(gate=self.gate_factory())
        self.assertEqual(self.writes, [(P, 1300)])

    def test_same_length_wrong_body_missing_or_wrong_ready_do_not_write(self):
        with self.assertRaisesRegex(ValueError, "EFFECT_BYTES"):
            self.emit(body=b"!" + P[1:])
        with self.assertRaisesRegex(ValueError, "EFFECT_INPUT"):
            self.emit(ready=False)
        with self.assertRaisesRegex(ValueError, "EFFECT_BYTES"):
            self.emit(ready=Signed(self.ready.raw.replace(b"fixture-1", b"fixture-2"), b"fixture"))
        self.assertEqual(self.writes, [])
        self.assertEqual(self.emit(), "fake write completed")

    def test_same_body_different_decision_or_attempt_never_calls_writer(self):
        with self.assertRaisesRegex(ValueError, "NOT_CURRENT"):
            self.emit(decision=Signed(self.decision.raw.replace(b"1000", b"1001", 1), b"fixture"))
        with self.assertRaisesRegex(ValueError, "RECEIVER_READY"):
            self.emit(decision=Signed(self.decision.raw.replace(b"fixture-1", b"fixture-2", 1),
                                      b"fixture"))
        self.assertEqual(self.writes, [])

    def test_revoke_after_issued_lease_still_denies_effect(self):
        self.gate_factory().revoke()
        with self.assertRaisesRegex(ValueError, "NOT_CURRENT"):
            self.emit()
        self.assertEqual(self.writes, [])

    def test_ready_expiry_is_joint_deadline(self):
        self.now = 1300
        with self.assertRaisesRegex(ValueError, "NOT_CURRENT"):
            self.emit()
        self.assertEqual(self.writes, [])

    def test_revoke_between_reservation_and_second_lock_denies_effect(self):
        revoke = self.gate_factory().revoke
        class RevokeBetween(ProtectedAuthority):
            count = 0
            @contextmanager
            def _open(self, **kwargs):
                self.count += 1
                if self.count == 2:
                    revoke()
                with super()._open(**kwargs) as db:
                    yield db
        with self.assertRaisesRegex(ValueError, "NOT_CURRENT"):
            self.emit(gate=self.gate_factory(cls=RevokeBetween))
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT attempt_id FROM emission").fetchall(),
                             [(A["attempt_id"],)])
        self.assertEqual(self.writes, [])

    def test_transport_uncertainty_cannot_retry_on_reopen(self):
        def uncertain(body, expiry):
            self._write(body, expiry)
            raise OSError("fixture: ambiguous write")
        with self.assertRaisesRegex(ValueError, "EFFECT_UNCERTAIN"):
            self.emit(gate=self.gate_factory(writer=uncertain))
        with self.assertRaisesRegex(ValueError, "ALREADY_RESERVED"):
            self.emit(gate=self.gate_factory())
        self.assertEqual(self.writes, [(P, 1300)])

    def test_commit_order_serializes_revoke_against_active_writer(self):
        entered, released, requesting, revoked = (Event() for _ in range(4))
        def bounded_write(body, expiry):
            entered.set()
            if not released.wait(timeout=1):
                raise RuntimeError("fixture gate")
            self.assertFalse(revoked.is_set())  # revoke cannot commit through the write lock
            return self._write(body, expiry)
        def revoke():
            requesting.set()
            self.gate_factory().revoke()
            revoked.set()
        with ThreadPoolExecutor(2) as pool:
            effect = pool.submit(self.emit, gate=self.gate_factory(writer=bounded_write))
            try:
                self.assertTrue(entered.wait(timeout=1))
                revocation = pool.submit(revoke)
                self.assertTrue(requesting.wait(timeout=1))
                self.assertFalse(revoked.is_set())
            finally:
                released.set()
            self.assertEqual(effect.result(timeout=2), "fake write completed")
            revocation.result(timeout=2)
            self.assertTrue(revoked.is_set())

    def test_old_schema_refuses_without_migration(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DROP TABLE emission")
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "STORAGE_UNAVAILABLE"):
            self.emit()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(self.writes, [])

if __name__ == "__main__":
    unittest.main()
