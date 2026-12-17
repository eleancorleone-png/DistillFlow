"""Prepare one offline task from the sealed W08 fixture, never from live state.

Trusted controller only. As in 006, current is the designated authoritative
read-after-write source, not a checkpoint supplied by the recipient. The
controller must serialize its sole writer against the entire read through
delivery (e.g. wait for the child to finish before issuing a revoke). The
local W02 lock only protects this process. No writer coordination, independent
custody, whole-keeper rollback detection or authorization recovery is provided.
Only the returned bytes, not this binding, are for the fixture recipient.
"""
from dataclasses import dataclass, field
import json

from . import control, fixture_published_context as pc
from .fixture_shared_memory import PublicationDenied, _check
from .fixture_shared_memory_restart import RestartReview
from .state import FixtureAuthority, canonical, digest


@dataclass(frozen=True, slots=True, init=False, repr=False)
class _RestartReader:
    operation: control.Operation = field(init=False)
    _prepare: object = field(init=False)

    def __init__(self):
        raise TypeError("use bind_restart")

    def prepare(self, ticket, *, operation):
        try:
            return self._prepare(ticket, operation)
        except Exception:
            return None


def bind_restart(archive, policy, *, current):
    """Bind a sealed snapshot to a separate current fixture policy, not a ticket."""
    try:
        _check(type(policy) is control.FixturePolicy
               and type(policy.authority) is FixtureAuthority)
        authority = policy.authority
        with authority._lock:
            return _bind(archive, policy, authority, current)
    except Exception:
        pass
    raise PublicationDenied("FIXTURE_PUBLICATION_UNAVAILABLE")


def _bind(archive, policy, authority, current):
    # Pin the exact frozen copy used by 006. No import, grant, live memory
    # or task creation. Only derive/consume may open a restricted preview.
    review = RestartReview(authority, archive, current=current)
    frozen = review._archive
    binding = frozen["binding"]
    backup = frozen["backup"]
    manifest = backup["manifest"]
    generation = manifest["snapshot_generation"]
    revision = manifest["project_revision"]
    _check(review._publisher == pc._ALICE and review._recipient == pc._BOB
           and binding["artifact_id"] == pc._NOTE and binding["purpose"] == pc._PURPOSE
           and binding["source_sha256"] == pc._PIN
           and manifest["project_id"] == pc._ALICE.project_id
           and manifest["lineage_id"] == binding["lineage"]
           and manifest["high_watermarks_by_ledger_and_acl"]["acl"] == binding["acl_epoch"]
           and type(generation) is int and generation > 0
           and type(revision) is int and revision > 0
           and digest(canonical(backup)) == binding["backup_sha256"])
    source = pc._source(binding["lineage"], generation, revision,
                        binding["publication_epoch"], binding["acl_epoch"])
    source["backup_sha256"] = binding["backup_sha256"]
    op, pin, scope = pc._operation(source)
    source_wire = canonical(source)

    def local():
        _check(policy.authority is authority and op.binding() == pin
               and authority.acl_revision == source["acl_epoch"]
               and not any(authority.permits(pc._BOB, action) for action in
                           ("write", "backup", "export", "execute", "egress")))
        policy._current(op)

    review._approve(pc._BOB, pc._PURPOSE)
    local()

    def prepare(ticket, selected):
        with authority._lock:
            _check(selected is op and type(ticket) is object)
            local()
            expiry = policy._tickets[ticket][2]
            approval = policy._consume(op, ticket)
            _check(type(approval) is int and approval > 0 and ticket not in policy._tickets)

            def check_task():
                local()
                _check(control.monotonic() < expiry)

            def checked_current():
                # Also check the task and clock inside 006, before it
                # proceeds to preview after a potentially slow keeper read.
                value = current()
                check_task()
                return value

            read = RestartReview(authority, frozen, current=checked_current)

            def check_read():
                _check(read._approve(pc._BOB, pc._PURPOSE) == binding)
                check_task()

            check_read()
            ref = read.derive(pc._BOB, purpose=pc._PURPOSE, route="ref")

            def consume():
                return read.consume(pc._BOB, ref, purpose=pc._PURPOSE, route="ref")

            data = pc._read_once(scope, check_read, consume)
            ir = pc._intent()
            context = pc._context(data, json.loads(source_wire), pin, approval, ir=ir)
            # Validate the assembled object against the original read, W06 IR,
            # the pre-assembly provenance pin, and this W03 consumption. A
            # second serialization alone would repeat a composition error.
            _check(type(context) is dict
                   and set(context) == {"profile", "task_utf8", "intent", "context",
                                        "source", "preparation"}
                   and context["profile"] == "DF-W08-CONTEXT/1"
                   and context["task_utf8"] == pc.TASK_BYTES.decode("utf-8")
                   and canonical(context["intent"]) == ir
                   and canonical(context["context"]) == canonical(
                       {"published_note": data.decode("utf-8")})
                   and canonical(context["source"]) == source_wire
                   and canonical(context["preparation"]) == canonical(dict(
                       operation_sha256=pin, approval_ref=approval, dispatched=False)))
            expected = canonical(context)
            payload = pc.canonical(context)
            _check(type(payload) is bytes and payload == expected)
            check_read()
            return payload

    reader = object.__new__(_RestartReader)
    object.__setattr__(reader, "operation", op)
    object.__setattr__(reader, "_prepare", prepare)
    return reader
