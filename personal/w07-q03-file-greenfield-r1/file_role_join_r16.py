"""Read-only positive FILE comparison for the separately admitted verifier.

A protected installation supplies the authenticated mapping below, a pinned
existing BR003 observation store, the BR003 live-cut reader and clock, and
fresh R9 role transfers. Never build the mapping from the borrower or the
terminal envelope. The BR004 CurrentPort verifier and E2 committer run in
their own roles; do not load their verifier DLLs in this process. A local
comparison is NOT a grant, recovery proof, R1 settlement or broker callback.
"""
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest

from file_authority_snapshot import AuthoritySnapshot
from file_custody_readback import HeldCustody
from file_original_custody import (FileAssembly, FileEnrollment, OriginalReadPin,
                                   RetainedStop, original_context, pin)
from file_positive_r15 import PositiveHandoff
from file_terminal_r1 import Cut
from file_workflow_r1 import CurrentQuery, Hold, TrustedCut, _db
from e2_custody_assembler_r1 import RolePins


@dataclass(frozen=True)
class RoleMap:
    # Out-of-band *joint* mapping. Do not equate BR003 scope, epoch, ticket
    # or ordinal with E2 context, R9 authority scope or local effect ordinal.
    enrollment: FileEnrollment
    roles: RolePins
    original: OriginalReadPin
    returned_pin: bytes
    bundle: bytes
    query: CurrentQuery
    current_key: bytes
    response_pin: bytes
    terminal_cut: Cut


def _match(mapping, holder, assembly, carrier, snapshot):
    if (type(mapping) is not RoleMap or type(holder) is not RetainedStop
            or type(assembly) is not FileAssembly or type(snapshot) is not AuthoritySnapshot
            or type(mapping.terminal_cut) is not Cut or type(mapping.roles) is not RolePins
            or type(mapping.enrollment) is not FileEnrollment
            or type(mapping.original) is not OriginalReadPin
            or type(mapping.query) is not CurrentQuery or type(mapping.query.cut) is not TrustedCut
            or not all(map(pin, (mapping.returned_pin, mapping.bundle, mapping.current_key, mapping.response_pin)))):
        raise Hold("FILE_ROLE_MAP_UNCONFIGURED")
    e, obj, q = mapping.enrollment, mapping.original, mapping.query
    e.check()
    q.fields()
    scope = holder.capture()
    if (type(assembly.enrollment) is not FileEnrollment
            or type(snapshot.admitted_cut) is not Cut or type(carrier) is not str
            or snapshot.admitted_cut.fields() != mapping.terminal_cut.fields()
            or holder.enrollment != e or assembly.enrollment != e
            or (q.attempt, q.generation) != (e.attempt, e.generation)
            or (obj.attempt, obj.generation, obj.lease, obj.volume, obj.file_id) !=
               (e.attempt, e.generation, e.lease, e.volume, e.file_id)
            or obj.context != original_context(scope, mapping.roles, holder.stop.properties,
                                                holder.header)
            or assembly.bundle != mapping.bundle):
        raise Hold("FILE_ROLE_CROSS_BINDING")
    # Reconstruct, never decode any of the independent pins from the frame.
    expected = PositiveHandoff(holder, obj.binding()).carrier(
        assembly, authenticated_returned_pin=mapping.returned_pin)
    if not compare_digest(carrier, expected):
        raise Hold("FILE_ROLE_POSITIVE_MISMATCH")


def _observe(path, mapping, live_cut):
    # The observed response has already passed CurrentPort.finish once.
    # A challenge lookup alone cannot show that its exact head is still
    # selected. Read both rows in one statement; never re-submit a request.
    q = mapping.query
    fresh = live_cut()
    if type(fresh) is not TrustedCut or fresh.fields() != q.cut.fields():
        raise Hold("FILE_ROLE_BR003_CUT_CHANGED")
    with _db(path, "current", ro=True) as db:
        rows = db.execute("""
            SELECT r.challenge,r.scope,r.ticket,r.attempt,r.generation,r.epoch,
                   r.ordinal,r.anchor,r.state,r.response_pin
            FROM request r JOIN head h ON h.scope=r.scope AND h.epoch=r.epoch
                 AND h.ordinal=r.ordinal AND h.anchor=r.anchor
            WHERE r.challenge=? LIMIT 2
        """, (q.challenge,)).fetchall()
    if rows != [(*q.fields(), "OBSERVED_ALLOWED_NOT_A_GRANT", mapping.response_pin)]:
        raise Hold("FILE_ROLE_BR003_OBSERVATION_MISMATCH")


def compare_held_once(pair, snapshot, mapping, holder, assembly, carrier, evidence,
                      *, current_store, response, read_live_cut, trusted_now_ms):
    """Consume a fresh R9 HeldCustody confirmation transfer; caller owns snapshot.

    response is the original 232+64-byte DFW7FCR1 packet, NOT DFW07FA1.
    Its digest must be pinned separately as a previously verified observation.
    No attempt to reconstruct a lost response or to sign/query/grant anything.
    Read-only checks at two cuts are not an atomic cross-role transaction.
    """
    if type(pair) is not HeldCustody:
        raise Hold("FILE_ROLE_PAIR_REQUIRED")
    transferred = False
    try:
        _match(mapping, holder, assembly, carrier, snapshot)
        if (not callable(read_live_cut) or not callable(trusted_now_ms)
                or type(response) is not bytes or len(response) != 296
                or not compare_digest(sha256(response).digest(), mapping.response_pin)):
            raise Hold("FILE_ROLE_CURRENT_INPUT_MISSING")
        # Check the retained wire against the original BR003 query in addition
        # to its observation. The response does not contain the cut anchor.
        q = mapping.query
        prefix = (b"DFW7FCR1\x01" + bytes(7) + q.ticket + q.attempt + q.generation +
                  q.cut.scope + q.challenge + q.cut.epoch + q.cut.ordinal.to_bytes(8, "big"))
        # Reuse the already loaded snapshot verifier for the detached signature;
        # do not trust a journal state label, co-load CurrentPort or reissue it.
        if (not compare_digest(response[:216], prefix) or
                snapshot._verify(response[:232], response[232:], mapping.current_key) is not True):
            raise Hold("FILE_ROLE_CURRENT_RESPONSE_MISMATCH")
        begin = int.from_bytes(response[216:224], "big")
        end = int.from_bytes(response[224:232], "big")
        _observe(current_store, mapping, read_live_cut)
        before = trusted_now_ms()
        if type(before) is not int or not 0 < begin <= before < end:
            raise Hold("FILE_ROLE_CURRENT_WINDOW")
        transferred = True
        if pair.confirm_once(snapshot, assembly, evidence) is not True:
            raise Hold("FILE_ROLE_CONFIRMATION_UNVERIFIED")
        _observe(current_store, mapping, read_live_cut)
        after = trusted_now_ms()
        if type(after) is not int or not before <= after < end:
            raise Hold("FILE_ROLE_CURRENT_WINDOW")
        return "LOCAL_ROLE_CORRELATION_ONLY"
    except Hold:
        raise
    except Exception:
        raise Hold("FILE_ROLE_UNKNOWN_NO_RETRY") from None
    finally:
        if not transferred:
            pair.abandon()
