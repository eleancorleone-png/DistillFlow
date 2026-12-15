"""FILE R24. Isolated E2 committer; never an issuer, broker or terminal signer.

The independently admitted launcher supplies the installation, the complete
positive-handoff binding, a protected non-rollback journal and the real
effect-order authority.  These inputs must NOT be filled from a request.
A durable local reservation prevents repeats with the same intact journal;
it cannot establish administrative independence or defeat journal rollback.
"""
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from io import FileIO
from pathlib import Path
import sqlite3

from file_workflow_r1 import Hold, _connection
from file_original_custody import (FileEnrollment, ReadReference, OriginalReadPin,
                                   RolePins, original_context, pin, assemble_retained_once)
from file_positive_r15 import PositiveHandoff, _positive
from file_authority_snapshot import scope_pin
from file_e2_native_b23 import NativeE2B23, Current
from native_file_ports_r1 import ReceiptArtifact, _SODIUM
from readback_handoff_r1 import ReaderAdmission

_APP = 0x46443234
_DOMAIN = b"DF.W07.Q03.FILE.POSITIVE.E2.DELIVERY.R24\0"


@dataclass(frozen=True)
class Admission:
    enrollment: FileEnrollment
    roles: RolePins
    returned_pin: bytes
    original_binding: bytes
    receipt_object: bytes
    receipt_digest: bytes
    journal_id: bytes
    b23_sha256: str

    def digest(self):
        e, roles = self.enrollment, self.roles
        if (type(e) is not FileEnrollment or type(roles) is not RolePins
                or type(roles.receipt_reader) is not ReaderAdmission
                or type(self.b23_sha256) is not str or len(self.b23_sha256) != 64
                or any(x not in "0123456789abcdef" for x in self.b23_sha256)):
            raise Hold("R24_ADMISSION_CONFIGURATION")
        fields = (scope_pin(e), roles.writer, roles.writer_key, roles.observer,
                  roles.observer_key, *roles.receipt_reader.fields(), self.returned_pin,
                  self.original_binding, self.receipt_object, self.receipt_digest,
                  self.journal_id, bytes.fromhex(self.b23_sha256), bytes.fromhex(_SODIUM[1]))
        if not all(map(pin, fields)):
            raise Hold("R24_ADMISSION_PIN")
        return sha256(_DOMAIN + b"".join(fields)).digest()


def _path(value):
    path = Path(value)
    if not path.is_absolute() or path.resolve(strict=True) != path:
        raise Hold("R24_EXACT_STORE_REQUIRED")
    return path


def provision_delivery(path, journal_id):
    """Offline, one new private committer DB. No reset, migration or replacement."""
    p = Path(path)
    if not pin(journal_id) or not p.is_absolute() or p.parent.resolve(strict=True) != p.parent:
        raise Hold("R24_PROVISION_CONFIG")
    with p.open("xb"):
        pass
    with _connection(p, False) as db:
        if db.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
            raise Hold("R24_JOURNAL_MODE")
        db.execute("BEGIN IMMEDIATE")
        db.execute("PRAGMA application_id=" + str(_APP))
        db.execute("CREATE TABLE identity(id INTEGER PRIMARY KEY CHECK(id=1), journal BLOB NOT NULL)")
        db.execute("INSERT INTO identity VALUES(1,?)", (journal_id,))
        db.execute("""CREATE TABLE delivery(
            attempt BLOB NOT NULL PRIMARY KEY, admission BLOB NOT NULL,
            outcome TEXT NOT NULL CHECK(outcome IN ('SPENT','ASSEMBLED_LOCAL')),
            bundle BLOB, carrier_digest BLOB)""")
        db.execute("COMMIT")


@contextmanager
def _journal(path, journal_id, *, ro=False):
    try:
        with _connection(_path(path), ro) as db:
            db.execute("BEGIN" if ro else "BEGIN IMMEDIATE")
            if (db.execute("PRAGMA application_id").fetchone() != (_APP,)
                    or db.execute("PRAGMA journal_mode").fetchone() != ("delete",)
                    or db.execute("SELECT id,journal FROM identity LIMIT 2").fetchall() != [(1,journal_id)]):
                raise Hold("R24_WRONG_JOURNAL")
            yield db
            db.execute("COMMIT")
    except (sqlite3.Error, OSError) as exc:
        raise Hold("R24_JOURNAL_UNKNOWN_NO_RETRY") from exc


def inspect_delivery(path, approved):
    """Read only; neither absence nor a completion row permits an execution."""
    if type(approved) is not Admission:
        raise Hold("R24_UNCONFIGURED")
    binding = approved.digest()
    with _journal(path, approved.journal_id, ro=True) as db:
        rows = db.execute("""SELECT admission,outcome,bundle,carrier_digest FROM delivery
            WHERE attempt=? LIMIT 2""", (approved.enrollment.attempt,)).fetchall()
    if not rows:
        return "UNOBSERVED_NOT_AUTHORITY", None, None
    if len(rows) != 1 or rows[0][0] != binding:
        raise Hold("R24_RECOVERY_SCOPE_CONFLICT")
    _, outcome, bundle, carrier_digest = rows[0]
    if (outcome, bundle, carrier_digest) == ("SPENT", None, None):
        return "UNKNOWN_NO_RETRY", None, None
    if outcome != "ASSEMBLED_LOCAL" or not pin(bundle) or not pin(carrier_digest):
        raise Hold("R24_RECOVERY_INCONSISTENT")
    return outcome, bundle, carrier_digest


def _reserve(path, journal_id, attempt, binding):
    with _journal(path, journal_id) as db:
        if db.execute("SELECT 1 FROM delivery WHERE attempt=?", (attempt,)).fetchone():
            raise Hold("R24_ALREADY_SPENT_NO_RETRY")
        db.execute("INSERT INTO delivery VALUES(?,?,'SPENT',NULL,NULL)", (attempt,binding))


def deliver_positive_once(owned_stream, *, approved, protected_install, journal,
                          ordered_authority, handoff, authority_path, custody_path,
                          ref, artifact, raw, writer_sig, observer_sig, reader_sig):
    """Use once in a fresh committer process. No signer, fallback or recovery retry.

    ordered_authority must be a separately qualified effect-order port, NOT
    a grant bit, a local ordinal or an AuthoritySnapshot. It receives each
    native B23 phase, the complete 160B plan and the admitted run context.
    Transfer one owned stream on entry. Return (FileAssembly, R15 carrier)
    only after successful close and durable local recording. Forward to the
    separately admitted R16 verifier; this call grants no release.
    """
    if type(owned_stream) is not FileIO or owned_stream.closed or not owned_stream.closefd:
        raise Hold("OWNED_UNBUFFERED_ORIGINAL_REQUIRED")
    transferred = False
    try:
        if (type(approved) is not Admission or not callable(ordered_authority)
                or type(handoff) is not PositiveHandoff or type(ref) is not ReadReference
                or type(ref.original) is not OriginalReadPin or type(artifact) is not ReceiptArtifact
                or type(raw) is not bytes or any(type(s) is not bytes or len(s) != 64
                    for s in (writer_sig,observer_sig,reader_sig))):
            raise Hold("R24_UNCONFIGURED")
        binding = approved.digest()
        e, note = approved.enrollment, handoff.retained
        _positive(note)
        scope = note.capture()
        if (e != note.enrollment or note.returned_pin() != approved.returned_pin
                or not pin(handoff.original_binding) or handoff.original_binding != approved.original_binding
                or ref.original.binding() != approved.original_binding
                or ref.original.context != original_context(scope, approved.roles,
                                                            note.stop.properties, note.header)
                or (artifact.object_pin(), artifact.digest) != (approved.receipt_object, approved.receipt_digest)
                or artifact.count != len(raw) or sha256(raw).digest() != approved.receipt_digest):
            raise Hold("R24_ADMISSION_MISMATCH")
        path, authority, custody = map(_path, (journal, authority_path, custody_path))
        if path.samefile(authority) or path.samefile(custody) or authority.samefile(custody):
            raise Hold("R24_STORE_ALIAS")
        context = (e.run, e.context, approved.returned_pin)
        observer = NativeE2B23(protected_install, approved.b23_sha256, context, ordered_authority)
        _reserve(path, approved.journal_id, e.attempt, binding)
        # R23 consumes the transfer even on a refused original or close error.
        transferred = True
        assembly = assemble_retained_once(owned_stream, protected_install, authority, custody,
            ref, scope, approved.roles, note.stop.properties, note.header, artifact,
            raw, writer_sig, observer_sig, reader_sig, admitted=e, retained=note,
            authenticated_returned_pin=approved.returned_pin, observer_b23=observer)
        carrier = handoff.carrier(assembly, authenticated_returned_pin=approved.returned_pin)
        digest = sha256(carrier.encode("ascii")).digest()
        with _journal(path, approved.journal_id) as db:
            if db.execute("""UPDATE delivery SET outcome='ASSEMBLED_LOCAL',bundle=?,carrier_digest=?
                WHERE attempt=? AND admission=? AND outcome='SPENT'
                AND bundle IS NULL AND carrier_digest IS NULL""",
                (assembly.bundle,digest,e.attempt,binding)).rowcount != 1:
                raise Hold("R24_RESERVATION_CHANGED_NO_RETRY")
        return assembly, carrier
    except Hold:
        raise
    except Exception as exc:
        raise Hold("R24_DELIVERY_UNKNOWN_NO_RETRY") from exc
    finally:
        if not transferred:
            try:
                owned_stream.close()
            except Exception as exc:
                raise Hold("R24_DELIVERY_CLOSE_UNKNOWN_NO_RETRY") from exc
