"""Synthetic, temporary ordinary files only. No native ETW, identity or signing root."""
from contextlib import closing, nullcontext
from dataclasses import replace
from hashlib import sha256, sha512
import os
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

# Test staging preserves the pinned repository layout. No installed packages.
CHECKPOINTS = Path(__file__).resolve().parents[2] / ".handoff" / "checkpoints"
sys.path[:0] = [str(CHECKPOINTS / name) for name in (
    "DF6-W07-BLOCKER-RESOLUTION-003",
    "DF6-W07-BLOCKER-RESOLUTION-004",
    "DF6-W07-Q03-FILE-SAME-RUN-HANDOFF-R1",
    "DF6-W07-Q03-FILE-SPRINT-R1/custody",
)]

from file_authority_order import Authority
from file_original_custody import (ReadReference, committed_receipt, original_context,
                                   assemble_held_once, close_for_attestation_once,
                                   flush_committed_once, reconcile_local, FileEnrollment,
                                   RetainedR3, ReturnedControl, assemble_retained_once, _BROKER_FIELDS)
from file_workflow_r1 import Hold, provision_empty, publish_once, observe_custody
from test_file_original_effect import p, effect, fixture_pin, identity, deliver_fixture
from owned_writer_handoff import _OwnedOnce
from native_file_ports_r1 import ReceiptArtifact
from readback_handoff_r1 import ReaderAdmission, _commit
from e2_custody_assembler_r1 import (CaptureScope, HeldOriginal, RolePins, statement_bodies,
                                     CustodyAssembler, _RESULT)


def fixture_ports():
    # Shape-only stand-ins. Not signatures. Linux also exercises real test-key
    # Ed25519 separately using the archived signing fixture.
    def mark(body, key):
        return sha512(b"NOT-A-SIGNATURE" + key + body).digest()

    def pair(seed):
        return seed, lambda body: mark(body, seed)
    return lambda body, sig, key: mark(body, key) == sig, pair


class OriginalCustody(unittest.TestCase):
    ports = staticmethod(fixture_ports)
    synthetic_file_lost = 0

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.db, self.cdb = root / "effect.db", root / "custody.db"
        self.a = Authority.create_new(self.db, p(1))
        provision_empty(self.cdb, "custody")
        self.verify, pair = self.ports()
        wk, self.sign_w = pair(p(20))
        ok, self.sign_o = pair(p(21))
        rk, self.sign_r = pair(p(22))
        self.scope = CaptureScope(p(23), p(24), b"s"*16, 10, 50, 30, 40, 0)
        self.roles = RolePins(p(25), wk, p(26), ok, ReaderAdmission(p(27), rk, self.scope.context))
        # Synthetic returned x64 QUERY/STOP/header fields only, no ETW.
        props = bytearray(120)
        props[0:4] = (120).to_bytes(4, "little")
        props[24:40] = self.scope.session
        props[64] = 1
        self.query = ReturnedControl(0, 0, 11, 30, bytes(props))
        props[92] = 2
        props[96:100] = self.synthetic_file_lost.to_bytes(4, "little")
        self.stop = bytes(props)
        self.stopped = ReturnedControl(1, 0, 30, 40, self.stop)
        header = bytearray(280)
        header[16], header[264] = 20, 10
        header[32], header[36], header[44] = 1, 2, 8
        header[276:280] = self.synthetic_file_lost.to_bytes(4, "little")
        self.header = bytes(header)
        context = original_context(self.scope, self.roles, self.stop, self.header)
        self.ordinary = ordinary = root / "ordinary.dat"
        payload = b"synthetic-not-etl" * 6000
        ordinary.write_bytes(payload)
        f = ordinary.open("rb", buffering=0)
        self.addCleanup(f.close)
        self.fd = f.fileno()
        orig = replace(fixture_pin(*identity(self.fd), len(payload), sha256(payload).digest()),
                       context=context)
        self.ref = ReadReference(orig, p(1), p(2), p(6), 4)
        self.assertEqual(self.a.grant(p(2), orig.binding(), 0, 20, now=lambda: 1, floor=0), 1)
        self.assertEqual(self.a.step("borrow", p(2), orig.binding(), p(4), now=lambda: 2, floor=1), 2)
        self.receipt_path = root / "distinct-receipt.dat"

    def transact(self, *, commit=True, failed_close=False, separate_receiver=False):
        orig = self.ref.original
        if separate_receiver:
            deliver_fixture(self, self.ordinary, self.ordinary, self.fd, self.db, orig, 4)
        else:
            self.assertEqual(effect(self.a, orig, self.fd), 4)
        raw = committed_receipt(self.db, self.ref)
        # This disposable receipt writer also queries its own Win32 file
        # attributes before close. The original and the independent receipt
        # readback remain separate read-only opens.
        writer = self.receipt_path.open("x+b", buffering=0)
        self.addCleanup(writer.close)
        art = ReceiptArtifact(*identity(writer.fileno()), len(raw), sha256(raw).digest())

        def publish(journal, binding, artifact, fd, data):
            self.assertEqual(identity(fd), (artifact.volume, artifact.file_id))

            def flush(_, value):
                self.assertEqual(os.write(fd, value), len(value))
                os.fsync(fd)
                return 2

            return publish_once(journal, binding, data, flush)

        def close(fd):
            self.assertEqual(fd, writer.fileno())
            writer.close()
            return not failed_close

        owned = _OwnedOnce(writer.fileno(), close, publish)
        custody, closed = close_for_attestation_once(
            owned, self.db, self.cdb, self.ref, self.scope, self.roles, self.stop,
            self.header, art, raw)
        self.assertTrue(writer.closed)
        with self.receipt_path.open("rb", buffering=0) as reader:
            self.assertEqual(identity(reader.fileno()), (art.volume, art.file_id))
            observed = reader.read(len(raw)+1)
        original = HeldOriginal(orig.volume, orig.file_id, orig.size, orig.digest)
        args = self.scope, original, custody, art, self.roles, self.stop, self.header, observed
        expected_close, ob, br = statement_bodies(*args)
        self.assertEqual(closed, expected_close)
        signatures = self.sign_w(closed), self.sign_o(ob), self.sign_r(br)
        self.expected_bundle = sha256(_RESULT + b"".join(
            sha256(body + sig).digest() for body, sig in zip((closed, ob, br), signatures)
        )).digest()
        if commit:
            _commit(self.cdb, self.roles.receipt_reader, custody, art, br,
                    signatures[2], observed, self.verify)
        return dict(authority_path=self.db, custody_path=self.cdb, ref=self.ref,
                    scope=self.scope, roles=self.roles, stop=self.stop, header=self.header,
                    artifact=art, raw=observed, writer_sig=signatures[0],
                    observer_sig=signatures[1], reader_sig=signatures[2], verify=self.verify)

    def test_owned_receiver_through_distinct_receipt_readback(self):
        args = self.transact(separate_receiver=True)
        self.assertEqual(reconcile_local(**args), "LOCAL_CORRELATION_ONLY")
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 5)
        self.assertEqual(observe_custody(self.cdb, self.ref.original.attempt)[0],
                         "MATCHED_READBACK")

    def held_reader(self, path=None, mode="rb"):
        f = (path or self.ordinary).open(mode, buffering=0)
        self.addCleanup(f.close)
        return f

    def assemble(self, stream, args, *, sample=None, retained=None, admitted=None, holder_pin=None):
        # Synthetic dependency loading only: run the real frozen .assemble,
        # canonical signature checks, exact byte loop and EOF. No installed DLL.
        verify = args["verify"]

        class FixtureAssembly:
            assemble = CustodyAssembler.assemble

            def __init__(self, protected_install):
                if protected_install is not None:
                    raise AssertionError("no installation allowed")
                self._verify = verify

        identity_port = (nullcontext() if os.name == "nt" and sample is None else
                         patch("file_original_custody._native_identity", sample or identity))
        with patch("file_original_custody.CustodyAssembler", FixtureAssembly), identity_port:
            values = {key: value for key, value in args.items() if key != "verify"}
            if admitted is not None:
                return assemble_retained_once(stream, None, **values, admitted=admitted,
                                              retained=retained, authenticated_returned_pin=holder_pin)
            return assemble_held_once(stream, None, **values)

    def enrollment(self, broker=None):
        values = (("1"*32, "2"*32, "3"*32) + ("A"*64,)*5 if broker is None
                  else tuple(broker[k] for k in _BROKER_FIELDS))
        return FileEnrollment(values, p(11), p(12), p(13), p(23), p(24), b"s"*16,
                              10, 50, *identity(self.fd))

    def anchor(self):
        if os.name == "nt":
            import msvcrt
            return msvcrt.get_osfhandle(self.fd)
        return self.fd

    def holder_port(self):
        return (nullcontext() if os.name == "nt" else
                patch("file_original_custody._inspect_anchor", identity))

    def broker_join(self, broker=None):
        enrollment = self.enrollment(broker)
        with self.holder_port():
            holder = RetainedR3(enrollment, self.query, self.anchor())
            note = holder.finish_after_stop(self.stopped, self.header)
        stream = self.held_reader()
        args = self.transact(separate_receiver=True)
        # Synthetic independent pin computed from the original fixture inputs,
        # not taken from the supplied note. No claim of a real protected holder.
        recorded = sha256(b"DF.W07.Q03.FILE.RETURNED.R1\0" + bytes.fromhex("".join(enrollment.broker))
                          + p(11) + p(12) + p(13) + self.ref.original.volume.to_bytes(8, "big")
                          + self.ref.original.file_id + self.query.properties
                          + (11).to_bytes(8, "big") + (30).to_bytes(8, "big")
                          + self.scope.fields(self.stop, self.header)).digest()
        assembly = self.assemble(stream, args, admitted=enrollment, retained=note, holder_pin=recorded)
        self.assertTrue(stream.closed)
        self.assertEqual(assembly.bundle, self.expected_bundle)
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 5)
        return assembly

    def test_r3_to_e2_to_r1_preserves_separate_proof_pins(self):
        assembly = self.broker_join()
        wire = assembly.for_r1(p(60), p(61))
        self.assertEqual(wire["attempt"], "3"*32)
        self.assertTrue(wire["r3_e2"].endswith((self.expected_bundle + p(60) + p(61)).hex()))
        with self.assertRaises(Hold):
            assembly.for_r1(None, p(61))

    def test_r3_no_rearm_after_invalid_pair_or_anchor_drift(self):
        enrolled = self.enrollment()
        with self.holder_port():
            for bad in (replace(self.query, operation=1), replace(self.query, status=False),
                        replace(self.query, after=50), replace(self.query, properties=self.stop[:80])):
                with self.assertRaises(Hold):
                    RetainedR3(enrolled, bad, self.anchor())
            with self.assertRaisesRegex(Hold, "PRESTOP_ANCHOR"):
                RetainedR3(replace(enrolled, file_id=b"?"*16), self.query, self.anchor())
            for bad in (replace(self.stopped, operation=0), replace(self.stopped, status=1),
                        replace(self.stopped, before=29), replace(self.stopped, after=51),
                        replace(self.stopped, properties=self.stop[:92]+bytes(28))):
                holder = RetainedR3(enrolled, self.query, self.anchor())
                with self.assertRaises(Hold):
                    holder.finish_after_stop(bad, self.header)
                with self.assertRaisesRegex(Hold, "ALREADY_CONSUMED"):
                    holder.finish_after_stop(self.stopped, self.header)
            holder = RetainedR3(enrolled, self.query, self.anchor())
            with patch("file_original_custody._inspect_anchor", return_value=(9, b"?"*16)):
                with self.assertRaisesRegex(Hold, "POSTSTOP_ANCHOR"):
                    holder.finish_after_stop(self.stopped, self.header)
            with self.assertRaisesRegex(Hold, "ALREADY_CONSUMED"):
                holder.finish_after_stop(self.stopped, self.header)
            self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)

    def test_r3_native_boundaries_and_counter_regression(self):
        e = self.enrollment()
        with self.holder_port():
            holder = RetainedR3(e, self.query, self.anchor())
            note = holder.finish_after_stop(replace(self.stopped, after=e.end), self.header)
            self.assertEqual(note.capture().before_stop, self.query.after)
            self.assertEqual(note.capture().after_stop, e.end)
            # A zero delta is permitted. Do not use EventsLost as LogBuffersLost.
            props = bytearray(self.query.properties)
            props[96] = 1
            holder = RetainedR3(e, replace(self.query, properties=bytes(props)), self.anchor())
            with self.assertRaisesRegex(Hold, "R3_RETURNED_PAIR_MISMATCH"):
                holder.finish_after_stop(self.stopped, self.header)

    def test_r3_unattested_return_and_changed_query_cannot_read(self):
        enrolled = self.enrollment()
        with self.holder_port():
            note = RetainedR3(enrolled, self.query, self.anchor()).finish_after_stop(self.stopped, self.header)
        saved = note.returned_pin()
        other = replace(note, query=replace(self.query, before=12))
        args = self.transact()
        for incoming, recorded in ((note, None), (note, p(90)), (other, saved)):
            stream = self.held_reader()
            with patch.object(stream, "read", wraps=stream.read) as read:
                with self.assertRaisesRegex(Hold, "NO_AUTHENTICATED_R3_RETURN"):
                    self.assemble(stream, args, admitted=enrolled, retained=incoming, holder_pin=recorded)
                read.assert_not_called()
                self.assertTrue(stream.closed)

    def test_r3_mixed_attempt_refused_before_stream_read(self):
        e = self.enrollment()
        with self.holder_port():
            note = RetainedR3(e, self.query, self.anchor()).finish_after_stop(self.stopped, self.header)
        args = self.transact()
        for field in ("attempt", "lease", "generation", "run", "broker"):
            other = ("9"*32, *e.broker[1:]) if field == "broker" else p(90)
            stream = self.held_reader()
            with self.subTest(field=field), patch.object(stream, "read", wraps=stream.read) as read:
                with self.assertRaisesRegex(Hold, "R3_E2_SCOPE_MISMATCH"):
                    self.assemble(stream, args, retained=note, admitted=replace(e, **{field:other}))
                read.assert_not_called()
                self.assertTrue(stream.closed)

    def test_child_effect_to_exact_held_e2_bundle(self):
        # Independent cursor held across the separate effect read and writer.
        stream = self.held_reader()
        args = self.transact(separate_receiver=True)
        before = tuple(path.read_bytes() for path in (self.db, self.cdb, self.receipt_path))
        reads = []
        read = stream.read

        def measured(count):
            start = stream.tell()
            data = read(count)
            reads.append((start, len(data)))
            return data

        with patch.object(stream, "read", measured):
            self.assertEqual(self.assemble(stream, args), self.expected_bundle)
        self.assertTrue(stream.closed)
        self.assertEqual(reads[0][0], 0)
        self.assertEqual(reads[-1], (self.ref.original.size, 0))
        self.assertEqual(sum(size for _, size in reads), self.ref.original.size)
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 5)
        self.assertEqual(before, tuple(path.read_bytes() for path in (self.db, self.cdb, self.receipt_path)))
        with self.assertRaisesRegex(Hold, "OWNED_UNBUFFERED"):
            self.assemble(stream, args)

    def test_assembly_rejects_wrong_object_cursor_and_write_mode_without_read(self):
        args = self.transact()
        other = self.ordinary.with_name("same-bytes.dat")
        other.write_bytes(self.ordinary.read_bytes())
        borrowed = self.held_reader()
        with os.fdopen(borrowed.fileno(), "rb", buffering=0, closefd=False) as wrapper:
            with self.assertRaisesRegex(Hold, "OWNED_UNBUFFERED_ORIGINAL_REQUIRED"):
                self.assemble(wrapper, args)
            self.assertFalse(wrapper.closed)
        self.assertEqual(borrowed.tell(), 0)
        displaced = self.held_reader()
        displaced.seek(1)
        for stream in (self.held_reader(other), displaced, self.held_reader(mode="r+b")):
            with self.subTest(name=stream.name, mode=stream.mode), \
                    patch.object(stream, "read", wraps=stream.read) as read:
                with self.assertRaisesRegex(Hold, "HELD_ORIGINAL_MISMATCH"):
                    self.assemble(stream, args)
                read.assert_not_called()
                self.assertTrue(stream.closed)

    def test_assembly_unmatched_or_invalid_statements_do_not_read(self):
        args = self.transact()
        for field, value in (("writer_sig", args["observer_sig"]),
                             ("observer_sig", args["writer_sig"]),
                             ("reader_sig", args["writer_sig"]),
                             ("scope", replace(self.scope, run=p(50))),
                             ("stop", self.stop[:-1]+b"x"),
                             ("header", self.header[:-1]+b"z")):
            stream = self.held_reader()
            with self.subTest(field=field), patch.object(stream, "read", wraps=stream.read) as read:
                with self.assertRaises(Hold):
                    self.assemble(stream, {**args, field:value})
                read.assert_not_called()
                self.assertTrue(stream.closed)

    def test_assembly_missing_readback_does_not_use_the_original(self):
        args = self.transact(commit=False)
        stream = self.held_reader()
        with patch.object(stream, "read", wraps=stream.read) as read:
            with self.assertRaisesRegex(Hold, "NO_EXACT_CUSTODY_MATCH"):
                self.assemble(stream, args)
            read.assert_not_called()
        self.assertTrue(stream.closed)

    def test_assembly_changed_file_content_or_identity_never_returns_bundle(self):
        args = self.transact()
        stream = self.held_reader()

        def changed(fd):
            return identity(fd) if stream.tell() == 0 else (1, bytes(16))

        with self.assertRaisesRegex(Hold, "HELD_ORIGINAL_MISMATCH"):
            self.assemble(stream, args, sample=changed)
        self.assertTrue(stream.closed)
        # Same size and ID, different bytes. The frozen digest check still runs.
        with self.ordinary.open("r+b", buffering=0) as writer:
            writer.write(b"?")
        other = self.held_reader()
        with self.assertRaisesRegex(Hold, "E2_ORIGINAL_DIGEST_MISMATCH"):
            self.assemble(other, args)
        self.assertTrue(other.closed)

    def test_assembly_close_unknown_suppresses_result_without_second_close(self):
        args = self.transact()
        stream = self.held_reader()
        close = stream.close

        def ambiguous():
            close()
            raise OSError("simulated lost close acknowledgement")

        with patch.object(stream, "close", side_effect=ambiguous) as attempt:
            with self.assertRaisesRegex(Hold, "ASSEMBLY_CLOSE_UNKNOWN_NO_RETRY"):
                self.assemble(stream, args)
            attempt.assert_called_once_with()
        self.assertTrue(stream.closed)

    def rejected_before_write(self, raw, reason, **changes):
        # A digest that agrees with the supplied bytes is deliberately not
        # enough: the read effect and authenticated context must also agree.
        original_db = self.cdb.read_bytes()
        with tempfile.TemporaryFile(mode="w+b", buffering=0,
                                    dir=self.receipt_path.parent) as writer:
            art = ReceiptArtifact(*identity(writer.fileno()), len(raw), sha256(raw).digest())
            closed = []

            def close(fd):
                self.assertEqual(writer.fileno(), fd)
                closed.append(os.fstat(fd).st_size)
                writer.close()
                return True

            def no_dispatch(*_):
                self.fail("mismatched receipt reached the writer")

            owned = _OwnedOnce(writer.fileno(), close, no_dispatch)
            args = dict(authority_path=self.db, custody_path=self.cdb, ref=self.ref,
                        scope=self.scope, roles=self.roles, stop=self.stop, header=self.header,
                        artifact=art, raw=raw)
            with self.assertRaisesRegex(Hold, reason):
                flush_committed_once(owned, **{**args, **changes})
            self.assertTrue(writer.closed)
            self.assertEqual(closed, [0])
        self.assertEqual(self.cdb.read_bytes(), original_db)
        self.assertIsNone(observe_custody(self.cdb, self.ref.original.attempt))

    def test_uncommitted_read_cannot_consume_custody(self):
        self.rejected_before_write(b"unrelated ordinary synthetic payload", "NO_EXACT_COMMITTED_READ")
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)

    def test_wrong_body_or_terminal_context_never_consumes_custody(self):
        self.assertEqual(effect(self.a, self.ref.original, self.fd), 4)
        raw = committed_receipt(self.db, self.ref)
        self.rejected_before_write(raw[:-1]+bytes([raw[-1]^1]), "WRONG_EFFECT_RECEIPT")
        for field, value in (("roles", replace(self.roles, observer=p(31))),
                             ("scope", replace(self.scope, run=p(32))),
                             ("header", self.header[:-1]+b"z"), ("stop", self.stop[:-1]+b"z")):
            with self.subTest(field=field):
                self.rejected_before_write(raw, "WRONG_READ_CONTEXT", **{field:value})
        self.rejected_before_write(raw, "NO_EXACT_COMMITTED_READ",
                                   ref=replace(self.ref, ticket=p(33)))
        self.rejected_before_write(raw, "STORE_ALIAS", custody_path=self.db)
        missing = self.db.with_name("missing-effect.sqlite")
        self.rejected_before_write(raw, "STORE_UNAVAILABLE", authority_path=missing)
        self.assertFalse(missing.exists())
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), self.ref.original.size)

    def test_lost_ack_readonly_match_no_replay(self):
        args = self.transact()
        before = tuple(path.read_bytes() for path in (self.db, self.cdb, self.receipt_path))
        for _ in range(2):
            self.assertEqual(reconcile_local(**args), "LOCAL_CORRELATION_ONLY")
        self.assertEqual(before, tuple(path.read_bytes() for path in (self.db, self.cdb, self.receipt_path)))
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), self.ref.original.size)

    def test_missing_readback_stays_unresolved(self):
        args = self.transact(commit=False)
        with self.assertRaisesRegex(Hold, "NO_EXACT_CUSTODY_MATCH"):
            reconcile_local(**args)
        self.assertEqual(observe_custody(self.cdb, self.ref.original.attempt),
                         ("FLUSHED_NOT_PUBLISHED", None))

    def test_close_unknown_never_handed_off(self):
        with self.assertRaisesRegex(Hold, "WRITER_CLOSE_UNKNOWN"):
            self.transact(failed_close=True)
        self.assertEqual(observe_custody(self.cdb, self.ref.original.attempt),
                         ("FLUSHED_NOT_PUBLISHED", None))

    def test_generic_after_read_is_not_an_effect(self):
        for phase, challenge in (("before_read", p(5)), ("after_read", p(6))):
            self.assertIsNotNone(self.a.step(phase, p(2), self.ref.original.binding(),
                                            challenge, now=lambda: 4, floor=2))
        with self.assertRaisesRegex(Hold, "NO_EXACT_COMMITTED_READ"):
            committed_receipt(self.db, self.ref)
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)

    def test_unknown_read_intent_never_reissued(self):
        self.assertEqual(self.a._begin_read_effect(p(2), self.ref.original.binding(), p(5),
                                                   p(6), lambda: 3, 2), 3)
        before = self.db.read_bytes()
        with self.assertRaisesRegex(Hold, "NO_EXACT_COMMITTED_READ"):
            committed_receipt(self.db, self.ref)
        self.assertEqual(self.db.read_bytes(), before)
        self.assertEqual(os.lseek(self.fd, 0, os.SEEK_CUR), 0)

    def test_cross_attempt_epoch_context_and_lease_refused(self):
        args = self.transact()
        for field in ("attempt", "generation", "lease", "context", "digest"):
            other = replace(self.ref, original=replace(self.ref.original, **{field:p(50)}))
            with self.subTest(field=field), self.assertRaises(Hold):
                reconcile_local(**{**args, "ref":other})
        for field, value in (("epoch",p(51)), ("ticket",p(52)), ("followup",p(53)), ("floor",5)):
            with self.subTest(field=field), self.assertRaises(Hold):
                reconcile_local(**{**args, "ref":replace(self.ref, **{field:value})})

    def test_wrong_stop_header_receipt_role_or_statement_refused(self):
        args = self.transact()
        orig = self.ref.original
        for field, value in (
            ("scope",replace(self.scope, stop_status=1)),
            ("stop",self.stop[:-1]+b"x"), ("header",self.header[:-1]+b"z"),
            ("roles",replace(self.roles, observer=p(55))),
            ("raw",args["raw"][:-1]), ("writer_sig",args["reader_sig"]),
            ("reader_sig",args["observer_sig"]), ("observer_sig",args["writer_sig"]),
            ("artifact",replace(args["artifact"], volume=orig.volume, file_id=orig.file_id)),
            ("verify",lambda *_: 1), ("custody_path",self.db),
        ):
            with self.subTest(field=field), self.assertRaises(Hold):
                reconcile_local(**{**args, field:value})

    def test_corrupt_or_mismatched_custody_row_refused(self):
        args = self.transact()
        with closing(sqlite3.connect(self.cdb)) as db:
            db.execute("UPDATE intent SET reread_receipt=?", (p(40),))
            db.commit()
        with self.assertRaisesRegex(Hold, "NO_EXACT_CUSTODY_MATCH"):
            reconcile_local(**args)

    def test_missing_store_is_not_created(self):
        no_db = self.db.with_name("absent.sqlite")
        with self.assertRaises(Hold):
            committed_receipt(no_db, self.ref)
        self.assertFalse(no_db.exists())


if __name__ == "__main__":
    if sys.argv[1:] == ["--r3-e2-fixture"]:
        # Only hexadecimal fixture labels, no path, handle, key or authority input.
        broker = json.loads(sys.stdin.readline())
        if set(broker) != {*_BROKER_FIELDS, "lane"} or broker["lane"] != "Q03_FILE":
            raise SystemExit(2)
        case = OriginalCustody()
        try:
            case.setUp()
            evidence = case.broker_join(broker).for_r1(p(204), p(221))
        finally:
            if not case.doCleanups():
                raise SystemExit(3)
        print(json.dumps(evidence))
    else:
        unittest.main()
