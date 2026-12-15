"""Read-only R23 attachment recovery for the pinned W06 State schema.

Never opens the selected source or dispatches a command.  The pin and expected
content facts must arrive from a caller independent of the local records; a
match describes a historical local commit, not current authority.  This does
not supply a real trust domain or anti-rollback anchor across host recovery.
"""
from dataclasses import dataclass
import sqlite3

from context_state_r23 import _CONTENT
from distillflow.state import Session, State, StateError, canonical, digest, valid_session
from personal_read_r19 import need, wire
from selected_native_context_r22 import Selection, _intent, fixture_project_scope, inspect_selected


@dataclass(frozen=True)
class AttachPin:
    principal: str
    project: str
    lineage: str
    generation: int
    pre_revision: int
    acl_revision: int
    intent_sha256: str


def _validate(state, session, selected):
    need(type(state) is State and type(session) is Session and valid_session(session)
         and type(selected) is Selection and selected.project_scope == fixture_project_scope(session),
         "SCOPE")
    return digest(wire(_intent(selected)))


def _active(state, session):
    state._check(session, "read")
    state._assert_writer()  # active W06 generation only, NOT write permission
    need(not state._db.in_transaction, "UNCOMMITTED_VIEW")
    state.authority.check_water(state._water())


def pin_attachment(state, session, selected):
    """Pin BEFORE R23 transfer. No authorization to perform a read or to retry."""
    fingerprint = _validate(state, session, selected)
    with state.authority._lock:
        _active(state, session)
        state.authority.require(session, "write")
        return AttachPin(session.principal_id, session.project_id, state.lineage, state.generation,
                         state.revision(session), state.authority.acl_revision, fingerprint)


# One bound read: State.read_category materializes unrelated project objects,
# while State.read_artifact alone cannot distinguish a mismatched CAS request.
_JOIN = """
SELECT i.lineage, i.generation, i.write_seq, p.revision, a.acl_revision,
       a.bytes, c.request_hash, c.result
FROM instance AS i CROSS JOIN project AS p
JOIN artifact AS a ON a.project=p.id
JOIN command AS c ON c.project=a.project AND c.id=a.id
WHERE p.id=? AND a.id=? AND c.principal=? AND a.content_type=? AND a.source=?
  AND a.retention_class='synthetic_local_only' AND typeof(a.bytes)='blob'
  AND length(a.bytes)=? AND a.digest=? AND (SELECT count(*) FROM instance)=1
  AND (SELECT count(*) FROM command WHERE project=p.id AND id=a.id)=1
LIMIT 2
"""


def _reply(status):
    return dict(status=status, accepted=False, authorized=False, retry=False,
                dispatched=False, read_selected_source=False, coverage_elsewhere="UNKNOWN")


def reconcile_attachment(state, session, *, workspace, selected, pin,
                         expected_returned, expected_digest):
    """Compare retained terminal, exact command and attachment after lost reply.

    Any missing/inconsistent state stays unknown. No new admission even on match.
    """
    try:
        fingerprint = _validate(state, session, selected)
        need(type(pin) is AttachPin and (pin.principal, pin.project, pin.intent_sha256) ==
             (session.principal_id, session.project_id, fingerprint)
             and all(type(x) is int and x >= 0 for x in
                     (pin.generation, pin.pre_revision, pin.acl_revision)), "PIN")
        auth = state.authority
        with auth._lock:
            _active(state, session)
            need((state.lineage, state.generation, auth.acl_revision) ==
                 (pin.lineage, pin.generation, pin.acl_revision), "STORE_OR_GRANT")
        terminal = inspect_selected(workspace, selected, expected_returned, expected_digest)
        need(terminal["status"] == "MATCHED_CONTEXT_DRAFT_ONLY"
             and terminal["intent_sha256"] == fingerprint, "TERMINAL")
        key = "q02-fragment-" + selected.plan.nonce
        source = terminal["profile"] + ":" + fingerprint
        with auth._lock:
            _active(state, session)
            need(auth.acl_revision == pin.acl_revision, "GRANT_DRIFT")
            rows = state._db.execute(_JOIN, (pin.project, key, pin.principal, _CONTENT,
                                      source, expected_returned, expected_digest)).fetchall()
            need(len(rows) == 1, "MISSING_OR_AMBIGUOUS")
            lineage, generation, water, revision, acl, data, request, result = rows[0]
            need((lineage, generation, acl) == (pin.lineage, pin.generation, pin.acl_revision)
                 and type(revision) is int and revision > pin.pre_revision and
                 type(water) is int and digest(data) == expected_digest, "JOURNAL_SCOPE")
            auth.check_water(water)
            payload = dict(id=key, bytes_hex=data.hex(), content_type=_CONTENT,
                           source=source, retention_class="synthetic_local_only")
            need(request == digest(canonical(dict(kind="put_artifact", payload=payload,
                        expected_revision=str(pin.pre_revision)))) and
                 result == canonical(dict(revision=pin.pre_revision + 1,
                        authorization="synthetic_fixture_only", evidence_ref=key)), "CAS")
            _active(state, session)
        return _reply("MATCHED_HISTORICAL_ATTACHMENT_FIXTURE_ONLY")
    except (StateError, sqlite3.Error, TypeError, ValueError, OSError, RecursionError):
        return _reply("HOLD_ATTACHMENT_UNKNOWN")
