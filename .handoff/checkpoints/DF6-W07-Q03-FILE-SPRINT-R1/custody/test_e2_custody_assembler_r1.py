"""Isolated crypto/byte fixtures. No real role, ETL, authority or Windows API."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
import unittest

from e2_custody_assembler_r1 import (
    CaptureScope, HeldOriginal, RolePins, _assemble, statement_bodies,
    writer_close_statement,
)
from file_workflow_r1 import Custody, Hold
from native_file_ports_r1 import ReceiptArtifact
from owned_writer_handoff import LocalWriterHandoff
from readback_handoff_r1 import ReaderAdmission
from test_readback_handoff_r1 import pin, signing_fixture


class AssemblerFixture(unittest.TestCase):
    def setUp(self):
        self.verify, key = signing_fixture()
        wk, self.writer_sign = key(pin("e2-fixture-writer-key"))
        ok, self.obs_sign = key(pin("e2-fixture-original-observer-key"))
        rk, self.receipt_sign = key(pin("e2-fixture-receipt-reader-key"))
        self.etl = b"not a real ETL"
        self.raw = b"synthetic separate receipt object"
        self.original = HeldOriginal(1, b"a" * 16, len(self.etl), sha256(self.etl).digest())
        self.art = ReceiptArtifact(1, b"b" * 16, len(self.raw), sha256(self.raw).digest())
        self.ctl = CaptureScope(pin("run"), pin("context"), b"s" * 16, 10, 40, 20, 30, 0)
        self.c = Custody(pin("attempt"), pin("gen"), self.art.object_pin(),
                         self.art.digest, pin("writer"), pin("reader"))
        self.roles = RolePins(self.c.writer, wk, pin("observer"), ok,
                              ReaderAdmission(self.c.reader, rk, self.ctl.context))
        self.stop = bytes(24) + self.ctl.session + bytes(80)
        self.hdr = b"x" * 56 + bytes(16) + b"y" * 208
        self.inputs = (self.ctl, self.original, self.c, self.art, self.roles,
                       self.stop, self.hdr, self.raw)
        self.bodies = statement_bodies(*self.inputs)
        self.sigs = (self.writer_sign(self.bodies[0]), self.obs_sign(self.bodies[1]),
                     self.receipt_sign(self.bodies[2]))

    def assemble(self, *, inputs=None, sigs=None, payload=None):
        return _assemble(*(self.inputs if inputs is None else inputs),
                         *(self.sigs if sigs is None else sigs),
                         BytesIO(self.etl if payload is None else payload), self.verify)

    def test_exact_separate_original_br004_and_close(self):
        self.assertEqual(len(self.assemble()), 32)

    def test_alias_detected_even_with_distinct_payloads(self):
        ins = list(self.inputs)
        ins[1] = replace(self.original, file_id=self.art.file_id)
        with self.assertRaisesRegex(Hold, "OBJECT_ALIAS"):
            self.assemble(inputs=ins)

    def test_writer_signature_not_replaceable_with_br004_signature_or_unknown_close(self):
        for sig in (self.sigs[2], b"", self.writer_sign(b"unknown-close")):
            with self.subTest(sig_size=len(sig)), self.assertRaisesRegex(Hold, "WRITER_CLOSE"):
                self.assemble(sigs=(sig, *self.sigs[1:]))

    def test_close_statement_uses_exact_native_handoff(self):
        h = LocalWriterHandoff(self.c.attempt, self.c.generation, self.c.object_pin, self.c.payload_pin)
        self.assertEqual(writer_close_statement(*self.inputs, h), self.bodies[0])
        with self.assertRaisesRegex(Hold, "LOCAL_CLOSE_HANDOFF_MISMATCH"):
            writer_close_statement(*self.inputs, replace(h, disposition="UNKNOWN"))

    def test_receipt_attestation_independent_of_raw_original_attestation(self):
        with self.assertRaisesRegex(Hold, "ORIGINAL_OBSERVATION"):
            self.assemble(sigs=(self.sigs[0], self.sigs[2], self.sigs[2]))
        with self.assertRaisesRegex(Hold, "BR004_RECEIPT"):
            self.assemble(sigs=(*self.sigs[:2], self.sigs[1]))

    def test_raw_substitutions_and_eof(self):
        for payload, code in ((b"m" * len(self.etl), "DIGEST"), (self.etl[:-1], "LENGTH"),
                              (self.etl + b"x", "LENGTH")):
            with self.subTest(payload=payload), self.assertRaisesRegex(Hold, code):
                self.assemble(payload=payload)
        with self.assertRaisesRegex(Hold, "READBACK_BYTES_MISMATCH"):
            self.assemble(inputs=(*self.inputs[:-1], b"z" * len(self.raw)))

    def test_stale_other_attempt_or_generation(self):
        for field in ("attempt", "generation"):
            ins = list(self.inputs)
            ins[2] = replace(self.c, **{field: pin("different-" + field)})
            with self.assertRaisesRegex(Hold, "WRITER_CLOSE_UNVERIFIED"):
                self.assemble(inputs=ins)

    def test_nonzero_stop_and_changed_header(self):
        ins = list(self.inputs)
        ins[0] = replace(self.ctl, stop_status=234)
        with self.assertRaisesRegex(Hold, "STOP_SCOPE"):
            self.assemble(inputs=ins)
        ins[0] = self.ctl
        ins[6] = self.hdr[:-1] + b"z"
        with self.assertRaisesRegex(Hold, "WRITER_CLOSE_UNVERIFIED"):
            self.assemble(inputs=ins)


if __name__ == "__main__":
    unittest.main(verbosity=2)
