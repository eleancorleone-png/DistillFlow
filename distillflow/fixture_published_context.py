"""One fixed W08 publication as data in a W06 task. Offline, unsent.

Trusted fixture host only: the host already owns W02/W03, has explicitly
published the W08 object, and separately authorizes each read. Not a new
ACL, durable publication, cross-project API, or model-facing authority.
"""
from dataclasses import dataclass, field
import json
from uuid import uuid4

from . import control, fixture_handoff_receive, intent, turn_reuse
from .fixture_shared_memory import (
    FixtureSharedMemory, Publication, PublicationDenied, Reference, _check, _session,
)
from .state import FixtureAuthority, Session, State, canonical, digest
from .state import canonical as _expected_canonical


TASK_ID = "fixture-review-note"
TASK_BYTES = b"Goal: Review the public note.\nRequirement: Keep 42 unchanged.\n"
_ALICE = Session("fixture-alice", "fixture-p1")
_BOB = Session("fixture-bob", "fixture-p2")
_NOTE = "fixture-note"
_PURPOSE = "fixture-review"
_FIELD = "/context/published_note"
_PUBLIC = b"public synthetic memory"
_PIN = digest(_PUBLIC)
_SIZE = len(_PUBLIC)
_ABSENT = object()


def _intent():
    original = intent.Source.capture(TASK_ID, TASK_BYTES)
    rendered = intent.render_intent(original, representation="json")
    _check(original.task_id == TASK_ID and original.raw == TASK_BYTES
           and rendered.mode == "json" and rendered.source_sha256 == digest(TASK_BYTES)
           and type(rendered.payload) is bytes
           and rendered.payload == canonical(intent.analyze_intent(original)))
    return rendered.payload


def prepare_task(*, reader=_ABSENT, ticket=_ABSENT, operation=_ABSENT, publication=_ABSENT):
    """No selection: exact W06 bytes. Any selected failure: None, never fallback."""
    if all(x is _ABSENT for x in (reader, ticket, operation, publication)):
        return _intent()
    if type(reader) is not _Reader:
        return None
    return reader.prepare(ticket, operation=operation, publication=publication)


def receive_task(*, reader, ticket, operation, publication):
    """Receive in the exact bound W09 context field; never deliver bytes."""
    if type(reader) is not _Reader:
        return None
    return reader.receive(ticket, operation=operation, publication=publication)


def _read_once(scope, current, consume):
    source = turn_reuse.Source(_PIN, _SIZE)
    request = turn_reuse.Request(_NOTE, 0, _SIZE)
    loaded = None

    def authorize(actual, requests, pinned):
        _check(actual is scope and len(requests) == 1 and requests[0] is request
               and len(pinned) == 1 and pinned[_NOTE] is source)
        current()
        return True

    def load(label, version, start, end):
        nonlocal loaded
        _check(loaded is None and type(label) is str and label == _NOTE
               and version is source and version.version == _PIN and version.size == _SIZE
               and type(start) is int and type(end) is int and (start, end) == (0, _SIZE))
        current()
        loaded = consume()
        _check(type(loaded) is bytes and loaded == _PUBLIC and digest(loaded) == _PIN)
        return loaded

    # SQLite :memory: belongs only to this read and closes inside TurnStore.
    part, = turn_reuse.TurnStore(":memory:").read(
        scope, {_NOTE: source}, (request,), authorize=authorize, load=load)
    _check(loaded is not None and type(part) is turn_reuse.Slice
           and type(part.label) is str and part.label == _NOTE
           and all(type(i) is int for i in (part.start, part.end, part.reused_bytes, part.loaded_bytes))
           and (part.start, part.end, part.reused_bytes, part.loaded_bytes) == (0, _SIZE, 0, _SIZE)
           and type(part.data) is bytes and part.data == loaded)
    return part.data


@dataclass(frozen=True, slots=True, init=False, repr=False)
class _Reader:
    """Only _bind can initialize this handle; no caller-supplied callback."""
    operation: control.Operation = field(init=False)
    _prepare: object = field(init=False)

    def __init__(self):
        raise TypeError("use bind_publication")

    def prepare(self, ticket, *, operation, publication):
        try:
            return self._prepare(ticket, operation, publication, receive=False)
        except Exception:
            # Do not propagate provider messages, partial data or exception causes.
            return None

    def receive(self, ticket, *, operation, publication):
        try:
            return self._prepare(ticket, operation, publication, receive=True)
        except Exception:
            # The receipt is all or nothing, including after receiver validation.
            return None


def bind_publication(memory, publication, policy):
    """Trusted setup. Requires a live, non-enrolled publication and current task."""
    try:
        _check(type(memory) is FixtureSharedMemory and type(publication) is Publication
               and type(policy) is control.FixturePolicy
               and type(memory._authority) is FixtureAuthority and type(memory._state) is State)
        with memory._authority._lock:
            return _bind(memory, publication, policy)
    except Exception:
        pass
    raise PublicationDenied("FIXTURE_PUBLICATION_UNAVAILABLE")


def _source(lineage, generation, revision, publication_epoch, acl_epoch):
    return dict(publisher=_ALICE.principal_id, project=_ALICE.project_id,
                lineage=lineage, generation=generation, revision=revision,
                artifact_id=_NOTE, source="fixture-w08", classification="synthetic_exportable",
                sha256=_PIN, span=[0, _SIZE], purpose=_PURPOSE, route="ref",
                publication_epoch=publication_epoch, acl_epoch=acl_epoch,
                recipient=_BOB.principal_id, recipient_project=_BOB.project_id,
                task=TASK_ID, task_revision=1, task_sha256=digest(TASK_BYTES),
                field=_FIELD, binding_id=uuid4().hex)


def _operation(source):
    # Distinct trusted bindings, even to equal records, cannot share tickets.
    stamp = digest(canonical(source))
    op = control.Operation(_BOB, TASK_ID, 1, "read", _NOTE + ":" + stamp, source["revision"],
                           "synthetic_exportable", destination=_FIELD, expected_digest=_PIN)
    pin = op.binding()
    scope = turn_reuse.Scope(_BOB.project_id, TASK_ID, _BOB.principal_id, stamp)
    return op, pin, scope


def _context(data, source, pin, approval, *, ir=None):
    if ir is None:
        ir = _intent()
    # Only preparation correlation. No W04 dispatch, attempt or cost.
    return dict(
        profile="DF-W08-CONTEXT/1", task_utf8=TASK_BYTES.decode("utf-8"),
        intent=json.loads(ir), context={"published_note": data.decode("utf-8")},
        source=source, preparation=dict(operation_sha256=pin, approval_ref=approval,
                                        dispatched=False))


def _checked_payload(data, source_wire, pin, approval):
    """Use the 026 delivery check for both live and restart preparations."""
    ir = _intent()
    # Keep expected encodings apart from the assembler's mutable provenance
    # copy and from the final encoder. Inputs come from the completed read.
    expected = dict(
        profile="DF-W08-CONTEXT/1", task_utf8=TASK_BYTES.decode("utf-8"),
        intent=json.loads(ir), context={"published_note": data.decode("utf-8")},
        source=json.loads(source_wire),
        preparation=dict(operation_sha256=pin, approval_ref=approval, dispatched=False))
    expected_wire = _expected_canonical(expected)
    assembled = _context(data, json.loads(source_wire), pin, approval, ir=ir)
    _check(type(assembled) is dict and assembled.keys() == expected.keys()
           and all(_expected_canonical(assembled[key]) == _expected_canonical(value)
                   for key, value in expected.items()))
    payload = canonical(assembled)
    _check(type(payload) is bytes and payload == expected_wire)
    return payload


def _bind(memory, record, policy):
    authority, state, identity = memory._authority, memory._state, memory._identity
    required, fenced = memory._restart_required, memory._restart_fenced
    _check(state.authority is policy.authority is authority and type(identity) is object
           and type(required) is set and type(fenced) is set
           and _session(memory._publisher) and memory._publisher == _ALICE
           and _session(record.publisher) and _session(record.recipient)
           and record.publisher == _ALICE and record.recipient == _BOB
           and type(record.artifact_id) is str and record.artifact_id == _NOTE
           and type(record.purpose) is str and record.purpose == _PURPOSE
           and type(record.source_sha256) is str and record.source_sha256 == _PIN
           and type(record.epoch) is int and record.epoch > 0
           and type(record.acl_epoch) is int and record.acl_epoch == authority.acl_revision
           and not any(authority.permits(_BOB, a) for a in
                       ("write", "backup", "export", "execute", "egress")))
    # W08 publish already checked fixture-w08 + synthetic_exportable on the
    # immutable W02 artifact. Query the project revision only, never its bytes.
    revision = state.revision(_ALICE)
    _check(type(revision) is int and revision > 0)
    source = _source(state.lineage, state.generation, revision, record.epoch, record.acl_epoch)
    # Only live finite bindings carry this value. Include it in both the
    # W03 operation digest and TurnStore scope; never infer a new deadline.
    deadline = record.deadline_ns
    if deadline is not None:
        _check(type(deadline) is int and deadline > 0)
        source["deadline_ns"] = deadline
    op, pin, scope = _operation(source)
    source_wire = _expected_canonical(source)
    _check(op.resource == _NOTE + ":" + digest(source_wire))
    key = (_NOTE, record.epoch)

    def current(ticket_deadline=None):
        _check(memory._authority is state.authority is policy.authority is authority
               and memory._state is state and memory._identity is identity
               and memory._publisher == _ALICE and not state._closed
               and state.lineage == source["lineage"] and state.generation == source["generation"]
               and not state._db.in_transaction and state.revision(_ALICE) == revision)
        policy._current(op)
        # W02 uses an RLock: same-thread callbacks can revoke, stop or enroll
        # while assembling. Do not rely on the lock alone or a local ACTIVE.
        _check(memory._restart_required is required and memory._restart_fenced is fenced
               and key not in required and key not in fenced
               and memory._records.get(_NOTE) is record and memory._epochs.get(_NOTE) == key[1]
               and authority.acl_revision == source["acl_epoch"] and op.binding() == pin
               and record.deadline_ns == deadline)
        _check(memory._approved(_BOB, record, _PURPOSE, ticket_deadline) is record)

    current()

    def prepare(ticket, selected, publication, *, receive):
        with authority._lock:
            _check(publication is record and selected is op and type(ticket) is object)
            current()
            expiry = policy._tickets[ticket][2]
            approval = policy._consume(op, ticket)
            _check(type(approval) is int and approval > 0 and ticket not in policy._tickets)

            def current_read():
                current(expiry)

            extra = {} if deadline is None else {"_ticket_deadline": expiry}
            current_read()
            ref = memory.derive(_BOB, record, purpose=_PURPOSE, route="ref", **extra)
            _check(type(ref) is Reference and ref.publication is record
                   and ref.route == "ref" and ref._live_instance is identity)

            current_read()

            def consume():
                raw = memory.consume(_BOB, ref, purpose=_PURPOSE, route="ref", **extra)
                current_read()
                return raw

            data = _read_once(scope, current_read, consume)
            current_read()
            payload = _checked_payload(data, source_wire, pin, approval)
            if receive:
                _check(fixture_handoff_receive._receive(payload, source_wire, pin, approval) is True)
            # Recheck after receiver validation or final live/SQLite reads.
            current_read()
            if receive:
                return {"status": "RECEIVED_UNSENT", "dispatched": False}
            return payload

    # Neither the constructor nor dataclasses.replace accepts a substitute
    # operation or handler. As in W03, reflective in-process edits are out of scope.
    reader = object.__new__(_Reader)
    object.__setattr__(reader, "operation", op)
    object.__setattr__(reader, "_prepare", prepare)
    return reader
