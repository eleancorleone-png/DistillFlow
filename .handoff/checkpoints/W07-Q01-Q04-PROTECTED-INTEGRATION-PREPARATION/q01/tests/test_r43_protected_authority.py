"""Offline authority adapter tests: no host roles, genuine keys or model dispatch."""
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from distillflow._ollama import InferenceError, digest, wire
from distillflow.r43_external_q01 import RoleVerifier, _confirm, _parse
from distillflow.r43_protected_authority import ProtectedAuthority

D = "a" * 64
H = "b" * 64
E = "c" * 32
PREP = dict(scope_sha256=H, manifest=H, event=E, campaign=H,
            endpoint=dict(model="test:fixture", artifact=H, port=12345), plan_sha256=H)
ATTEMPT = dict(event=E, attempt_id="fixture", request_sha256=H,
               request_bytes=27, binding_sha256=H)

class ProtectedRoleTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name) / "role.sqlite"
        self.time = 1000
        self.signatures = []
        self.gate = self.reopen()
        self.gate.provision_empty()
        self.verify = object.__new__(RoleVerifier)
        self.verify.deployment_sha256 = D

    def signing_fixture(self, raw):
        self.signatures.append(raw)
        return b"offline-test-only"

    def reopen(self, *, signer=None):
        return ProtectedAuthority(self.path, D, signer or self.signing_fixture,
                                  clock=lambda: self.time)

    def call(self, op, facts, gate=None):
        gate = gate or self.gate
        def verify(_self, envelope):
            self.assertEqual(envelope.signature, b"offline-test-only")
            return _parse(envelope.raw)
        with patch.object(RoleVerifier, "verify", verify), patch(
            "distillflow.r43_external_q01._now", lambda: self.time
        ):
            return _confirm(self.verify, gate, op, facts)

    def enroll(self, op, facts):
        self.gate.enroll(op, facts, expires_ms=2000)

    def prepare(self):
        self.enroll("PREPARE", PREP)
        return self.call("PREPARE", PREP)

    def send_facts(self):
        proof = self.prepare()
        return dict(ATTEMPT, ready_sha256=H, prepare_sha256=digest(proof.raw),
                    prepared_at_ms=self.time)

    def test_end_to_end_r43_callback_and_readback_read_only(self):
        send = self.send_facts()
        self.enroll("SEND", send)
        self.call("SEND", send)
        custody = dict(ATTEMPT, custody_sha256=H)
        self.enroll("READBACK", custody)
        previous = self.path.read_bytes()
        self.call("READBACK", custody, self.reopen())
        self.call("READBACK", custody, self.reopen())
        self.assertEqual(self.path.read_bytes(), previous)
        self.assertEqual(len(self.signatures), 4)

    def test_unregistered_or_changed_facts_never_sign(self):
        self.enroll("PREPARE", PREP)
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("PREPARE", dict(PREP, plan_sha256=D))
        with self.assertRaises(ValueError):
            self.enroll("SEND", dict(ATTEMPT, ready_sha256=H, prepare_sha256=H,
                                     prepared_at_ms=self.time))
        self.assertEqual(self.signatures, [])

    def test_expired_and_rollback_clock_fail_closed(self):
        self.enroll("PREPARE", PREP)
        self.time = 999
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("PREPARE", PREP, self.reopen())
        self.time = 2000
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("PREPARE", PREP, self.reopen())
        self.assertEqual(self.signatures, [])

    def test_revoke_survives_reopen_and_never_resends(self):
        send = self.send_facts()
        self.enroll("SEND", send)
        self.gate.revoke()
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("SEND", send, self.reopen())
        self.assertEqual(len(self.signatures), 1)
        with self.assertRaises(FileExistsError):
            self.reopen().provision_empty()

    def test_revoke_commits_when_clock_regresses(self):
        send = self.send_facts()
        self.enroll("SEND", send)
        self.time = 999
        self.gate.revoke()
        self.time = 1000
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("SEND", send, self.reopen())
        self.assertEqual(len(self.signatures), 1)

    def test_clock_exception_refuses_send_but_not_revocation(self):
        send = self.send_facts()
        self.enroll("SEND", send)
        def unavailable():
            raise RuntimeError("test clock outage")
        gate = ProtectedAuthority(self.path, D, self.signing_fixture, clock=unavailable)
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("SEND", send, gate)
        gate.revoke()
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("SEND", send, self.reopen())
        self.assertEqual(len(self.signatures), 1)

    def test_prepare_hash_and_attempt_are_bound(self):
        send = self.send_facts()
        with self.assertRaisesRegex(ValueError, "PREPARE_PIN"):
            self.enroll("SEND", dict(send, prepare_sha256=D))
        self.enroll("SEND", send)
        self.call("SEND", send)
        with self.assertRaisesRegex(ValueError, "OCCURRENCE"):
            self.enroll("READBACK", dict(ATTEMPT, custody_sha256=H, attempt_id="other"))

    def test_lost_signing_result_does_not_restore_opportunity(self):
        send = self.send_facts()
        self.enroll("SEND", send)
        def broken(_):
            raise OSError("offline signer")
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("SEND", send, self.reopen(signer=broken))
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("SEND", send, self.reopen())
        with self.assertRaisesRegex(ValueError, "NO_PRIOR_DECISION"):
            self.enroll("READBACK", dict(ATTEMPT, custody_sha256=H))

    def test_concurrent_reservation_issues_only_once(self):
        send = self.send_facts()
        self.enroll("SEND", send)
        raw = wire(dict(profile="Q01-EXTERNAL-CHALLENGE/1", operation="SEND", nonce=D,
                        facts=send, deployment=D))
        def once(_):
            try:
                self.reopen()(raw)
                return 1
            except (ValueError, sqlite3.Error):
                return 0
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sum(pool.map(once, range(8))), 1)

    def test_missing_state_is_not_reinitialized(self):
        self.path.unlink()
        with self.assertRaisesRegex(InferenceError, "AUTHORITY_UNAVAILABLE"):
            self.call("PREPARE", PREP)
        self.assertFalse(self.path.exists())

if __name__ == "__main__":
    unittest.main()
