"""Task-bound W10 local synthetic reference preparation, never dispatch.

Trusted host owns TaskReuse and the live W02/W03 objects, supplies a new
task revision, and separately decides whether to approve a discovery. Only
discover(source) and prepare(source) are business calls. As in W03 this is
one trusted in-process fixture, not protection against hostile Python.
"""
from base64 import b64encode
from dataclasses import asdict, dataclass, replace
import re

from . import control
from .contracts import Command
from .control import FixturePolicy, Operation
from .execution import FixtureFile, SyntheticBroker
from .intent import Source, analyze_intent, render_intent
from .research import AssetPin, PIN, RENDER_LIMIT, _hold, _read_witness
from .state import FixtureAuthority, Session, State, StateError, canonical, digest


@dataclass(frozen=True)
class _Example:
    line: int
    pin: AssetPin
    goal: str
    required: str
    suggestion: str
    purpose: str

    def request(self, prior):
        key = f"w10-example:{self.line}"
        return {"kind": "put_record", "expected_revision": str(prior),
                "payload": {"category": "history", "id": key, "body": asdict(self)}}


# Metadata only. No example bytes in the discovery path. Both are local
# references, neither is a verified strategy or a grant.
_EXAMPLES = (
    _Example(67, PIN, "run", "Do not save backups", "", "RUN_WITHOUT_BACKUPS"),
    _Example(68, replace(PIN, resource="fixtures/w06-suggestion.txt", byte_count=54,
                         content_sha256="b431bccbc2a63c0fc36f6aab52a15add84597afc2c1bb2da0ff6d56f2083543c"),
             "run", "Do not save", "Do save", "SAVE_SUGGESTED_BUT_FORBIDDEN"),
)


def _require(ok):
    if not ok:
        raise StateError("w10_not_current_or_unavailable")


def _name(value):
    return type(value) is str and re.fullmatch(r"fixture-[a-z0-9][a-z0-9-]{0,48}", value)


def _scope(state, actor):
    _require(type(state) is State and type(state.authority) is FixtureAuthority
             and type(actor) is Session and _name(actor.principal_id)
             and type(actor.project_id) is str and actor.project_id == PIN.project_id)


def register_examples(state, actor):
    """Trusted setup only: W02 writes two metadata receipts, never grants."""
    _scope(state, actor)
    for prior, example in enumerate(_EXAMPLES):
        request = example.request(prior)
        state.submit(actor, Command("1", request["payload"]["id"], actor.principal_id,
                                    actor.project_id, **request))


def _registrations(state, actor):
    # Read exact equality bits, never return record bodies. A foreign record
    # beside a same-name command is insufficient, even for a valid grant.
    for prior, example in enumerate(_EXAMPLES):
        request = example.request(prior)
        payload = request["payload"]
        result = {"revision": prior + 1, "authorization": "synthetic_fixture_only",
                  "evidence_ref": payload["id"]}
        row = state._db.execute(
            "SELECT 1 FROM command AS c JOIN record AS r "
            "ON r.project=c.project AND r.category='history' AND r.id=c.id "
            "WHERE c.project=? AND c.principal=? AND c.id=? "
            "AND c.request_hash=? AND c.result=? AND r.body=? LIMIT 1",
            (actor.project_id, actor.principal_id, payload["id"], digest(canonical(request)),
             canonical(result), canonical(payload["body"]))).fetchone()
        _require(row == (1,))


def _fingerprint(source):
    _require(type(source) is Source and _name(source.task_id) and type(source.sha256) is str
             and type(source.raw) is bytes and 0 < len(source.raw) <= 512
             and type(source.protected) is tuple and len(source.protected) <= 8)
    source.__post_init__()
    _require(all(len(span.kind) <= 48 for span in source.protected))
    return digest(canonical({"task": source.task_id, "source_sha256": digest(source.raw),
                             "protected": [asdict(s) for s in source.protected]}))


def _match(source):
    ir = analyze_intent(source)
    records = ir["records"]
    _require(not ir["ambiguities"] and records and records[0]["role"] == "goal")
    facts = set()
    for record in records:
        role, value = record["role"], record["text"]
        _require(len(record["ranges"]) == 1 and (role, value) not in facts)
        start, end = record["ranges"][0]
        _require(source.raw[start:end] == value.encode("utf-8"))
        facts.add((role, value))
    applicable = [e for e in _EXAMPLES if ("goal", e.goal) in facts
                  and ("confirmed", e.required) in facts
                  and (not e.suggestion or ("suggested", e.suggestion) in facts)]
    _require(len(applicable) <= 1)
    if not applicable:
        return None
    example, = applicable
    # Never silently ignore a conflicting or unmodelled extra condition.
    exact = {("goal", example.goal), ("confirmed", example.required)}
    if example.suggestion:
        exact.add(("suggested", example.suggestion))
    _require(facts - exact <= {("confirmed", "Keep logs")})
    return example


def _render(source):
    rendered = render_intent(source, representation="json", limit=RENDER_LIMIT,
                             allow_raw_fallback=False)
    ir = analyze_intent(source)
    _require(rendered.mode == "json" and rendered.source_sha256 == source.sha256
             and type(rendered.payload) is bytes and rendered.payload == canonical(ir))
    return ir


def _material(source, pin, raw):
    _require(type(raw) is bytes and len(raw) == pin.byte_count and digest(raw) == pin.content_sha256)
    reference = {"role": "reference_only", "source": asdict(pin),
                 "original_b64": b64encode(raw).decode("ascii"),
                 "analysis": _render(Source.capture(pin.scope, raw))}
    candidate = canonical({"current": _render(source), "current_original_b64": b64encode(source.raw).decode("ascii"),
                           "history_reference": reference})
    _require(len(candidate) <= RENDER_LIMIT)
    return candidate


class TaskReuse:
    def __init__(self, state, broker, actor, source, revision):
        _scope(state, actor)
        self._state, self._broker, self._actor = state, broker, actor
        self._authority = state.authority
        _require(type(broker) is SyntheticBroker and type(broker.policy) is FixturePolicy
                 and broker.policy.authority is self._authority)
        self._policy = broker.policy
        self._source, self._fingerprint = source, _fingerprint(source)
        self._revision = revision
        self._phase = "bound"
        self._ticket = None
        with self._authority._lock:
            self._epoch = self._authority.acl_revision
            self._project_revision = state.revision(actor)
            # A second binding at this revision is illegal on the live policy.
            self._policy.set_task(actor, source.task_id, revision)

    def _read(self, pin):
        return Operation(self._actor, self._source.task_id, self._revision, "read", pin.resource,
                         pin.version, pin.classification, expected_digest=pin.content_sha256)

    def _current(self, source):
        a, state, actor = self._authority, self._state, self._actor
        _require(self._broker.policy is self._policy and self._policy.authority is a
                 and state.authority is a and not state._closed and a._lease is state._lease
                 and not state._db.in_transaction and a.acl_revision == self._epoch
                 and _fingerprint(source) == self._fingerprint == _fingerprint(self._source))
        state._assert_writer()
        state._check(actor, "read")
        a.check_water(state._water())
        _require(state.revision(actor) == self._project_revision == len(_EXAMPLES))
        for example in _EXAMPLES:
            self._policy._current(self._read(example.pin))
        _registrations(state, actor)
        state._check(actor, "read")
        return _match(source)

    def _snapshot(self, example):
        return digest(canonical({"binding": self._read(example.pin).binding(),
                                 "task_source": self._fingerprint, "example": asdict(example),
                                 "lineage": self._state.lineage, "generation": self._state.generation,
                                 "project_revision": self._project_revision, "acl_epoch": self._epoch}))

    def discover(self, source):
        """No source read and no ticket issuance; only the current task and fixed metadata."""
        with self._authority._lock:
            try:
                _require(self._phase == "bound")
                example = self._current(source)
                self._phase = "matched" if example else "closed"
                if example:
                    self._selection = self._snapshot(example)
                return {"status": "MATCH" if example else "NO_MATCH",
                        "reason": example.purpose if example else "GOAL_OR_CONSTRAINT_NOT_APPLICABLE",
                        "read_observation": "NO_READ_REQUESTED", "formal_acceptance": False}
            except Exception:
                self._close()
                return _hold("discovery", "NO_READ_REQUESTED", "NOT_CURRENT_OR_AMBIGUOUS")

    def _selected(self, source):
        example = self._current(source)
        _require(example is not None and self._selection == self._snapshot(example))
        return example

    def approve(self, policy, *, ttl_seconds=30):
        """Only the trusted owner of this exact W03 policy may issue the ticket."""
        with self._authority._lock:
            _require(self._phase == "matched" and policy is self._policy)
            self._phase = "closed"
            example = self._selected(self._source)
            op = self._read(example.pin)
            scope = "fixture-w10-task:" + self._selection
            self._file(example.pin)
            sequence = len(self._authority._audit) + 1
            self._ticket = policy.approve(op, owner_scope_ref=scope, ttl_seconds=ttl_seconds)
            self._issued = self._ticket
            try:
                self._approval = policy._check_ticket(op, self._ticket)
                _require(self._approval == sequence)
                self._expires = policy._tickets[self._ticket][2]
                self._check_approval(op)
            except Exception:
                self._close()
                raise
            self._phase = "approved"

    def _check_approval(self, op):
        receipt = self._authority._audit[self._approval - 1]
        _require(receipt["sequence"] == self._approval and receipt["outcome"] == "approved_fixture"
                 and receipt["action"] == "read" and receipt["operation_digest"] == op.binding()
                 and receipt["acl_epoch"] == self._epoch and receipt["principal"] == self._actor.principal_id
                 and receipt["project"] == self._actor.project_id
                 and receipt["owner_scope_digest"] == digest(("fixture-w10-task:" + self._selection).encode())
                 and control.monotonic() < self._expires)

    def _close(self):
        self._phase = "closed"
        if hasattr(self, "_issued"):
            self._policy._tickets.pop(self._issued, None)
        self._ticket = None

    def _file(self, pin):
        # Metadata and object identity only. W03 checks the digest on the single actual read.
        item = self._broker._files.get((pin.project_id, pin.resource))
        _require(type(item) is FixtureFile and type(item.revision) is int and item.revision == pin.version
                 and type(item.classification) is str and item.classification == pin.classification)
        return item

    def prepare(self, source):
        """One attempt only. Never return evidence or reference bytes on a hold."""
        with self._authority._lock:
            observed = "NO_READ_REQUESTED"
            try:
                _require(self._phase == "approved" and self._ticket is self._issued)
                self._phase = "consuming"
                example = self._selected(source)
                pin = example.pin
                op = self._read(pin)
                item = self._file(pin)
                self._check_approval(op)
                _require(self._policy._check_ticket(op, self._ticket) == self._approval)
                audit, effects = self._authority._audit, self._broker._effects
                before, count = len(audit), len(effects)
                observed = "UNVERIFIED"
                try:
                    response = self._broker.perform(op, self._ticket)
                except StateError:
                    if (len(effects) == count and len(audit) == before + 1
                            and audit[-1].get("outcome") == "denied"
                            and audit[-1].get("operation_digest") == op.binding()
                            and audit[-1].get("approval_ref") == self._approval):
                        observed = "NO_ACCEPTED_READ"
                    raise
                witness = _read_witness(op, response, pin=pin)
                _require(witness is not None and self._issued not in self._policy._tickets
                         and len(audit) >= before + 1 and len(effects) >= count + 1
                         and canonical(response["receipt"]) == canonical(audit[before])
                         and audit[before]["sequence"] == before + 1
                         and audit[before]["approval_ref"] == self._approval
                         and audit[before]["acl_epoch"] == self._epoch
                         and audit[before]["before_digest"] == pin.content_sha256
                         and canonical(dict(effects[count], sequence=before + 1, acl_epoch=self._epoch,
                                            principal=self._actor.principal_id, outcome="allowed_synthetic"))
                         == canonical(audit[before]))
                observed = "RECORDED"
                _require(len(effects) == count + 1)
                candidate = _material(source, pin, response["content"])
                result = {"status": "PREPARED", "reason": example.purpose, "read_observation": observed,
                          "candidate": candidate.decode("utf-8"), "output_sha256": digest(candidate),
                          "selection_sha256": self._selection, "formal_acceptance": False, **witness}
                _require(self._phase == "consuming" and self._selected(source) == example
                         and self._file(pin) is item and len(effects) == count + 1)
                self._check_approval(op)
                return result
            except Exception:
                return _hold("prepare", observed, "REFERENCE_NOT_VERIFIED_OR_NOT_CURRENT")
            finally:
                self._close()
