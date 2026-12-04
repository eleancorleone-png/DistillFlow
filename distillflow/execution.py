"""Synthetic read/write/execute/egress broker; no OS, network or subprocess calls."""
from dataclasses import dataclass
import re
from .control import FixturePolicy
from .state import digest, StateError

@dataclass(frozen=True)
class FixtureFile:
    content: bytes
    revision: int
    classification: str


def safe_resource(path):
    # Canonical lower-case virtual names only; reject all ambiguous aliases,
    # traversal, device names, drive prefixes, UNC, streams and whitespace.
    return (len(path)<=256 and all(re.fullmatch(r'[a-z0-9][a-z0-9_.-]{0,63}',part)
        and not part.endswith('.') and part.split('.')[0] not in
        {'con','prn','aux','nul',*(f'com{i}' for i in range(1,10)),*(f'lpt{i}' for i in range(1,10))}
        for part in path.split('/')))


class SyntheticBroker:
    def __init__(self, authority):
        with authority._lock:
            if getattr(authority,'_w03_broker_bound',False):
                raise StateError('fixture_broker_already_bound')
            self.policy=FixturePolicy(authority)
            authority._w03_broker_bound=True
        self._files={}
        self._effects=[]

    def fixture_effects(self):
        with self.policy.authority._lock:
            return tuple(dict(r) for r in self._effects)

    def perform(self, op, token, *, fault=None):
        """Fault hook is test-only, before final claim; never an executor callback."""
        p=self.policy
        with p.authority._lock:
            p._check_ticket(op,token)
            if fault: fault('before_effect')
            p._check_ticket(op,token)
            context=p._ticket_context(token)
            if not safe_resource(op.resource): p._deny(op,'unsafe_resource',ticket_context=context)
            key=(op.session.project_id,op.resource)
            old=self._files.get(key)
            rev=old.revision if old else 0
            raw=old.content if old else b''
            if op.expected_revision!=rev or op.expected_digest!=digest(raw): p._deny(op,'baseline_mismatch',ticket_context=context)
            if old and old.classification!=op.classification: p._deny(op,'classification_mismatch',ticket_context=context)
            if op.action!='egress' and op.destination: p._deny(op,'unexpected_destination',ticket_context=context)
            if op.action in ('read','egress') and (old is None or op.payload): p._deny(op,'invalid_source',ticket_context=context)
            if op.action=='egress' and (op.classification!='synthetic_exportable' or op.destination!='fixture:sink'):
                p._deny(op,'egress_scope_denied',ticket_context=context)
            if op.action=='execute' and (op.resource!='tools/echo' or old is not None or op.classification!='synthetic_local_only'):
                p._deny(op,'unsupported_tool',ticket_context=context)
            # Prepare all values before claim. No untrusted callback between claim and effect.
            content=op.payload if op.action in ('write','execute') else raw
            effect=dict(action=op.action, project=op.session.project_id, operation_digest=op.binding(),
                        task=op.task, task_revision=op.task_revision, policy_revision="W03-001",
                        content_digest=digest(content), before_revision=rev,
                        after_revision=rev+1 if op.action=='write' else rev,
                        before_digest=digest(raw), before_size=len(raw), after_size=len(content), classification=op.classification,
                        destination=op.destination, external_effect=False)
            effect['approval_ref']=p._consume(op,token)
            if op.action=='write': self._files[key]=FixtureFile(content,rev+1,op.classification)
            self._effects.append(effect)
            receipt=p.authority._record(op.session,op.action,'allowed_synthetic',**{k:v for k,v in effect.items() if k not in ('action','project')})
            return {'receipt':receipt,'content':content if op.action in ('read','execute') else None}
