"""W10 L0 reuses one exact historical public fixture; not a search engine."""
from dataclasses import asdict, dataclass

from .control import FixturePolicy, Operation, valid_operation
from .execution import SyntheticBroker, safe_resource
from .intent import Source, render_intent
from .state import FixtureAuthority, Session, StateError, digest

LOCAL_MEMORY_KEY = "fixture-w06-literal-boundary"
RENDER_LIMIT = 8192


@dataclass(frozen=True)
class AssetPin:
    history_commit: str
    history_path: str
    project_id: str
    scope: str
    resource: str
    version: int
    classification: str
    content_sha256: str
    byte_count: int


PIN = AssetPin(
    "963685eecf5599109d6c8837c550fdc153bff5fc",
    "tests/test_W06.py::IntentTests.test_clarification_and_literal_near_misses",
    "fixture-w10", "fixture-l0", "fixtures/w06-literal.txt", 1, "synthetic_local_only",
    "0d8e0b2186763ef62de16052c21ddcca0f595454e16203c996651ebb48caea07", 42,
)


def _hold(phase, observation, reason, **evidence):
    return {"status": "HOLD", "phase": phase, "read_observation": observation,
            "reason": reason, "formal_acceptance": False, **evidence}


def _bound_read(operation, pin):
    return (type(operation) is Operation and type(operation.session) is Session
            and all(type(getattr(operation, name)) is str for name in (
                "task", "action", "resource", "classification", "destination", "expected_digest"
            )) and valid_operation(operation)
            and operation.action == "read" and operation.session.project_id == pin.project_id
            and operation.task == pin.scope and operation.resource == pin.resource
            and safe_resource(operation.resource) and operation.expected_revision == pin.version
            and operation.classification == pin.classification
            and operation.expected_digest == pin.content_sha256
            and operation.destination == "" and operation.payload == b"")


def _read_witness(operation, response, *, pin=PIN):
    r = response.get("receipt") if type(response) is dict else None
    if not (type(r) is dict and type(r.get("sequence")) is int and r["sequence"] > 0
            and type(r.get("approval_ref")) is int and r["approval_ref"] > 0
            and r.get("action") == "read" and r.get("outcome") == "allowed_synthetic"
            and r.get("operation_digest") == operation.binding()
            and r.get("project") == operation.session.project_id
            and r.get("principal") == operation.session.principal_id
            and r.get("task") == operation.task and r.get("task_revision") == operation.task_revision
            and r.get("policy_revision") == "W03-001"
            and r.get("content_digest") == pin.content_sha256
            and r.get("before_revision") == r.get("after_revision") == pin.version
            and r.get("before_size") == r.get("after_size") == pin.byte_count
            and r.get("classification") == pin.classification and r.get("destination") == ""
            and r.get("external_effect") is False):
        return None
    return {"operation_sha256": operation.binding(), "content_sha256": r["content_digest"],
            "read_receipt_ref": r["sequence"], "source": asdict(pin)}


def review_local_asset(key, *, broker, operation, ticket, expected_pin):
    """Use an already-issued W03 read ticket once; never configure or grant access.

    The candidate field of a successful result is the local W06 JSON rendering,
    not a grant or persistent artifact. There is no stored-result retrieval API.
    """
    if type(key) is not str or key != LOCAL_MEMORY_KEY:
        return _hold("ingress", "NO_READ_REQUESTED", "UNKNOWN_ASSET_KEY")
    if (type(expected_pin) is not AssetPin
            or any(type(getattr(expected_pin, key)) is not type(value)
                   or getattr(expected_pin, key) != value for key, value in asdict(PIN).items())):
        return _hold("ingress", "NO_READ_REQUESTED", "ASSET_PIN_MISMATCH")
    if (type(broker) is not SyntheticBroker or type(broker.policy) is not FixturePolicy
            or type(broker.policy.authority) is not FixtureAuthority or not _bound_read(operation, PIN)):
        return _hold("ingress", "NO_READ_REQUESTED", "UNSUPPORTED_ASSET_OR_OPERATION")
    authority = broker.policy.authority
    with authority._lock:
        epoch = authority.acl_revision
        try:
            response = broker.perform(operation, ticket)
        except StateError:
            return _hold("broker", "NO_ACCEPTED_READ", "READ_NOT_AUTHORIZED_OR_CURRENT")
        except Exception:
            return _hold("broker", "UNVERIFIED", "READ_OUTCOME_UNVERIFIED")
        witness = _read_witness(operation, response)
        if witness is None:
            return _hold("broker", "UNVERIFIED", "READ_WITNESS_UNVERIFIED")
        raw = response.get("content")
        if type(raw) is not bytes or len(raw) != PIN.byte_count or digest(raw) != PIN.content_sha256:
            return _hold("render", "RECORDED", "UNVERIFIED_SOURCE_BYTES", **witness)
        try:
            rendered = render_intent(Source.capture(operation.task, raw), representation="json",
                                     limit=RENDER_LIMIT, allow_raw_fallback=False)
            if (rendered.mode != "json" or type(rendered.payload) is not bytes or not rendered.payload
                    or len(rendered.payload) > RENDER_LIMIT or rendered.source_sha256 != PIN.content_sha256):
                return _hold("render", "RECORDED", "RENDER_NOT_VALIDATED", **witness)
            candidate = rendered.payload.decode("utf-8", errors="strict")
        except Exception:
            return _hold("render", "RECORDED", "RENDER_NOT_VALIDATED", **witness)
        try:
            # Existing W03 authority and task/stop policy; no second ticket is
            # issued, consumed or used for another read.
            broker.policy._current(operation)
            if authority.acl_revision != epoch:
                return _hold("render", "RECORDED", "AUTHORITY_CHANGED", **witness)
        except StateError:
            return _hold("render", "RECORDED", "AUTHORITY_CHANGED", **witness)
        return {"status": "LOCAL_ASSET_REUSED", "phase": "rendered", "read_observation": "RECORDED",
                "candidate": candidate, "output_sha256": digest(rendered.payload),
                "formal_acceptance": False, **witness}
