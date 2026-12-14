"""Exact FILE receipt readback handoff (candidate; no deployed authority).

BR004 reads an already-held receipt object, BR003 correlates the observation
with its reserved durable intent. This adapter binds those two operations to
a detached Ed25519 signature under a separately admitted reader key. It
does not read ETL, authorize a run, sign, or prove administrative independence.
All absolute install/DB paths, handles and admission pins are supplied by
already-admitted roles, never by the received proof or a local default.
"""
from __future__ import annotations

import ctypes as c
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest

from file_workflow_r1 import Custody, Hold, reconcile_readback
from native_file_ports_r1 import (
    ReadbackPort, ReceiptArtifact, _SODIUM, _pinned_module, _prototype, _windows,
)

_DOMAIN = b"DF.W07.Q03.FILE.ARCHIVE_READBACK.R1\0"
_PROOF_DOMAIN = b"DF.W07.Q03.FILE.ARCHIVE_READBACK_PROOF.R1\0"


def _pin(raw: bytes) -> bytes:
    if type(raw) is not bytes or len(raw) != 32 or not any(raw):
        raise Hold("READBACK_READER_OR_CONTEXT_NOT_CONFIGURED")
    return raw


@dataclass(frozen=True)
class ReaderAdmission:
    """Inputs from a separately approved current reader enrollment.

    context_pin covers the exact admission scope (including host/boot,
    contract/candidate, and commissioning/revocation cut). The caller must
    independently verify that cut and key-to-reader enrollment at use. A hash
    is not proof of those checks. No key or authorization is derived here.
    """
    reader: bytes
    public_key: bytes
    context_pin: bytes

    def fields(self) -> tuple[bytes, bytes, bytes]:
        return _pin(self.reader), _pin(self.public_key), _pin(self.context_pin)


def _body(admission: ReaderAdmission, binding: Custody,
          artifact: ReceiptArtifact, raw: bytes) -> bytes:
    reader, key, context = admission.fields()
    attempt, generation, object_pin, payload_pin, writer, intended_reader = binding.fields()
    if not compare_digest(reader, intended_reader):
        raise Hold("UNADMITTED_RECEIPT_READER")
    if (not compare_digest(artifact.object_pin(), object_pin) or
            not compare_digest(artifact.digest, payload_pin)):
        raise Hold("WRONG_RESERVED_RECEIPT_OBJECT")
    if (type(raw) is not bytes or len(raw) != artifact.count or
            not compare_digest(sha256(raw).digest(), payload_pin)):
        raise Hold("READBACK_BYTES_MISMATCH")
    return b"".join((_DOMAIN, context, key, attempt, generation, writer, reader,
                     object_pin, payload_pin, artifact.volume.to_bytes(8, "big"),
                     artifact.file_id, artifact.count.to_bytes(4, "big")))


def read_for_external_signature(protected_install, admission: ReaderAdmission,
                                binding: Custody, artifact: ReceiptArtifact,
                                held_reader: int) -> tuple[bytes, bytes]:
    """Reader role; (canonical body, exact bytes) after BR004 succeeds.

    This function neither opens a path to the receipt nor signs the body.
    The separately governed reader signer, not this adapter, must adopt and
    independently authorize the exact operation and its provenance.
    """
    reader, _, _ = admission.fields()
    binding.fields()
    if not compare_digest(reader, binding.reader):
        raise Hold("UNADMITTED_RECEIPT_READER")
    raw = ReadbackPort(protected_install).read_exact(binding, artifact, held_reader)
    return _body(admission, binding, artifact, raw), raw


def _ed25519_verify(dll):
    init = _prototype(dll, "sodium_init", c.c_int, [])
    verify = _prototype(dll, "crypto_sign_verify_detached", c.c_int,
                        [c.c_void_p, c.c_void_p, c.c_ulonglong, c.c_void_p])
    if init() < 0:
        raise Hold("READBACK_CRYPTO_INIT_FAILED")

    def check(body, signature, key):
        return verify(c.create_string_buffer(signature, 64),
                      c.create_string_buffer(body, len(body)), len(body),
                      c.create_string_buffer(key, 32)) == 0
    return check


def _commit(journal, admission: ReaderAdmission, binding: Custody,
            artifact: ReceiptArtifact, body: bytes, signature: bytes,
            raw: bytes, verify) -> bytes:
    expected = _body(admission, binding, artifact, raw)
    if (type(body) is not bytes or len(body) != len(expected) or
            not compare_digest(body, expected)):
        raise Hold("WRONG_READBACK_BINDING")
    if (type(signature) is not bytes or len(signature) != 64 or
            verify(body, signature, admission.public_key) is not True):
        raise Hold("READBACK_SIGNATURE_NOT_VERIFIED")
    # The journal stores the hash; archive the original independently.
    proof_pin = sha256(_PROOF_DOMAIN + body + signature).digest()
    reconcile_readback(journal, binding, admission.reader, proof_pin, raw)
    return proof_pin


class ReadbackCommitter:
    """Committer role; never opens an original or invokes the writer."""

    def __init__(self, protected_install, admission: ReaderAdmission):
        admission.fields()
        self._admission = admission
        k = _windows()
        loaded = _prototype(k, "GetModuleHandleW", c.c_void_p, [c.c_wchar_p])
        if loaded(_SODIUM[0]):
            raise Hold("UNEXPECTED_PRELOADED_VERIFIER_DEPENDENCY")
        # Existing BR004 approved image and path/hash policy; the install must
        # itself be protected. A fresh committer process loads its own image.
        self._sodium = _pinned_module(protected_install, _SODIUM)
        if loaded(_SODIUM[0]) != self._sodium._handle:
            raise Hold("VERIFIER_DEPENDENCY_MISMATCH")
        self._verify = _ed25519_verify(self._sodium)

    def correlate(self, journal, binding: Custody, artifact: ReceiptArtifact,
                  body: bytes, signature: bytes, raw: bytes) -> bytes:
        return _commit(journal, self._admission, binding, artifact,
                       body, signature, raw, self._verify)
