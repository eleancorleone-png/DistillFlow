"""FILE terminal ports over two independently admitted held original records.

Use only in the isolated protected verifier. This component opens no path,
chooses no key or issuer, signs nothing and cannot access an R1 journal.
A dedicated held file per role and its separately supplied detached proof
are required. Stable objects, OS access rights and independent governance
are installation requirements, not properties inferred from Python modes.
"""
from dataclasses import dataclass
from hmac import compare_digest
from io import FileIO
import os
from threading import Lock

from e2_custody_assembler_r1 import HeldOriginal, _exact_original
from file_authority_snapshot import AuthoritySnapshot, object_identity
from file_terminal_r1 import FileAssembly, FileEnrollment, Proof, statement
from file_workflow_r1 import Hold


@dataclass(frozen=True)
class HeldRecord:
    # Out-of-band authenticated ID and size. The raw record digest is the
    # Role.original in the approved cut, not the hash of the proof envelope.
    stream: FileIO
    object_id: tuple
    count: int
    proof: Proof


def _object_bytes(identity):
    if type(identity) is not tuple or len(identity) != 2:
        raise Hold("FILE_CUSTODY_MISSING_ID")
    volume, identifier = identity
    if os.name != "nt" and type(identifier) is int and 0 < identifier < 2**128:
        # Match the existing POSIX ordinary-file fixture's inode representation.
        identifier = identifier.to_bytes(16, "big")
    if (type(volume) is not int or not 0 < volume < 2**64
            or type(identifier) is not bytes or len(identifier) != 16 or not any(identifier)):
        raise Hold("FILE_CUSTODY_MISSING_ID")
    return volume, identifier


def _assert_held(record, position):
    stream = record.stream
    if (type(record.count) is not int or not 0 < record.count < 2**63
            or object_identity(stream) != record.object_id
            or os.fstat(stream.fileno()).st_size != record.count or stream.tell() != position):
        raise Hold("FILE_CUSTODY_OBJECT_DRIFT")


class _HeldPorts:
    def __init__(self, snapshot, records):
        self._snapshot = snapshot
        self._records = records
        self._index = 0

    def prepare(self, assembly):
        if type(assembly) is not FileAssembly or type(assembly.enrollment) is not FileEnrollment:
            raise Hold("FILE_CUSTODY_MISSING_ENROLLMENT")
        e = assembly.enrollment
        e.check()
        # No role, current source or E2 original may serve as a second object.
        ids = tuple(map(_object_bytes, (*self._snapshot.source_ids,
                                        *(r.object_id for r in self._records))))
        if len({*ids, (e.volume, e.file_id)}) != 5:
            raise Hold("FILE_CUSTODY_ALIAS")
        # A missing or misrouted detached statement must not spend either read.
        # Shape checks are not signature verification; the existing protected
        # verifier still validates both signatures under the admitted cut.
        for i, record in enumerate(self._records):
            proof = record.proof
            if (type(proof) is not Proof or type(proof.statement) is not bytes
                    or type(proof.signature) is not bytes or len(proof.signature) != 64
                    or not compare_digest(proof.statement,
                                          statement(assembly, self._snapshot.admitted_cut, bool(i)))):
                raise Hold("FILE_CUSTODY_MISSING_OR_WRONG_PROOF")
        for record in self._records:
            _assert_held(record, 0)

    def _consume(self, index, role):
        if self._index != index:
            raise Hold("FILE_CUSTODY_ORDER")
        self._index += 1
        record = self._records[index]
        _assert_held(record, 0)
        original = HeldOriginal(*_object_bytes(record.object_id), record.count, role.original)
        # Reuse the frozen streaming digest + exact EOF check. The verifier
        # then checks the detached statement including BOTH role digests,
        # their independently enrolled keys, the current cut and E2 assembly.
        _exact_original(record.stream, original)
        _assert_held(record, record.count)
        return record.proof

    def terminal(self):
        return self._consume(0, self._snapshot.admitted_cut.terminal)

    def readback(self):
        return self._consume(1, self._snapshot.admitted_cut.readback)

    def finish(self):
        if self._index != 2:
            raise Hold("FILE_CUSTODY_INCOMPLETE")
        for record in self._records:
            _assert_held(record, record.count)


class HeldCustody:
    """One transfer per verifier operation; acquire no stream through a path.

    Ownership transfers together on successful construction. Invalid wrappers,
    borrowed or duplicate descriptors are refused before transfer. Keep the
    AuthoritySnapshot and its handles under separate ownership. A new
    *independently admitted* pair and snapshot are needed for confirmation,
    never as a fallback or retry after an uncertain observation.
    """
    def __init__(self, terminal: HeldRecord, readback: HeldRecord):
        records = terminal, readback
        for record in records:
            if (type(record) is not HeldRecord or type(record.stream) is not FileIO
                    or record.stream.closed or not record.stream.closefd):
                raise Hold("FILE_CUSTODY_OWNED_TRANSFERS_REQUIRED")
        if terminal.stream.fileno() == readback.stream.fileno():
            raise Hold("FILE_CUSTODY_DUPLICATE_DESCRIPTOR")
        self._records = records
        self._lock = Lock()

    def _take(self):
        with self._lock:
            records, self._records = self._records, None
        if records is None:
            raise Hold("FILE_CUSTODY_CONSUMED")
        return records

    @staticmethod
    def _close(records):
        uncertain = False
        for record in records:
            try:
                record.stream.close()
                if not record.stream.closed:
                    uncertain = True
            except Exception:
                uncertain = True
        if uncertain:
            raise Hold("FILE_CUSTODY_CLOSE_UNKNOWN_NO_RETRY")

    def abandon(self):
        """Dispose an unused pair without querying any authority or source."""
        self._close(self._take())

    def _run(self, snapshot, assembly, confirm, candidate):
        records = self._take()
        try:
            if type(snapshot) is not AuthoritySnapshot:
                raise Hold("FILE_CUSTODY_CURRENT_NOT_BOUND")
            ports = _HeldPorts(snapshot, records)
            verifier = snapshot.terminal_verifier(ports)
            ports.prepare(assembly)
            if confirm:
                result = verifier.confirm_once(assembly, candidate)
                if result is not True:
                    return False
            else:
                result = verifier.verify_once(assembly)
            ports.finish()
            return result
        except Hold:
            raise
        except Exception:
            raise Hold("FILE_CUSTODY_UNKNOWN_NO_RETRY") from None
        finally:
            self._close(records)

    def verify_once(self, snapshot: AuthoritySnapshot, assembly: FileAssembly):
        return self._run(snapshot, assembly, False, None)

    def confirm_once(self, snapshot: AuthoritySnapshot, assembly: FileAssembly, candidate):
        return self._run(snapshot, assembly, True, candidate)
