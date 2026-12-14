"""Q03 FILE effect / BR003 receipt handoff and read-only correlation.

Load alongside the pinned BR003, BR004, same-run handoff and E2 custody
modules. Supply only independently resolved stores, role pins, native
snapshots and verifier. Only flush_committed_once sends an owned write;
nothing here opens an ETL or establishes authority or acceptance.
"""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import sqlite3

from file_authority_order import pin, tick
from file_original_effect import OriginalReadPin
from file_workflow_r1 import Custody, Hold, _connection, _db
from native_file_ports_r1 import ReceiptArtifact
from readback_handoff_r1 import ReaderAdmission, _PROOF_DOMAIN
from e2_custody_assembler_r1 import CaptureScope, HeldOriginal, RolePins, statement_bodies


@dataclass(frozen=True)
class ReadReference:
    original: OriginalReadPin
    epoch: bytes
    ticket: bytes
    followup: bytes
    floor: int


def original_context(scope, roles, stop, header):
    """Bind the original read to the E2 snapshot and exact enrolled roles.

    The caller still authenticates the inputs and checks the frozen E2 profile.
    """
    if (type(scope) is not CaptureScope or type(roles) is not RolePins
            or type(roles.receipt_reader) is not ReaderAdmission):
        raise Hold("MISSING_CAPTURE_OR_ROLES")
    reader, key, context = roles.receipt_reader.fields()
    role_pins = (roles.writer, roles.writer_key, roles.observer, roles.observer_key, reader, key)
    if (not all(map(pin, role_pins)) or context != scope.context
            or roles.writer in (roles.observer, reader)
            or roles.writer_key in (roles.observer_key, key)
            or (roles.observer == reader) != (roles.observer_key == key)):
        raise Hold("MISMATCHED_ROLE_CONTEXT")
    return sha256(b"DF.W07.Q03.FILE.LOCAL_CONTEXT.R1\0" + scope.fields(stop, header)
                  + b"".join(role_pins)).digest()


def committed_receipt(authority_path, ref):
    """Return the deterministic *local* receipt bytes for one committed read.

    An ordinal alone, or generic phase transitions without a read intent,
    cannot produce this payload. A fresh lookup never reissues an effect.
    """
    if (type(ref) is not ReadReference or type(ref.original) is not OriginalReadPin
            or not all(map(pin, (ref.ticket, ref.epoch, ref.followup))) or not tick(ref.floor)):
        raise Hold("BAD_READ_REFERENCE")
    try:
        binding = ref.original.binding()
    except ValueError as error:
        raise Hold("BAD_ORIGINAL_PIN") from error
    try:
        with _connection(authority_path, True) as db:
            rows = db.execute("""
                SELECT a.epoch, a.ordinal, g.binding, g.phase, i.followup,
                       r.binding, r.size, r.sha256
                  FROM anchor a JOIN grants g ON g.ticket=?
                  JOIN effect_intent i ON i.ticket=g.ticket
                  JOIN seen s ON s.challenge=i.followup
                  JOIN verified_read r ON r.ticket=g.ticket
                 WHERE a.id=1 LIMIT 2
            """, (ref.ticket,)).fetchall()
    except sqlite3.Error as error:
        raise Hold("LOCAL_READ_UNAVAILABLE") from error
    if (len(rows) != 1 or rows[0][0] != ref.epoch or not tick(rows[0][1])
            or rows[0][1] < max(4, ref.floor)
            or type(rows[0][3]) is not int or type(rows[0][6]) is not int
            or rows[0][2:] != (binding, 3, ref.followup, binding,
                                ref.original.size, ref.original.digest)):
        raise Hold("NO_EXACT_COMMITTED_READ")
    return b"DF.W07.Q03.FILE.LOCAL_READ.R1\0" + ref.epoch + ref.ticket + ref.followup + binding


def receipt_binding(ref, raw, artifact, roles, *, authority_path, scope, stop, header):
    """Bind only the exact local effect and independently admitted context.

    This check must run *before* BR003 reserves its one-shot writer intent,
    and again for read-only reconciliation. A self-consistent payload and
    artifact hash alone do not establish a committed read.
    """
    if type(raw) is not bytes or committed_receipt(authority_path, ref) != raw:
        raise Hold("WRONG_EFFECT_RECEIPT")
    orig = ref.original
    if orig.context != original_context(scope, roles, stop, header):
        raise Hold("WRONG_READ_CONTEXT")
    if (type(artifact) is not ReceiptArtifact
            or artifact.count != len(raw) or artifact.digest != sha256(raw).digest()
            or (artifact.volume, artifact.file_id) == (orig.volume, orig.file_id)):
        raise Hold("RECEIPT_MISMATCH_OR_ORIGINAL_ALIAS")
    custody = Custody(orig.attempt, orig.generation, artifact.object_pin(),
                      artifact.digest, roles.writer, roles.receipt_reader.reader)
    custody.fields()
    return custody


def _require_separate_stores(authority_path, custody_path):
    try:
        if Path(authority_path).samefile(custody_path):
            raise Hold("STORE_ALIAS")
    except OSError as error:
        raise Hold("STORE_UNAVAILABLE") from error


def flush_committed_once(owned_writer, authority_path, custody_path, ref,
                         scope, roles, stop, header, artifact, raw):
    """Take an admitted exclusive WriterHandoffPort transfer, never a path to an ETL.

    Failed preparation abandons that transfer once without touching the
    custody intent. After dispatch the existing owned writer closes it, even
    on failure. Never reinterpret an ambiguous write/close as a retry.
    """
    try:
        _require_separate_stores(authority_path, custody_path)
        binding = receipt_binding(ref, raw, artifact, roles, authority_path=authority_path,
                                  scope=scope, stop=stop, header=header)
    except BaseException:
        owned_writer.abandon()
        raise
    handoff = owned_writer.flush_and_close(custody_path, binding, artifact, raw)
    return binding, handoff


def reconcile_local(authority_path, custody_path, ref, scope, roles, stop, header,
                    artifact, raw, writer_sig, observer_sig, reader_sig, *, verify):
    """Read-only comparison; no retry, ETL read, signing, publication or release.

    A match is not the E2 assembler's complete original-stream verification.
    The verifier and detached statements come from separately admitted roles.
    """
    if not callable(verify) or type(raw) is not bytes or len(raw) > 4*1024*1024:
        raise Hold("MISSING_RECEIPT_OR_VERIFIER")
    _require_separate_stores(authority_path, custody_path)
    binding = receipt_binding(ref, raw, artifact, roles, authority_path=authority_path,
                              scope=scope, stop=stop, header=header)
    orig = ref.original
    original = HeldOriginal(orig.volume, orig.file_id, orig.size, orig.digest)
    bodies = statement_bodies(scope, original, binding, artifact, roles, stop, header, raw)
    for body, sig, key in zip(bodies, (writer_sig, observer_sig, reader_sig),
                              (roles.writer_key, roles.observer_key, roles.receipt_reader.public_key)):
        try:
            if type(sig) is not bytes or len(sig) != 64 or verify(body, sig, key) is not True:
                raise Hold("UNVERIFIED_STATEMENT")
        except Exception as error:
            raise Hold("UNVERIFIED_STATEMENT") from error
    proof = sha256(_PROOF_DOMAIN + bodies[2] + reader_sig).digest()
    with _db(custody_path, "custody", ro=True) as db:
        rows = db.execute("""
            SELECT attempt,generation,object_pin,payload_pin,writer,reader,state,reread_receipt
              FROM intent WHERE attempt=? LIMIT 2
        """, (orig.attempt,)).fetchall()
    if rows != [(*binding.fields(), "MATCHED_READBACK", proof)]:
        raise Hold("NO_EXACT_CUSTODY_MATCH")
    return "LOCAL_CORRELATION_ONLY"
