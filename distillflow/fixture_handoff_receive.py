"""W09 read-only receiver for the existing live W08 context field.

This private check does not confer authority. The bound W08 entry checks the
one-use ticket and currentness under the shared lock before and after calling
it. This receiver has no writer, adapter, callback, or external output.
"""
import json

from .fixture_shared_memory import _check
from .state import canonical, digest


def _receive(payload, source_wire, pin, approval):
    # Load the already-bound fixture definition, not a second destination.
    from . import fixture_published_context as binding

    _check(type(payload) is bytes and type(source_wire) is bytes
           and type(pin) is str and type(approval) is int and approval > 0)
    source = json.loads(source_wire)
    _check(type(source) is dict and canonical(source) == source_wire
           and source["recipient"] == binding._BOB.principal_id
           and source["recipient_project"] == binding._BOB.project_id
           and source["task"] == binding.TASK_ID and source["task_revision"] == 1
           and source["task_sha256"] == digest(binding.TASK_BYTES)
           and source["purpose"] == binding._PURPOSE and source["field"] == binding._FIELD
           and source["route"] == "ref" and source["sha256"] == binding._PIN
           and source["span"] == [0, binding._SIZE])
    op, expected_pin, _ = binding._operation(source)
    _check(expected_pin == pin and op.destination == binding._FIELD)

    # Compare the whole reviewed encoding, not just a field or a supplied hash.
    # The note stays context data, never part of the parsed task intent.
    expected = {
        "profile": "DF-W08-CONTEXT/1",
        "task_utf8": binding.TASK_BYTES.decode("utf-8"),
        "intent": json.loads(binding._intent()),
        "context": {"published_note": binding._PUBLIC.decode("utf-8")},
        "source": source,
        "preparation": {"operation_sha256": pin, "approval_ref": approval,
                        "dispatched": False},
    }
    _check(payload == canonical(expected))
    return True
