"""W03 trusted in-process fixture policy. No production identity or dispatch."""
from dataclasses import dataclass
from math import isfinite
from time import monotonic
from .state import Session, StateError, valid_session, digest, canonical

ACTIONS = ('read','write','execute','egress')

@dataclass(frozen=True)
class Operation:
    session: Session
    task: str
    task_revision: int
    action: str
    resource: str
    expected_revision: int
    classification: str
    destination: str = ''
    payload: bytes = b''
    expected_digest: str = ''

    def binding(self):
        return digest(canonical(dict(principal=self.session.principal_id, project=self.session.project_id,
            task=self.task, task_revision=self.task_revision, action=self.action, resource=self.resource,
            expected_revision=self.expected_revision, classification=self.classification,
            destination=self.destination, payload_digest=digest(self.payload), expected_digest=self.expected_digest)))


def valid_operation(op):
    return (type(op) is Operation and valid_session(op.session) and type(op.task) is str and bool(op.task.strip())
        and type(op.task_revision) is int and op.task_revision >= 0 and op.action in ACTIONS
        and type(op.resource) is str and bool(op.resource) and type(op.expected_revision) is int and op.expected_revision >= 0
        and op.classification in ('synthetic_local_only','synthetic_exportable') and type(op.destination) is str
        and type(op.payload) is bytes and len(op.payload) <= 1024*1024 and type(op.expected_digest) is str
        and len(op.expected_digest)==64 and all(c in '0123456789abcdef' for c in op.expected_digest))


class FixturePolicy:
    """One policy instance per broker; trusted setup methods are not model APIs.

    Tickets are opaque identity objects, exact operation/broker/epoch bound,
    short-lived and single use. State ACL and ticket consumption share the same lock.
    A stopped task cannot be restarted by changing its revision.
    """
    def __init__(self, authority):
        self.authority=authority
        self._tasks={}
        self._stopped=set()
        self._tickets={}
        self._fence_epoch=authority._fence_epoch

    def _deny(self, op, reason, *, ticket_context=None):
        session=op.session if type(op) is Operation else None
        action=op.action if type(op) is Operation and op.action in ACTIONS else 'invalid_operation'
        binding={'operation_digest':op.binding(),'task':op.task,'task_revision':op.task_revision} if valid_operation(op) else {}
        self.authority._record(session, action, 'denied', reason=reason, **binding, **(ticket_context or {}))
        raise StateError(reason)

    def set_task(self, session, task, revision):
        with self.authority._lock:
            if not valid_session(session) or type(task) is not str or not task.strip() or type(revision) is not int or revision<0:
                raise StateError('invalid_task')
            key=(session.project_id,task)
            if key in self._stopped or revision <= self._tasks.get(key,-1):
                raise StateError('stale_or_stopped_task')
            self._tasks[key]=revision
            self.authority._record(session,'task_revision','updated',task=task,task_revision=revision)

    def stop(self, session, task):
        with self.authority._lock:
            if not valid_session(session) or type(task) is not str or not task.strip():
                raise StateError('invalid_task')
            key=(session.project_id,task)
            if key not in self._tasks:
                raise StateError('unknown_task')
            self._stopped.add(key)
            self.authority._record(session,'stop','stopped',task=task)

    def _current(self, op, *, ticket_context=None):
        if not valid_operation(op): self._deny(op,'invalid_operation',ticket_context=ticket_context)
        if self._fence_epoch!=self.authority._fence_epoch or (self.authority._bootstrapped and self.authority._active is None):
            self._deny(op,'fixture_fenced',ticket_context=ticket_context)
        key=(op.session.project_id,op.task)
        if key in self._stopped or self._tasks.get(key)!=op.task_revision:
            self._deny(op,'stale_or_stopped_task',ticket_context=ticket_context)
        if not self.authority.permits(op.session,op.action): self._deny(op,'acl_denied',ticket_context=ticket_context)
        if op.action=='egress' and (not self.authority.permits(op.session,'read') or not self.authority.permits(op.session,'export')):
            self._deny(op,'acl_denied',ticket_context=ticket_context)
        if op.action=='write' and not self.authority.permits(op.session,'read'):
            self._deny(op,'acl_denied',ticket_context=ticket_context)

    def approve(self, op, *, owner_scope_ref, ttl_seconds=30):
        with self.authority._lock:
            self._current(op)
            if (type(owner_scope_ref) is not str or not owner_scope_ref.strip() or type(ttl_seconds) not in (int,float)
                    or not isfinite(ttl_seconds) or not 0<ttl_seconds<=60): self._deny(op,'invalid_approval')
            token=object()
            expires=monotonic()+ttl_seconds
            receipt=self.authority._record(op.session,op.action,'approved_fixture',operation_digest=op.binding(),
                task=op.task,task_revision=op.task_revision,owner_scope_digest=digest(owner_scope_ref.encode()),
                policy_revision='W03-001',ttl_seconds=ttl_seconds)
            self._tickets[token]=(op.binding(),self.authority.acl_revision,expires,receipt['sequence'])
            return token

    def _ticket_context(self, token):
        entry=self._tickets.get(token) if type(token) is object else None
        if entry is None:
            return {'ticket_status':'unknown_or_consumed'}
        return {'ticket_status':'recognized','approval_ref':entry[3]}

    def _check_ticket(self, op, token):
        context=self._ticket_context(token)
        self._current(op,ticket_context=context)
        entry=self._tickets.get(token) if type(token) is object else None
        if entry is None or entry[0]!=op.binding(): self._deny(op,'ticket_mismatch_or_consumed',ticket_context=context)
        if entry[1]!=self.authority.acl_revision or monotonic()>=entry[2]: self._deny(op,'stale_or_expired_ticket',ticket_context=context)
        return entry[3]

    def _consume(self, op, token):
        approval_ref=self._check_ticket(op,token)
        del self._tickets[token]
        return approval_ref
