"""Q03 FILE evidence assembly only; never starts, signs or publishes.

External commissioning and current admissions MUST independently authenticate
the role-to-key map, scope and original/receipt object pins. This module
validates exact signed evidence supplied by those roles, not their governance.
No local status, key or test mode can substitute for an admitted proof.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest
from typing import BinaryIO
import ctypes as c

from file_workflow_r1 import Hold
from owned_writer_handoff import LocalWriterHandoff
from native_file_ports_r1 import ReceiptArtifact, _SODIUM, _pinned_module, _prototype, _windows
from readback_handoff_r1 import ReaderAdmission, _body as br004_reader_body, _ed25519_verify

_SCOPE = b"DF.W07.Q03.FILE.E2.CUSTODY.R1\0"
_CLOSE = b"DF.W07.Q03.FILE.E2.WRITER_CLOSED.R1\0"
_ORIG = b"DF.W07.Q03.FILE.E2.ORIGINAL_READ.R1\0"
_RESULT = b"DF.W07.Q03.FILE.E2.ASSEMBLED.R1\0"
_BLOCK = 1 << 20


def _fixed(value, count, *, nonzero=True):
    if type(value) is not bytes or len(value) != count or (nonzero and not any(value)):
        raise Hold("E2_MALFORMED_OR_MISSING_BINDING")
    return value


def _u64(value):
    if type(value) is not int or not 0 < value <= ((1 << 64) - 1):
        raise Hold("E2_MALFORMED_OR_MISSING_BINDING")
    return value.to_bytes(8, "big")


@dataclass(frozen=True)
class HeldOriginal:
    volume: int
    file_id: bytes
    count: int
    digest: bytes

    def object_bytes(self):
        return _u64(self.volume) + _fixed(self.file_id, 16)

    def fields(self):
        return self.object_bytes() + _u64(self.count) + _fixed(self.digest, 32)


@dataclass(frozen=True)
class CaptureScope:
    # run is the externally pinned E2 contract/host/boot/warrant/attempt digest.
    run: bytes
    context: bytes
    session: bytes
    qpc_begin: int
    qpc_end: int
    before_stop: int
    after_stop: int
    stop_status: int

    def fields(self, stop, header):
        vals = tuple(_u64(x) for x in
                     (self.qpc_begin, self.qpc_end, self.before_stop, self.after_stop))
        if (type(self.stop_status) is not int or self.stop_status != 0 or
                not self.qpc_begin <= self.before_stop < self.after_stop <= self.qpc_end or
                self.qpc_end > ((1 << 63) - 1)):
            raise Hold("E2_STOP_SCOPE_NOT_ELIGIBLE")
        _fixed(stop, 120)
        _fixed(header, 280)
        session = _fixed(self.session, 16)
        if stop[24:40] != session or any(header[56:72]):
            raise Hold("E2_STOP_SESSION_OR_HEADER_POINTERS_MISMATCH")
        return (_fixed(self.run, 32) + _fixed(self.context, 32) + session +
                b"".join(vals) + sha256(stop).digest() + sha256(header).digest())


@dataclass(frozen=True)
class RolePins:
    writer: bytes
    writer_key: bytes
    observer: bytes
    observer_key: bytes
    receipt_reader: ReaderAdmission


def statement_bodies(scope, original, custody, artifact, roles, stop, header, receipt_raw):
    """Canonical signing inputs; no authorization, signature or fresh claims."""
    attempt, generation, _, _, writer, _ = custody.fields()
    reader, reader_key, context = roles.receipt_reader.fields()
    observer = _fixed(roles.observer, 32)
    writer_key, observer_key = _fixed(roles.writer_key, 32), _fixed(roles.observer_key, 32)
    if (writer != _fixed(roles.writer, 32) or context != scope.context or
            writer in (observer, reader) or writer_key in (observer_key, reader_key) or
            ((observer == reader) != (observer_key == reader_key))):
        raise Hold("E2_CUSTODY_ROLE_OR_CONTEXT_COLLISION")
    br = br004_reader_body(roles.receipt_reader, custody, artifact, receipt_raw)
    artifact_obj = _u64(artifact.volume) + _fixed(artifact.file_id, 16)
    if original.object_bytes() == artifact_obj:
        raise Hold("E2_ORIGINAL_AND_RECEIPT_OBJECT_ALIAS")
    common = (_SCOPE + scope.fields(stop, header) + attempt + generation +
              original.fields() + sha256(br).digest() +
              writer_key + observer + observer_key + reader_key)
    return _CLOSE + common, _ORIG + common, br



def writer_close_statement(scope, original, custody, artifact, roles, stop, header,
                           receipt_raw, handoff: LocalWriterHandoff) -> bytes:
    """Prepare an unsigned statement after the existing owned-writer handoff.

    Only the independently admitted writer-close role can attest that this was
    its native flush-and-close result. Neither this helper nor the dataclass
    transforms a local assertion, journal state, or BR004 read into proof.
    """
    if (type(handoff) is not LocalWriterHandoff or
            handoff.disposition != "FLUSHED_CLOSED_LOCAL_ONLY" or
            (handoff.attempt, handoff.generation, handoff.receipt_object_pin, handoff.payload_pin)
            != (custody.attempt, custody.generation, custody.object_pin, custody.payload_pin)):
        raise Hold("E2_LOCAL_CLOSE_HANDOFF_MISMATCH")
    close, _, _ = statement_bodies(scope, original, custody, artifact, roles,
                                   stop, header, receipt_raw)
    return close


def _exact_original(reader: BinaryIO, original: HeldOriginal):
    """Stream a held, independently admitted original from offset zero to EOF."""
    count = original.count
    digest = sha256()
    try:
        while count:
            chunk = reader.read(min(count, _BLOCK))
            if type(chunk) is not bytes or not 0 < len(chunk) <= min(count, _BLOCK):
                raise Hold("E2_ORIGINAL_LENGTH_MISMATCH")
            digest.update(chunk)
            count -= len(chunk)
        if reader.read(1) != b"":
            raise Hold("E2_ORIGINAL_LENGTH_MISMATCH")
    except (OSError, ValueError, AttributeError) as error:
        raise Hold("E2_ORIGINAL_READ_UNVERIFIED") from error
    if not compare_digest(digest.digest(), original.digest):
        raise Hold("E2_ORIGINAL_DIGEST_MISMATCH")


def _verified_statements(scope, original, custody, artifact, roles, stop, header,
                         receipt_raw, writer_close_sig, original_read_sig, br004_sig, verify):
    close, observed, br = statement_bodies(scope, original, custody, artifact, roles,
                                           stop, header, receipt_raw)
    rows = ((close, writer_close_sig, roles.writer_key, "E2_WRITER_CLOSE_UNVERIFIED"),
            (observed, original_read_sig, roles.observer_key, "E2_ORIGINAL_OBSERVATION_UNVERIFIED"),
            (br, br004_sig, roles.receipt_reader.public_key, "E2_BR004_RECEIPT_UNVERIFIED"))
    for body, sig, key, error in rows:
        if type(sig) is not bytes or len(sig) != 64 or verify(body, sig, key) is not True:
            raise Hold(error)
    return rows


def _assembled_digest(rows):
    # A digest for the admitted evidence bundle, NOT E2 reconciliation, authority,
    # qualification, original retention, or a replacement for signed originals.
    return sha256(_RESULT + b"".join(sha256(body + sig).digest()
                                     for body, sig, _, _ in rows)).digest()


def _assemble(scope, original, custody, artifact, roles, stop, header,
              receipt_raw, writer_close_sig, original_read_sig, br004_sig,
              held_original_stream, verify):
    rows = _verified_statements(scope, original, custody, artifact, roles, stop, header,
                                receipt_raw, writer_close_sig, original_read_sig, br004_sig, verify)
    _exact_original(held_original_stream, original)
    return _assembled_digest(rows)


class CustodyAssembler:
    """Entrypoint for an isolated committer with pinned existing libsodium."""
    def __init__(self, protected_install):
        kernel = _windows()
        loaded = _prototype(kernel, "GetModuleHandleW", c.c_void_p, [c.c_wchar_p])
        if loaded(_SODIUM[0]):
            raise Hold("UNEXPECTED_PRELOADED_VERIFIER_DEPENDENCY")
        self._sodium = _pinned_module(protected_install, _SODIUM)
        if loaded(_SODIUM[0]) != self._sodium._handle:
            raise Hold("VERIFIER_DEPENDENCY_MISMATCH")
        self._verify = _ed25519_verify(self._sodium)

    def assemble(self, scope: CaptureScope, original: HeldOriginal, custody,
                 artifact: ReceiptArtifact, roles: RolePins, stop: bytes,
                 header: bytes, receipt_raw: bytes, writer_close_sig: bytes,
                 original_read_sig: bytes, br004_sig: bytes,
                 held_original_stream: BinaryIO) -> bytes:
        return _assemble(scope, original, custody, artifact, roles, stop, header,
                         receipt_raw, writer_close_sig, original_read_sig, br004_sig,
                         held_original_stream, self._verify)
