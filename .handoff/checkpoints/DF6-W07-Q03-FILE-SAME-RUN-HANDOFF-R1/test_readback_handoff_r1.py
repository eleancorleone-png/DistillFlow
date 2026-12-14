import ctypes as c
from ctypes.util import find_library
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from file_workflow_r1 import Custody, Hold, observe_custody, provision_empty, publish_once
from native_file_ports_r1 import ReceiptArtifact
from readback_handoff_r1 import ReaderAdmission, _body, _commit, _ed25519_verify


def pin(label):
    return sha256(label.encode("ascii")).digest()


def signing_fixture():
    # Public deterministic test seeds only. No deployed key or role.
    path = find_library("sodium")
    if not path:
        raise RuntimeError("Real libsodium must be available for this test")
    dll = c.CDLL(path)
    check = _ed25519_verify(dll)
    keypair = dll.crypto_sign_seed_keypair
    keypair.argtypes = [c.c_void_p] * 3
    keypair.restype = c.c_int
    sign = dll.crypto_sign_detached
    sign.restype = c.c_int
    sign.argtypes = [c.c_void_p, c.POINTER(c.c_ulonglong), c.c_void_p, c.c_ulonglong, c.c_void_p]

    def make(seed):
        public, secret = c.create_string_buffer(32), c.create_string_buffer(64)
        if keypair(public, secret, c.create_string_buffer(seed, 32)):
            raise RuntimeError("fixture key generation failed")

        def signer(body):
            result, n = c.create_string_buffer(64), c.c_ulonglong()
            if sign(result, c.byref(n), c.create_string_buffer(body, len(body)), len(body), secret) or n.value != 64:
                raise RuntimeError("fixture signature generation failed")
            return result.raw
        return public.raw, signer
    return check, make


class CommitTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "synthetic-custody.sqlite"
        self.check, make = signing_fixture()
        pk, self.sign = make(pin("fixture seed; no real trust"))
        _, self.wrong_sign = make(pin("wrong fixture reader"))
        self.raw = b"bounded signed readback fixture; not an ETL or deployed role"
        self.art = ReceiptArtifact(37, b"a" * 16, len(self.raw), sha256(self.raw).digest())
        self.b = Custody(pin("attempt"), pin("generation"), self.art.object_pin(),
                         self.art.digest, pin("synthetic writer"), pin("synthetic reader"))
        self.adm = ReaderAdmission(self.b.reader, pk, pin("approved fixture context"))
        self.body = _body(self.adm, self.b, self.art, self.raw)
        provision_empty(self.db, "custody")
        publish_once(self.db, self.b, self.raw, lambda *_: 2)

    def assert_pending(self):
        self.assertEqual(observe_custody(self.db, self.b.attempt), ("FLUSHED_NOT_PUBLISHED", None))

    def commit(self, body=None, sig=None, *, admission=None, binding=None, artifact=None, raw=None):
        return _commit(self.db, self.adm if admission is None else admission,
                       self.b if binding is None else binding,
                       self.art if artifact is None else artifact,
                       self.body if body is None else body,
                       self.sign(self.body) if sig is None else sig,
                       self.raw if raw is None else raw, self.check)

    def test_authentic_exact_readback_correlates_then_replay_denies(self):
        proof = self.commit()
        self.assertEqual(observe_custody(self.db, self.b.attempt), ("MATCHED_READBACK", proof))
        with self.assertRaisesRegex(Hold, "CANNOT_RECONCILE"):
            self.commit()
        self.assertEqual(observe_custody(self.db, self.b.attempt), ("MATCHED_READBACK", proof))

    def test_no_key_or_context_fails_closed(self):
        for field in ("public_key", "context_pin"):
            with self.subTest(field=field), self.assertRaisesRegex(Hold, "NOT_CONFIGURED"):
                self.commit(admission=replace(self.adm, **{field: bytes(32)}))
        self.assert_pending()

    def test_wrong_signed_scope_attempt_generation_role_and_object(self):
        for field, mutation in (
            ("context", lambda: (replace(self.adm, context_pin=pin("other context")), self.b, self.art)),
            ("attempt", lambda: (self.adm, replace(self.b, attempt=pin("other attempt")), self.art)),
            ("generation", lambda: (self.adm, replace(self.b, generation=pin("other generation")), self.art)),
            ("writer", lambda: (self.adm, replace(self.b, writer=pin("other writer")), self.art)),
            ("reader", lambda: (replace(self.adm, reader=pin("other reader")),
                               replace(self.b, reader=pin("other reader")), self.art)),
            ("volume", lambda: (self.adm,
                               replace(self.b, object_pin=replace(self.art, volume=38).object_pin()),
                               replace(self.art, volume=38))),
            ("file_id", lambda: (self.adm,
                                replace(self.b, object_pin=replace(self.art, file_id=b"b"*16).object_pin()),
                                replace(self.art, file_id=b"b"*16))),
        ):
            with self.subTest(field=field):
                other = _body(*mutation(), self.raw)
                with self.assertRaisesRegex(Hold, "WRONG_READBACK_BINDING"):
                    self.commit(other, self.sign(other))
        self.assert_pending()

    def test_wrong_signature_or_modified_body_never_settles(self):
        for other in (self.wrong_sign(self.body), self.sign(self.body)[:63], bytes(64)):
            with self.subTest(signature_class=len(other)), self.assertRaisesRegex(Hold, "SIGNATURE"):
                self.commit(sig=other)
        with self.assertRaisesRegex(Hold, "WRONG_READBACK_BINDING"):
            self.commit(self.body + b"x")
        self.assert_pending()

    def test_exact_raw_bytes_and_readonly_identity_required(self):
        for candidate in (self.raw[:-1], b"Z" + self.raw[1:]):
            with self.assertRaisesRegex(Hold, "BYTES_MISMATCH"):
                self.commit(raw=candidate)
        with self.assertRaisesRegex(Hold, "UNADMITTED_RECEIPT_READER"):
            self.commit(admission=replace(self.adm, reader=self.b.writer))
        self.assert_pending()

    def test_signature_alone_cannot_create_missing_intent_or_mutate_another(self):
        wrong = replace(self.b, generation=pin("alien generation"))
        forged = _body(self.adm, wrong, self.art, self.raw)
        with self.assertRaisesRegex(Hold, "CANNOT_RECONCILE"):
            self.commit(forged, self.sign(forged), binding=wrong)
        unreserved = replace(self.b, attempt=pin("never reserved"))
        valid = _body(self.adm, unreserved, self.art, self.raw)
        with self.assertRaisesRegex(Hold, "CANNOT_RECONCILE"):
            self.commit(valid, self.sign(valid), binding=unreserved)
        self.assert_pending()
        self.assertIsNone(observe_custody(self.db, unreserved.attempt))


if __name__ == "__main__":
    unittest.main(verbosity=2)
