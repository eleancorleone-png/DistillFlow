"""Only ordinary temporary objects and public deterministic Ed25519 test seeds."""
from contextlib import ExitStack
from dataclasses import replace
from hashlib import sha256
from io import FileIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_file_authority_snapshot import crypto
from test_file_terminal_r1 import p, TerminalTest
from file_authority_snapshot import (AuthoritySnapshot, SnapshotSource, object_identity,
                                     pack_body, scope_pin)
from file_custody_readback import HeldCustody, HeldRecord
from file_terminal_r1 import FileAssembly, FileEnrollment, Hold, Proof, Role, statement


class Fixture:
    """Test data created in the isolated process. No production roles or loader."""
    def __init__(self, stack, assembly):
        self.stack = stack
        self.home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.assembly = assembly
        self.times = [10]
        self.checked = []
        self.scope = scope_pin(assembly.enrollment), p(39), p(40), 3
        self.sources = []
        for index in (1, 2):
            issuer = p(50 + index)
            body = pack_body(index, *self.scope, 9, 12, issuer)
            key, sig = map(bytes.fromhex, crypto(seed=p(80+index), body=body))
            record = body + sig
            name = "snapshot" + str(index)
            (self.home / name).write_bytes(record)
            source = self.open(name)
            self.sources.append(SnapshotSource(source, object_identity(source), issuer, key,
                                               sha256(record).digest()))
        self.data = (b"ordinary-controller:" + assembly.returned_pin + assembly.original_binding,
                     b"ordinary-readback:" + assembly.bundle + assembly.original_binding)
        self.roles = []
        for i, raw in enumerate(self.data):
            (self.home / str(i)).write_bytes(raw)
            key = bytes.fromhex(crypto(seed=p(90+i), body=b"fixture-public-key")[0])
            self.roles.append(Role(p(60+i), p(70+i), key, sha256(raw).digest()))
        cut = self.snapshot().admitted_cut
        self.proofs = []
        for i in (0, 1):
            body = statement(assembly, cut, bool(i))
            sig = bytes.fromhex(crypto(seed=p(90+i), body=body)[1])
            self.proofs.append(Proof(body, sig))

    def open(self, name, mode="rb"):
        return self.stack.enter_context(FileIO(self.home / name, mode))

    def snapshot(self):
        def verify(body, sig, key):
            self.checked.append(key)
            return crypto(body=body, sig=sig, key=key)

        def now():
            return self.times.pop(0) if len(self.times) > 1 else self.times[0]

        holder = object.__new__(AuthoritySnapshot)
        # Fixture only: public fixed labels, not a deployed live-head source.
        fixture_heads = (*self.scope, *(source.digest for source in self.sources))
        holder._bind(*self.sources, *self.scope, *self.roles, now, verify, lambda: fixture_heads)
        return holder

    def record(self, index):
        f = self.open(str(index))
        return HeldRecord(f, object_identity(f), len(self.data[index]), self.proofs[index])

    def pair(self):
        return HeldCustody(self.record(0), self.record(1))

    def compare(self):
        # Independent transfers for the initial reader and R1 confirmation.
        pair, confirmation = self.pair(), self.pair()
        envelope = pair.verify_once(self.snapshot(), self.assembly)
        if confirmation.confirm_once(self.snapshot(), self.assembly, envelope) is not True:
            raise AssertionError("missing original proof confirmation")
        cycle = [s.key for s in self.sources]
        if self.checked != (cycle + [r.key for r in self.roles] + cycle) * 2:
            raise AssertionError("wrong role order")
        return envelope


class HeldTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        seed = TerminalTest()
        seed.setUp()
        self.assembly = seed.assembly
        self.f = Fixture(stack, self.assembly)
        self.t, self.r = self.f.record(0), self.f.record(1)

    def test_ed25519_two_records_two_current_cuts_and_confirm(self):
        envelope = self.f.compare()
        self.assertNotEqual(envelope["terminal_proof"], envelope["protected_original_readback"])

    def test_alias_of_current_record_before_role_read(self):
        own = self.f.open("snapshot1")
        t = replace(self.t, stream=own, object_id=object_identity(own))
        with self.assertRaisesRegex(Hold, "FILE_CUSTODY_ALIAS"):
            HeldCustody(t, self.r).verify_once(self.f.snapshot(), self.assembly)
        self.assertTrue(own.closed and self.r.stream.closed)
        self.assertFalse(self.f.sources[0].stream.closed)
        self.assertFalse(self.f.checked)

    def test_alias_of_role_or_original_is_not_a_distinct_source(self):
        other = self.f.open("0")
        r = replace(self.r, stream=other, object_id=object_identity(other))
        with self.assertRaisesRegex(Hold, "FILE_CUSTODY_ALIAS"):
            HeldCustody(self.t, r).verify_once(self.f.snapshot(), self.assembly)
        self.assertTrue(self.t.stream.closed and other.closed)
        volume, ident = self.r.object_id
        if type(ident) is int:
            ident = ident.to_bytes(16, "big")
        e = replace(self.assembly.enrollment, volume=volume, file_id=ident)
        with self.assertRaisesRegex(Hold, "FILE_CUSTODY_ALIAS"):
            self.f.pair().verify_once(self.f.snapshot(), replace(self.assembly, enrollment=e))
        self.assertFalse(self.f.checked)

    def test_content_change_blocks_readback_and_replay(self):
        with FileIO(self.f.home/"0", "r+b") as writer:
            writer.write(b"X")
        pair = HeldCustody(self.t, self.r)
        with patch.object(self.r.stream, "read", wraps=self.r.stream.read) as read:
            with self.assertRaisesRegex(Hold, "DIGEST_MISMATCH"):
                pair.verify_once(self.f.snapshot(), self.assembly)
            read.assert_not_called()
        self.assertTrue(self.t.stream.closed and self.r.stream.closed)
        with self.assertRaisesRegex(Hold, "CUSTODY_CONSUMED"):
            pair.verify_once(self.f.snapshot(), self.assembly)

    def test_wrong_identity_equal_bytes_and_bad_cursor(self):
        wrong = self.f.home / "copy"
        wrong.write_bytes(self.f.data[0])
        duplicate = self.f.open("copy")
        with self.assertRaisesRegex(Hold, "OBJECT_DRIFT"):
            HeldCustody(replace(self.t, stream=duplicate), self.r).verify_once(
                self.f.snapshot(), self.assembly)
        self.t.stream.seek(1)
        with self.assertRaisesRegex(Hold, "OBJECT_DRIFT"):
            HeldCustody(self.t, self.f.record(1)).verify_once(self.f.snapshot(), self.assembly)
        self.assertFalse(self.f.checked)

    def test_expired_before_first_byte_and_after_both(self):
        self.f.times = [12]
        with patch.object(self.t.stream, "read", wraps=self.t.stream.read) as read:
            with self.assertRaisesRegex(Hold, "WINDOW_UNVERIFIED"):
                HeldCustody(self.t, self.r).verify_once(self.f.snapshot(), self.assembly)
            read.assert_not_called()
        self.assertTrue(self.t.stream.closed and self.r.stream.closed)
        self.f.times = [10, 10, 10, 12]
        with self.assertRaisesRegex(Hold, "WINDOW_UNVERIFIED"):
            self.f.pair().verify_once(self.f.snapshot(), self.assembly)

    def test_missing_or_swapped_readback_never_touches_original_bytes(self):
        for proof in (None, self.t.proof, replace(self.r.proof, signature=b"short")):
            t, r = self.f.record(0), replace(self.f.record(1), proof=proof)
            with patch.object(t.stream, "read", wraps=t.stream.read) as t_read, \
                    patch.object(r.stream, "read", wraps=r.stream.read) as r_read:
                with self.assertRaisesRegex(Hold, "MISSING_OR_WRONG_PROOF"):
                    HeldCustody(t, r).verify_once(self.f.snapshot(), self.assembly)
                t_read.assert_not_called()
                r_read.assert_not_called()
            self.assertTrue(t.stream.closed and r.stream.closed)
        self.assertFalse(self.f.checked)

    def test_signature_mismatch_no_candidate(self):
        t = replace(self.t, proof=replace(self.t.proof, signature=self.r.proof.signature))
        with self.assertRaisesRegex(Hold, "PROOF_UNVERIFIED"):
            HeldCustody(t, self.r).verify_once(self.f.snapshot(), self.assembly)
        self.assertTrue(self.t.stream.closed and self.r.stream.closed)

    def test_abandon_or_candidate_mismatch_never_reissues(self):
        pair = HeldCustody(self.t, self.r)
        self.assertFalse(pair.confirm_once(self.f.snapshot(), self.assembly, {}))
        self.assertTrue(self.t.stream.closed and self.r.stream.closed)
        with self.assertRaisesRegex(Hold, "CUSTODY_CONSUMED"):
            pair.abandon()
        self.f.pair().abandon()
        self.assertFalse(self.f.checked)

    def test_unknown_close_consumes_both_and_suppresses_candidate(self):
        pair = HeldCustody(self.t, self.r)
        close = self.t.stream.close
        def lost():
            close()
            raise OSError("fixture missing ack")
        with patch.object(self.t.stream, "close", side_effect=lost) as attempt:
            with self.assertRaisesRegex(Hold, "CLOSE_UNKNOWN"):
                pair.verify_once(self.f.snapshot(), self.assembly)
            attempt.assert_called_once_with()
        self.assertTrue(self.t.stream.closed and self.r.stream.closed)
        with self.assertRaisesRegex(Hold, "CUSTODY_CONSUMED"):
            pair.verify_once(self.f.snapshot(), self.assembly)


def isolated_comparison(assembly):
    """Native fixture parent sends only assembly labels. No paths, handles or keys."""
    e = assembly.enrollment
    labels = [e.broker, e.begin, e.end, e.volume, *(value.hex() for value in
              (e.attempt, e.generation, e.lease, e.run, e.context, e.session, e.file_id,
               assembly.returned_pin, assembly.original_binding, assembly.bundle))]
    child = subprocess.run([sys.executable, "-B", "-I", "-S", __file__, "--synthetic-worker"],
                           input=json.dumps(labels), text=True, stdout=subprocess.PIPE,
                           check=True, timeout=40)
    row = json.loads(child.stdout)
    if row["scope"] != "synthetic_only" or row["verified_signatures"] != 12:
        raise RuntimeError("fixture proof worker failed")
    return row["evidence"]


def worker():
    broker, begin, end, volume, *pins = json.loads(sys.stdin.readline(4096))
    a, g, lease, run, context, session, ident, returned, original, bundle = map(bytes.fromhex, pins)
    enrollment = FileEnrollment(tuple(broker), a, g, lease, run, context, session,
                                begin, end, volume, ident)
    enrollment.check()
    assembly = FileAssembly(enrollment, returned, original, bundle)
    with ExitStack() as stack:
        fixture = Fixture(stack, assembly)
        result = fixture.compare()
    print(json.dumps({"evidence":result, "scope":"synthetic_only",
                      "verified_signatures":len(fixture.checked)}))


if __name__ == "__main__":
    if sys.argv[1:] == ["--synthetic-worker"]:
        worker()
    elif sys.argv[1:]:
        raise SystemExit(2)
    else:
        tests = unittest.defaultTestLoader.loadTestsFromTestCase(HeldTests)
        outcome = unittest.TextTestRunner().run(tests)
        if not outcome.wasSuccessful() or outcome.skipped or outcome.expectedFailures:
            raise SystemExit(1)
        print(json.dumps({"passed":outcome.testsRun, "scope":"synthetic_only",
                          "status":"HOLD_UNCOMMISSIONED", "accepted":False,
                          "protected_provider_bound":False, "retry":False,
                          "ed25519_verified":True}))
