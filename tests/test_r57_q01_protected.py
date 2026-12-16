"""Actual protected SDK entry, native-only file identity and signatures isolated.
No listener, socket, model dispatch, or real role material.
"""
from contextlib import contextmanager
from dataclasses import astuple, replace
from pathlib import Path
import tempfile
from time import monotonic, time_ns
import unittest
from unittest.mock import patch
from weakref import WeakSet

from distillflow import r42_local_q01 as local
from distillflow import r43_external_q01 as external
from distillflow._ollama import InferenceError, digest, wire
from distillflow.cross_turn import LocalTurnAuthority
from distillflow.file_personal import FileInstallation
from distillflow.local_inference import InferenceApproval, LocalInference, _save
from distillflow.r43_protected_authority import ProtectedAuthority
from distillflow.r57_q01_protected import receive_protected
from distillflow.turn_reuse import Scope

D, H, EVENT = "d"*64, "e"*64, "c"*32
MODEL, ATTEMPT = "public-fixture:1b", "r33-" + "f"*32
RAW = wire(dict(model=MODEL, done=True, done_reason="stop", response="fixture",
                prompt_eval_count=10, eval_count=3))
AUTH_SIG = b"fixture-authority-only"
OBS_SIG = b"fixture-observer-only"


class ProtectedSDK(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        scratch = Path(td.name)
        self.path = scratch / "local.sqlite3"
        self.path.touch()
        self.installation = FileInstallation("fixture.db", "op", "project", "a"*32, "store")
        self.scope = Scope(self.installation.project, "review", "ollama:"+MODEL, "epoch")
        self.auth = LocalTurnAuthority()
        self.auth.set_current(self.scope, H, read=("public.py",), public_send=("public.py",))
        self.provider = self.make_provider()
        self.payload = wire(dict(model=MODEL, prompt="fixture" + local._MARK + EVENT, stream=False))
        self.approval = InferenceApproval(ATTEMPT, self.payload)
        self.provider._pending.add(self.approval)
        self.binding = local.Binding(EVENT, ATTEMPT, digest(self.payload), len(self.payload),
                                     H, 7, digest(wire(astuple(self.scope))), H,
                                     ("public.py",), ("public.py",), MODEL, H, 12345, H)
        with self.provider._db(write=True, init=True) as db:
            db.execute("CREATE TABLE project(scope TEXT PRIMARY KEY)")
            db.execute("INSERT INTO project VALUES(?)", (self.provider._scope,))
            db.execute("CREATE TABLE attempts(id TEXT PRIMARY KEY, body BLOB NOT NULL, checksum TEXT NOT NULL)")
            _save(db, dict(attempt_id=ATTEMPT, project_sha256=self.provider._scope, status="APPROVED",
                           synthetic=False, model=MODEL, port=12345, artifact_sha256=H, timeout=5,
                           generate_requests=0, manifest_sha256=H, context_bytes=7, selection_sha256=H,
                           request_sha256=digest(self.payload), request_bytes=len(self.payload), timing={}),
                  new=True)

        self.effects, self.received = [], []
        self.gate = ProtectedAuthority(scratch/"authority.sqlite", D, lambda _: AUTH_SIG,
                                       effect_writer=self.write_fixture, lease_ms=10000)
        self.gate.provision_empty()
        self.verifier = object.__new__(external.RoleVerifier)
        self.verifier.deployment_sha256 = D

        @contextmanager
        def held(path, provider=None, pin=None, *, write=False):
            self.assertEqual(path, self.path)
            self.assertEqual(pin, H)
            yield H

        def verify(_receiver, signed, *, observer=False):
            self.assertEqual(signed.signature, OBS_SIG if observer else AUTH_SIG)
            return external._parse(signed.raw)

        patches = [
            patch.object(local, "_held_campaign", held),
            patch.object(external.RoleVerifier, "verify", verify),
            patch("distillflow._ollama.qualify", side_effect=AssertionError("legacy metadata call")),
            patch("distillflow._ollama.generate", side_effect=AssertionError("legacy generate")),
            patch("socket.socket", side_effect=AssertionError("socket use")),
        ]
        self.forbidden = [p.start() for p in patches[2:]]
        for p in patches[:2]:
            p.start()
        for p in patches:
            self.addCleanup(p.stop)

        start = time_ns()//1000000
        facts = dict(scope_sha256=self.binding.scope_sha256, manifest=H, event=EVENT, campaign=H,
                     endpoint=dict(model=MODEL, artifact=H, port=12345), plan_sha256=H)
        self.gate.enroll("PREPARE", facts, expires_ms=start+30000)
        prepare = external._confirm(self.verifier, self.gate, "PREPARE", facts)
        now = time_ns()//1000000
        self.prepared = external.PreparedExternal(local.Prepared(self.binding, self.approval), prepare, now)
        ready = dict(external._event_facts(self.binding, self.verifier), issued_ms=now, expires_ms=now+20000)
        self.ready = external.Signed(wire(ready), OBS_SIG)
        self.gate.enroll("SEND", external._send_facts(self.binding, self.ready, prepare, now),
                         expires_ms=now+30000)

    def make_provider(self):
        # Replace only the Windows path/SID setup; the real SQLite ledger, scope
        # checks and dispatch logic run unmodified.
        provider = object.__new__(LocalInference)
        provider._uri = self.path.as_uri()
        provider._scope = H
        provider._installation = self.installation
        provider._pending = WeakSet()
        return provider

    def write_fixture(self, body, expires, deadline):
        self.assertGreater(expires, time_ns()//1000000)
        self.assertGreater(deadline, monotonic())
        self.effects.append(body)
        return RAW

    def relay(self, binding, proof, payload, deadline):
        self.received.append((binding.attempt_id, payload))
        return receive_protected(binding, proof, payload, deadline,
                                 verifier=self.verifier, gate=self.gate)

    def go(self, relay=True, *, ready=True):
        return external.dispatch_external_protected(
            self.provider, self.prepared, verifier=self.verifier, exchange=self.gate,
            transport=self.relay if relay is True else relay,
            ready=self.ready if ready is True else ready, authority=self.auth, scope=self.scope,
            campaign_path=self.path, expected_request_sha256=digest(self.payload))

    def test_success_actual_sdk_to_authority_effect_and_logical_result(self):
        row, proof = self.go()
        self.assertEqual(row["receipt"]["status"], "COMPLETE")
        self.assertEqual(row["receipt"]["usage"]["total"], 13)
        self.assertEqual(row["receipt"]["result_sha256"], digest(RAW))
        self.assertEqual(self.effects, [self.payload])
        self.assertEqual(self.received, [(ATTEMPT, self.payload)])
        self.assertIsNotNone(proof)
        for mock in self.forbidden:
            mock.assert_not_called()
        with self.assertRaisesRegex(InferenceError, "Q01_ATTEMPT"):
            self.go()
        self.assertEqual(self.effects, [self.payload])

    def test_missing_transport_fails_before_approval_consumption(self):
        with self.assertRaisesRegex(InferenceError, "Q01_PROTECTED_BACKEND_REQUIRED"):
            self.go(None)
        self.assertEqual(self.provider.reconcile(ATTEMPT)["status"], "APPROVED")
        self.assertEqual((self.effects, self.received), ([], []))

    def test_revoke_after_send_lease_before_receive_denies_effect(self):
        def revoked(*args):
            self.gate.revoke()
            return self.relay(*args)
        row, _ = self.go(revoked)
        self.assertEqual(row["receipt"]["status"], "UNKNOWN")
        self.assertEqual(self.effects, [])

    def test_context_and_ready_mismatch_never_use_egress(self):
        ready = external.Signed(self.ready.raw.replace(EVENT.encode(), ("b"*32).encode()), OBS_SIG)
        row, _ = self.go(ready=ready)
        self.assertEqual(row["receipt"]["status"], "UNKNOWN")
        self.assertEqual((self.effects, self.received), ([], []))

    def test_same_length_body_mutation_and_same_body_wrong_attempt_denied(self):
        def tamper(binding, proof, payload, deadline):
            with self.assertRaisesRegex(InferenceError, "Q01_PROTECTED_PAYLOAD"):
                self.relay(binding, proof, b"!" + payload[1:], deadline)
            return self.relay(replace(binding, attempt_id="r33-"+"b"*32), proof, payload, deadline)
        row, _ = self.go(tamper)
        self.assertEqual(row["receipt"]["status"], "UNKNOWN")
        self.assertEqual(self.effects, [])

    def test_deadline_elapses_after_durable_reservation_and_never_writes(self):
        from contextlib import closing
        import sqlite3

        def relay(binding, proof, payload, deadline):
            with patch("distillflow.r43_protected_authority.monotonic",
                       side_effect=[deadline - 1, deadline + 1]):
                return self.relay(binding, proof, payload, deadline)

        row, _ = self.go(relay)
        self.assertEqual(row["receipt"]["status"], "UNKNOWN")
        self.assertEqual(self.effects, [])
        with closing(sqlite3.connect(self.gate._path)) as db:
            self.assertEqual(db.execute("SELECT attempt_id FROM emission").fetchall(), [(ATTEMPT,)])
        with self.assertRaisesRegex(InferenceError, "Q01_ATTEMPT"):
            self.go()
        self.assertEqual(self.effects, [])

    def test_lost_response_retains_unknown_and_reentry_does_not_dispatch(self):
        def lose(*args):
            with self.assertRaisesRegex(InferenceError, "Q01_ATTEMPT"):
                self.go()
            self.relay(*args)
            raise TimeoutError("fixture: lost result after write")
        row, proof = self.go(lose)
        self.assertEqual(row["receipt"]["status"], "UNKNOWN")
        self.assertIsNone(row["receipt"]["generate_requests"])
        self.provider = self.make_provider()
        before = self.path.read_bytes()
        held = external.reconcile_external(
            self.provider, self.binding, authority=self.auth, scope=self.scope,
            campaign_path=self.path, verifier=self.verifier, exchange=self.gate,
            send_proof=proof, custody=None, expected_custody_sha256=None)
        self.assertEqual(held["status"], "HOLD")
        self.assertEqual(self.path.read_bytes(), before)
        with self.assertRaisesRegex(InferenceError, "Q01_ATTEMPT"):
            self.go()
        self.assertEqual(self.effects, [self.payload])

if __name__ == "__main__":
    unittest.main()
