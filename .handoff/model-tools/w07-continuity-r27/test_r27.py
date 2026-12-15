"""Windows isolated synthetic checks. Run with python -I -S -B from the checkout."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import FrozenInstanceError, replace
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SHARED = HERE.parent / "w07-shared-r26"
REFERENCE = HERE.parents[2] / "_r26_file_reference"
PINS = {
    SHARED / "state_continuity_r26.py": "1f03d69bf9a294ef625f1c1374ba976f29c32984d031e5958967618d338463cd",
    SHARED / "test_state_continuity_r26.py": "5b236a221d900f9ad9c9b3985cd921b008daa8879d6a6af302c1d06ca59385ed",
    REFERENCE / "file_commission_r26.py": "8aa1562db7e7b6120b71ffc549461ecdfb3cb344e3f753e038c780e14682439a",
    REFERENCE / "test_file_commission_r26.py": "af5de8d59a1ea25ba0b0987e1121ac7f5966a2f9c807978fc1d2bbf205d95a2a",
}


def check_sources():
    for path, digest in PINS.items():
        if sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest:
            raise RuntimeError("R26 digest mismatch " + path.name)


if __name__ != "__main__" or sys.platform != "win32" or sys.flags.optimize or not (
        sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
    raise SystemExit("Run as an isolated Windows script with -I -S -B")

check_sources()
tempfile.tempdir = str(HERE)
sys.path[:0] = [str(HERE), str(SHARED), str(REFERENCE)]
import state_continuity_r26 as old
from test_state_continuity_r26 import Witness
import channel_r27 as ch
import witness_r27 as service
import file_entry_r27 as gate
import file_model_r27 as model
from file_model_r27 import Application, Peer, pin
from tls_model_r27 import Endpoint, Session, SSL_MODEL, loan, policy

assert Path(model.file.__file__).resolve() == REFERENCE / "file_commission_r26.py"
assert Path(old.__file__).resolve() == SHARED / "state_continuity_r26.py"
OBSERVED = {}


def slot(p):
    # Independent fixture issuer. No issuance code is installed at either endpoint.
    return sha256(old._TAG + b"slot" + bytes([old._LANES["FILE"]]) + p.project + p.ticket).digest()


def provision(path, p):
    with closing(sqlite3.connect(path)) as db:
        db.executescript(service.SCHEMA)
        db.execute("INSERT INTO installation VALUES(1,?,?,?,?,?)",
                   (p.domain, p.store_id, p.public_key, p.server_der_sha256, p.client_der_sha256))
        db.commit()


def issue(path, p):
    with closing(sqlite3.connect(path)) as db:
        db.execute("INSERT INTO tickets VALUES(?,?,?,'NEW',NULL)", (slot(p), p.binding, p.floor))
        db.commit()


def crash_child():
    # Parent retains the only private signing handle and live register.
    app = Application(sys.argv[2], bytes.fromhex(sys.argv[3]))
    p, endpoint = policy(app.cfg), Endpoint()

    def write(data):
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()

    endpoint.sendall = write
    endpoint.recv = sys.stdin.buffer.read

    def interrupt(*args, **kwargs):
        os._exit(73)  # R26 has verified R, but the delivery gate has not read.

    model.file.deliver_ordered_once = interrupt
    gate.commission_once(app.original.open("rb", buffering=0), Peer(), config=app.cfg,
                         profile=p, live=loan(p, ch.COMMISSION, endpoint), **app.inputs)
    raise AssertionError("did not interrupt")


class Cases(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.signer = Witness()  # reuse only the R26 synthetic CNG signer
        self.addCleanup(self.signer.temp.cleanup)
        self.app = Application(self.root / "application", self.signer.key)
        self.app.initialize()
        self.p = policy(self.app.cfg)
        self.path = self.root / "outside.db"
        provision(self.path, self.p)
        self.before = self.app.snapshot()

    def phase(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT phase FROM tickets WHERE slot=?", (slot(self.p),)).fetchone()[0]

    def session(self, operations=ch.COMMISSION, p=None):
        return Session(p or self.p, self.path, self.signer.sign, operations)

    def invoke(self, live=None, *, app=None, reads=0, success=False, **changes):
        app = app or self.app
        prior, count = app.snapshot(), app.reads
        opts = dict(app.inputs, config=app.cfg, profile=self.p, live=live)
        opts.update(changes)
        stream, peer = app.original.open("rb", buffering=0), Peer()
        duplicate = os.dup(stream.fileno())
        try:
            if success:
                result = gate.commission_once(stream, peer, **opts)
                self.assertEqual(result["lane"], "Q03_FILE")
            else:
                with self.assertRaisesRegex(gate.Hold, "^R27_HOLD_UNKNOWN_NO_RETRY$"):
                    gate.commission_once(stream, peer, **opts)
                result = None
            self.assertTrue(stream.closed and peer.closed)
            if type(live) is ch.LiveAuthority and type(live.channel) is Endpoint:
                self.assertTrue(live.channel.closed)
            self.assertEqual(app.reads - count, reads)
            self.assertEqual(os.lseek(duplicate, 0, os.SEEK_CUR), reads * len(model.ORIGINAL))
            if not reads:
                self.assertEqual(app.snapshot(), prior)
            return result
        finally:
            os.close(duplicate)
            stream.close()

    def pass_once(self, app=None):
        app = app or self.app
        p = policy(app.cfg)
        with self.session(p=p) as s:
            result = self.invoke(s.live, app=app, profile=p, reads=1, success=True)
        self.assertIsNone(s.error)
        self.assertEqual(s.ops, b"RCI")
        return result

    def denied(self, p=None, **changes):
        with self.session(p=p) as s:
            self.invoke(s.live, profile=p or self.p, **changes)
        self.assertEqual(s.ops, b"R")
        self.assertIsInstance(s.error, ValueError)
        self.assertEqual(s.server.sent, [])

    def inspect(self, frame, expected):
        with self.session(ch.INSPECT) as s:
            result = gate.reconcile(self.app.cfg, self.app.inputs["ref"].original, frame,
                                    profile=self.p, live=s.live)
            self.assertTrue(s.client.closed)
        self.assertEqual(result, expected)
        self.assertIn(s.ops, (b"", b"I"))
        return s.ops

    def test_no_source_or_injected_transport(self):
        issue(self.path, self.p)
        with patch.object(model.file, "commission_once", side_effect=AssertionError) as call:
            self.invoke(config=None, profile=None)
            self.invoke()
            self.invoke(self.signer.store)
            self.invoke(self.signer.exchange)
            self.invoke(loan(self.p, b"RCI", self.signer.exchange))
            self.invoke(loan(self.p, b"RCI", Endpoint()), exchange=self.signer.exchange)
            self.invoke(loan(self.p, b"RCI", Endpoint()), profile=None)
            call.assert_not_called()
        self.assertEqual(self.signer.frames, [])
        self.assertEqual(self.phase(), "NEW")

    def test_immutable_profile_and_cut_preflight(self):
        with self.assertRaises(FrozenInstanceError):
            self.p.floor = 3
        for field, value in (("domain", bytes(32)), ("public_key", b"x"), ("port", True),
                             ("floor", 1.0), ("ticket", bytearray(self.p.ticket)),
                             ("binding", None), ("address", "127.0.0.1"), ("address", "localhost"),
                             ("address", "::1"), ("address", "0.0.0.0")):
            with self.assertRaises(ValueError):
                replace(self.p, **{field: value})
        for field, value in (("domain", pin(61)), ("store_id", pin(61)), ("floor", 2),
                             ("project", pin(62)), ("ticket", pin(63)), ("binding", pin(64)),
                             ("public_key", self.p.public_key[::-1])):
            wrong = replace(self.p, **{field: value})
            endpoint = Endpoint()
            self.invoke(loan(wrong, b"RCI", endpoint))
            self.assertFalse(endpoint.sent)
        endpoint = Endpoint()
        self.invoke(loan(self.p, b"RCI", endpoint), config=replace(self.app.cfg, release=pin(72)))
        self.assertFalse(endpoint.sent)
        self.invoke(replace(loan(self.p, b"RCI", Endpoint()), expires_ns=1))
        self.invoke(loan(self.p, b"I", Endpoint()))

    def test_tls_peer_and_server_admission(self):
        issue(self.path, self.p)
        for field, value in (("cert", b"other"), ("local", (self.p.address, 1024)),
                             ("server_hostname", "elsewhere"), ("session_reused", True),
                             ("remote", ("127.0.0.1", self.p.port))):
            endpoint = Endpoint()
            setattr(endpoint, field, value)
            self.invoke(loan(self.p, b"RCI", endpoint))
            self.assertFalse(endpoint.sent)
        with self.session() as s:
            s.client.context.verify_mode = 0
            self.invoke(s.live)
        self.assertEqual(s.ops, b"")
        s = self.session()
        s.server.cert = b"unadmitted client"
        with s:
            self.invoke(s.live)
        self.assertIsInstance(s.error, ValueError)
        s = self.session()
        s.admission = replace(s.admission, operations=b"I")
        with s:
            self.invoke(s.live)
        self.assertIsInstance(s.error, ValueError)
        self.assertEqual(self.phase(), "NEW")

    def test_negotiated_route_and_independent_server_cut(self):
        issue(self.path, self.p)
        for route in (None, replace(self.p, domain=pin(79)).alpn,
                      replace(self.p, store_id=pin(80)).alpn):
            s = self.session()
            s.client.alpn = route
            with s:
                self.invoke(s.live)
            self.assertEqual(s.ops, b"")
        for field, value in (("floor", 2), ("ticket", pin(81)), ("project", pin(82)),
                             ("public_key", self.p.public_key[::-1]), ("binding", pin(83))):
            # Client sends its valid R26 request. Independent service policy differs.
            s = self.session(p=replace(self.p, **{field: value}))
            s.live = loan(self.p, ch.COMMISSION, s.client)
            with s:
                self.invoke(s.live)
            self.assertEqual(s.ops, b"R")
            self.assertIsInstance(s.error, ValueError)
            self.assertFalse(s.server.sent)
            self.assertEqual(self.phase(), "NEW")

    def test_signer_failure_after_durable_reserve(self):
        issue(self.path, self.p)
        seen = []
        def unavailable(body):
            seen.append(self.phase())  # separate connection must see the committed update
            raise OSError("simulated signer outage")
        s = self.session()
        s.sign = unavailable
        with s:
            self.invoke(s.live)
        self.assertEqual(seen, ["RESERVED"])
        self.assertIsInstance(s.error, OSError)
        self.assertFalse(s.server.sent)
        self.denied()

    def test_absent_stale_legacy_and_drift(self):
        self.denied()
        issue(self.path, replace(self.p, floor=2))
        self.denied()
        self.assertEqual(self.phase(), "NEW")
        self.denied(replace(self.p, domain=pin(65)))
        self.denied(replace(self.p, store_id=pin(66)))
        self.path = self.signer.path  # R26 schema, never adopt it
        self.denied()
        self.path = self.root / "missing.db"
        with self.session() as s:
            self.invoke(s.live)
        self.assertIsInstance(s.error, FileNotFoundError)
        self.assertFalse(self.path.exists())
        provision(self.path, self.p)
        issue(self.path, self.p)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TRIGGER drift BEFORE UPDATE ON tickets BEGIN SELECT RAISE(IGNORE); END")
        self.denied()
        self.assertEqual(self.phase(), "NEW")

    def test_facade_restore_and_fresh_original_ticket(self):
        issue(self.path, self.p)
        frame = self.pass_once()
        self.assertEqual(self.phase(), "COMMITTED")
        self.assertEqual(self.inspect(frame, "CORROBORATED_CANDIDATE_ONLY_NO_RETRY"), b"I")
        self.assertEqual(self.inspect(dict(frame, terminal_proof=pin(77).hex()), "UNKNOWN_NO_RETRY"), b"I")
        self.assertEqual(gate.reconcile(self.app.cfg, self.app.inputs["ref"].original, frame,
                                        profile=self.p), "UNKNOWN_NO_RETRY")
        for n in (1, 2, 4):
            self.app.restore(self.before, n)
            self.assertEqual(self.inspect(frame, "UNKNOWN_NO_RETRY"), b"")
            self.denied()
        self.assertEqual(self.app.reads, 1)
        fresh = Application(self.root / "fresh", self.signer.key, ticket=pin(28))
        fresh.initialize()
        self.denied(policy(fresh.cfg), app=fresh)
        issue(self.path, policy(fresh.cfg))
        self.pass_once(fresh)
        self.denied(policy(fresh.cfg), app=fresh)
        self.assertEqual(fresh.reads, 1)

    def test_changed_binding_same_slot(self):
        issue(self.path, self.p)
        changed = replace(self.app.cfg, release=pin(76), floor=2)
        new = policy(changed)
        self.assertNotEqual(new.binding, self.p.binding)
        self.assertEqual(slot(new), slot(self.p))
        self.denied(new, config=changed)
        self.assertEqual(self.phase(), "NEW")
        self.pass_once()
        self.app.restore(self.before)
        self.denied(new, config=changed)
        self.assertEqual(self.phase(), "COMMITTED")

    def test_all_local_copies_restored_no_authority(self):
        issue(self.path, self.p)
        saved = self.path.read_bytes()
        frame = self.pass_once()
        self.app.restore(self.before)
        self.path.write_bytes(saved)
        self.assertEqual(self.phase(), "NEW")
        with patch.object(model.file, "commission_once") as commission, \
             patch.object(model.file, "reconcile") as reconcile:
            self.invoke()
            self.invoke(old.WitnessStore(self.path, self.p.store_id))
            self.assertEqual(gate.reconcile(self.app.cfg, self.app.inputs["ref"].original, frame,
                                            profile=self.p), "UNKNOWN_NO_RETRY")
            commission.assert_not_called()
            reconcile.assert_not_called()
        self.assertEqual(self.phase(), "NEW")
        self.assertEqual(self.app.reads, 1)
        OBSERVED["co_restore_without_live_authority"] = dict(
            r26_calls=commission.call_count, phase=self.phase(), additional_reads=self.app.reads - 1)

    def test_external_survives_restored_application_and_local_witness_copy(self):
        issue(self.path, self.p)
        copy = self.app.home / "co-restored.db"
        saved = self.path.read_bytes()
        copy.write_bytes(saved)
        self.pass_once()
        copy.write_bytes(self.path.read_bytes())
        self.app.restore(self.before)
        copy.write_bytes(saved)
        self.denied()
        self.assertEqual(self.phase(), "COMMITTED")
        self.assertEqual(self.app.reads, 1)

    def test_negative_control_requalifying_total_restore_allows_reserve(self):
        # Intentionally violate admission in a model. No FILE read or delivery.
        issue(self.path, self.p)
        initial = self.path.read_bytes()
        tokens = []
        for _ in range(2):
            self.path.write_bytes(initial)
            with self.session() as s:
                port = old.Continuity(self.p.public_key, ch.client_exchange(self.p, s.live, b"RCI"))
                tokens.append(port.reserve(*self.app.cfg.scope()))
            self.assertEqual(self.phase(), "RESERVED")
        self.assertNotEqual(*tokens)
        self.assertEqual(self.app.reads, 0)
        OBSERVED["incorrectly_readmitted_total_restore"] = dict(
            distinct_signed_reservations=len(set(tokens)), reads=self.app.reads)

    def loss(self, step, phase, reads):
        issue(self.path, self.p)
        s = self.session()
        s.server.filter = lambda data: None if len(s.server.sent) == step else data
        with s:
            self.invoke(s.live, reads=reads)
        self.assertIsInstance(s.error, TimeoutError)
        self.assertEqual(s.ops, b"RCI"[:step])
        self.assertEqual(self.phase(), phase)
        OBSERVED["lost_" + s.ops[-1:].decode()] = dict(
            operations=s.ops.decode(), phase=self.phase(), reads=self.app.reads)
        self.app.restore(self.before)
        self.denied()

    def test_lost_reserve(self):
        self.loss(1, "RESERVED", 0)

    def test_lost_commit(self):
        self.loss(2, "COMMITTED", 1)

    def test_lost_inspect(self):
        self.loss(3, "COMMITTED", 1)

    def test_challenge_replay_and_invalid_signature(self):
        issue(self.path, self.p)
        s = self.session()
        s.server.filter = lambda data: data[:32] + bytes(64)
        with s:
            self.invoke(s.live)
        self.assertEqual(self.phase(), "RESERVED")
        replay = s.server.sent[0]
        # Replay a valid old reservation reply on a fresh FILE challenge.
        endpoint = Endpoint()
        endpoint.other = Endpoint()
        endpoint.inbox.put(replay)
        self.invoke(loan(self.p, b"RCI", endpoint))
        self.assertNotEqual(s.client.sent[0], endpoint.sent[0])
        self.assertEqual(len(endpoint.sent), 1)
        self.denied()

    def test_wrong_token_and_completion(self):
        issue(self.path, self.p)
        with self.session() as s:
            port = old.Continuity(self.p.public_key, ch.client_exchange(self.p, s.live, b"RCI"))
            token = port.reserve(*self.app.cfg.scope())
            self.assertEqual(self.phase(), "RESERVED")
            with self.assertRaises(ValueError):
                port.commit(*self.app.cfg.scope(), token[::-1], pin(43))
        self.assertIsInstance(s.error, ValueError)
        self.assertEqual(self.phase(), "RESERVED")
        with self.session(b"I") as s:
            port = old.Continuity(self.p.public_key, ch.client_exchange(self.p, s.live, b"I"))
            with self.assertRaises(ValueError):
                port.inspect(*self.app.cfg.scope(), pin(43))
        self.denied()

    def test_process_exit_after_signed_reservation(self):
        issue(self.path, self.p)
        cmd = [sys.executable, "-I", "-S", "-B", str(Path(__file__).resolve()), "--interrupt",
               str(self.app.home), self.p.public_key.hex()]
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
            try:
                with self.session() as s:
                    frame = proc.stdout.read(ch.FRAME_BYTES)
                    self.assertEqual(len(frame), ch.FRAME_BYTES)
                    s.client.sendall(frame)
                    reply = s.client.inbox.get(timeout=5)
                    self.assertEqual(len(reply), old.REPLY_BYTES)
                    proc.stdin.write(reply)
                    proc.stdin.flush()
                    self.assertEqual(proc.wait(10), 73)
                    OBSERVED["interrupted_child_exit"] = proc.returncode
            finally:
                if proc.poll() is None:
                    proc.kill()
        self.assertEqual(self.app.snapshot(), self.before)
        self.assertEqual(self.phase(), "RESERVED")
        self.denied()

    def test_concurrent_effect_gate(self):
        issue(self.path, self.p)
        def run(_):
            with self.session() as s:
                stream, peer = self.app.original.open("rb", buffering=0), Peer()
                duplicate = os.dup(stream.fileno())
                try:
                    try:
                        gate.commission_once(stream, peer, config=self.app.cfg, profile=self.p,
                                             live=s.live, **self.app.inputs)
                        won = True
                    except gate.Hold:
                        won = False
                    self.assertTrue(stream.closed and peer.closed and s.client.closed)
                    self.assertEqual(os.lseek(duplicate, 0, os.SEEK_CUR),
                                     len(model.ORIGINAL) if won else 0)
                    self.assertEqual(s.ops, b"RCI" if won else b"R")
                    return won
                finally:
                    os.close(duplicate)
        with ThreadPoolExecutor(max_workers=6) as pool:
            wins = list(pool.map(run, range(6)))
            self.assertEqual(sum(wins), 1)
        self.assertEqual(self.app.reads, 1)
        self.assertEqual(self.phase(), "COMMITTED")
        OBSERVED["concurrent"] = dict(calls=len(wins), candidates=sum(wins), reads=self.app.reads)


def main():
    with patch.object(ch, "ssl", SSL_MODEL):
        if len(sys.argv) == 4 and sys.argv[1] == "--interrupt":
            crash_child()
        if len(sys.argv) != 1:
            raise SystemExit("unexpected arguments")
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(Cases)
        names = [test._testMethodName for test in suite]
        result = unittest.TestResult()
        suite.run(result)
    check_sources()
    failures = [{"test": str(test), "trace": problem} for test, problem in result.failures + result.errors]
    ok = result.wasSuccessful() and not result.skipped and result.testsRun == len(names) == 18
    print(json.dumps(dict(suite="FILE-continuity-r27", ok=ok, tests=result.testsRun, cases=names,
                          failures=failures, skipped=len(result.skipped), r26_pins="unchanged",
                          observed=OBSERVED,
                          facade="R26 commission_once/reconcile", signatures="R26 Windows CNG",
                          modeled=["TLS", "external admission", "FILE pipe and missing dependencies",
                                   "ordered delivery with synthetic FileIO and local stores"],
                          qualified=False, accepted=False, network=False,
                          total_restore="UNPROVEN", live_snapshot="UNPROVEN"), sort_keys=True))
    raise SystemExit(0 if ok else 1)


main()
