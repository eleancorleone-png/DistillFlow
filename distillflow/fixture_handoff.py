"""W09 bounded same-project synthetic continuation, never model dispatch.

Reuse W02 State atomic CAS records, W06 source-bound intent and W05's fixed
offline evaluator. A durable fixture claim with no result is held, not replayed.
Only accepting the public example prevents accidental use as a data export path.
"""
from dataclasses import asdict
import re
from uuid import uuid4

from .channels import AdapterCapability, RouteApproval, RouteRequest, SyntheticEndpoint, SyntheticRoute
from .contracts import Command, SyntheticRequest
from .intent import Source, render_intent
from .state import FixtureAuthority, Session, State, StateError, canonical, digest

PUBLIC_SAMPLE = b"Goal: Continue the synthetic handoff.\n"
PROFILE = "W09-SAME-PROJECT-SYNTHETIC/1"
FALLBACK_PROFILE = "W09-FIXED-FALLBACK/1"
FALLBACK_TASK = "fixture-fallback-028"
FALLBACK_SAMPLE = (
    b"Goal: Continue the public synthetic handoff.\n"
    b"Requirement: Use only the fixed local fixture; no real provider, external send, or cost.\n"
    b"Requirement: Carry forward recorded progress: the public example is selected; no echo has run at suspension.\n"
    b"Requirement: Carry forward pending work: produce one explicitly confirmed synthetic echo.\n"
)
NAME = re.compile(r"fixture-[a-z0-9][a-z0-9-]{0,48}\Z")
HASH = re.compile(r"[0-9a-f]{64}\Z")
CLAIM = re.compile(r"[0-9a-f]{32}\Z")
_CLAIM_SCOPE = ("stage_sha256", "approval_sha256", "endpoint_sha256")
_RESULT_FIELDS = {
    "status", "synthetic_only", "release", "stage_sha256", "claim_sha256", "request_sha256",
    "source_sha256", "result_sha256", "route_receipt", "source_model", "destination_model",
}
_ROUTE_RECEIPT = re.compile(r"fixture:receipt:[0-9a-f]{64}\Z")


class HandoffDenied(ValueError):
    pass


def _check(ok, reason):
    if not ok:
        raise HandoffDenied(reason)


def _name(value):
    return type(value) is str and NAME.fullmatch(value) is not None


def _cap(value):
    return (type(value) is AdapterCapability and value.provider_id == "fixture"
            and value.channel_kind == "synthetic" and value.protocol_version == "1"
            and value.attempt_units == 0 and _name(value.channel_id) and _name(value.model_id))


def _scope(state, actor, task_id):
    _check(type(state) is State and type(state.authority) is FixtureAuthority
           and type(actor) is Session and _name(actor.project_id)
           and _name(actor.principal_id) and _name(task_id), "FIXTURE_SCOPE")


def _key(task, position):
    return "w09-fixture:" + task + ":" + position


def _write(state, actor, task, position, body, *, fault=None):
    key = _key(task, position)
    state.submit(actor, Command("1", key, actor.principal_id, actor.project_id,
                                str(state.revision(actor)), "put_record",
                                {"category": "history", "id": key, "body": body}), fault=fault)


def _public_source(task, profile):
    if profile == PROFILE:
        return PUBLIC_SAMPLE
    _check(profile == FALLBACK_PROFILE and task == FALLBACK_TASK, "FIXTURE_BOUNDARY")
    return FALLBACK_SAMPLE


def _request(state, actor, task, body, *, _profile=PROFILE):
    expected_source = _public_source(task, _profile)
    _check(type(body) is dict and body.get("profile") == _profile
           and body.get("project_id") == actor.project_id
           and body.get("principal_id") == actor.principal_id and body.get("task_id") == task
           and body.get("source_sha256") == digest(expected_source)
           and _name(body.get("source_artifact")), "FIXTURE_BOUNDARY")
    raw = state.read_artifact(actor, body["source_artifact"])
    _check(raw == expected_source, "FIXTURE_SOURCE")
    render = render_intent(Source.capture(task, raw), representation="json", limit=8192)
    _check(bool(render.payload) and digest(render.payload) == body.get("intent_sha256"), "FIXTURE_INTENT")
    request = RouteRequest(actor.project_id, task, body["source_sha256"],
                           SyntheticRequest("1", task, render.payload.decode("utf-8")), 0)
    _check(request.binding() == body.get("destination_request"), "FIXTURE_REQUEST")
    return request


def _records(state, actor, task):
    try:
        return state._w09_history_records(actor, task)
    except StateError as exc:
        if exc.args != ("w09_stage_unattributed",):
            raise
    # Outside the exception context: an SDK caller should not infer foreign
    # ownership from the hidden cause of an otherwise opaque binding denial.
    raise HandoffDenied("FIXTURE_STAGE_BINDING")


def stage(state, actor, *, task_id, source_artifact, source_sha256, source, destination,
          _fallback_plan=None):
    """Commit the exact source/intent and both fixed simulated identities."""
    _scope(state, actor, task_id)
    profile = PROFILE if _fallback_plan is None else FALLBACK_PROFILE
    expected_source = _public_source(task_id, profile)
    _check(_name(source_artifact) and type(source_sha256) is str
           and source_sha256 == digest(expected_source) and _cap(source) and _cap(destination)
           and source.channel_id != destination.channel_id
           and source.model_id != destination.model_id, "FIXTURE_DIRECTION")
    with state.authority._lock:  # same W02 authority; no second persistent ledger
        exact = _records(state, actor, task_id)
        raw = state.read_artifact(actor, source_artifact)
        _check(raw == expected_source, "FIXTURE_SOURCE")
        intent = render_intent(Source.capture(task_id, raw), representation="json", limit=8192)
        _check(bool(intent.payload), "FIXTURE_INTENT")
        request = RouteRequest(actor.project_id, task_id, source_sha256,
                               SyntheticRequest("1", task_id, intent.payload.decode("utf-8")), 0)
        body = dict(profile=profile, project_id=actor.project_id, principal_id=actor.principal_id,
                    task_id=task_id, source_artifact=source_artifact, source_sha256=source_sha256,
                    intent_sha256=digest(intent.payload), source_adapter=source.binding(),
                    destination_adapter=destination.binding(), source_model=source.model_id,
                    destination_model=destination.model_id, destination_request=request.binding())
        if _fallback_plan is not None:
            # Only a fresh stage; the legacy reader requires PROFILE and
            # cannot use this version even before the first claim exists.
            _check(not exact and state.revision(actor) == 1, "FIXTURE_STAGE_CONFLICT")
            body.update(alternate_adapter=_fallback_plan["alternate_adapter"],
                        alternate_model=_fallback_plan["alternate_model"],
                        plan_sha256=digest(canonical(_fallback_plan)))
        prior = exact.get("stage")
        _check(prior is None or prior == body, "FIXTURE_STAGE_CONFLICT")
        if prior is None:
            _write(state, actor, task_id, "stage", body)
        return {"stage_sha256": digest(canonical(body)), "request": request}


def _open(state, actor, task, expected_stage_sha256):
    _check(type(expected_stage_sha256) is str and HASH.fullmatch(expected_stage_sha256), "FIXTURE_STAGE_BINDING")
    exact = _records(state, actor, task)
    stage = exact.get("stage")
    _check(stage is not None and digest(canonical(stage)) == expected_stage_sha256, "FIXTURE_STAGE_BINDING")
    request = _request(state, actor, task, stage)
    claim = exact.get("claim")
    result = exact.get("result")
    if claim is not None:
        _check(set(claim) == {*_CLAIM_SCOPE, "contender"}
               and claim.get("stage_sha256") == expected_stage_sha256
               and claim.get("endpoint_sha256") == stage["destination_adapter"]
               and all(type(claim.get(k)) is str and HASH.fullmatch(claim[k])
                       for k in _CLAIM_SCOPE)
               and type(claim.get("contender")) is str and CLAIM.fullmatch(claim["contender"]),
               "FIXTURE_CLAIM_BINDING")
    if result is not None:
        # The replayed success is the fixed synthetic echo, not evidence of a
        # live provider or independent route receipt provenance.
        _check(claim is not None and set(result) == _RESULT_FIELDS
               and result.get("claim_sha256") == digest(canonical(claim))
               and result.get("stage_sha256") == expected_stage_sha256
               and result.get("request_sha256") == request.binding()
               and result.get("source_sha256") == stage["source_sha256"]
               and result.get("result_sha256") == digest(request.fixture.text.encode("utf-8"))
               and type(result.get("route_receipt")) is str and _ROUTE_RECEIPT.fullmatch(result["route_receipt"])
               and result.get("source_model") == stage["source_model"]
               and result.get("destination_model") == stage["destination_model"]
               and result.get("status") == "FIXTURE_CONTINUED"
               and result.get("synthetic_only") is True and result.get("release") is False,
               "FIXTURE_RESULT_BINDING")
    return stage, request, claim, result


def status(state, actor, *, task_id, expected_stage_sha256):
    """Reopen without touching W05 or mutating State."""
    _scope(state, actor, task_id)
    with state.authority._lock:
        _, _, claim, result = _open(state, actor, task_id, expected_stage_sha256)
        if result is not None:
            return result
        return dict(status="HOLD_NO_REPLAY" if claim is not None else "SUSPENDED",
                    synthetic_only=True, release=False)


def continue_fixture(state, actor, *, task_id, expected_stage_sha256, endpoint, approval, now,
                     _result_fault=None):
    """Commit one bounded continuation. Lost final acknowledgment is read-only replay."""
    _scope(state, actor, task_id)
    _check(type(endpoint) is SyntheticEndpoint and _cap(endpoint.capability)
           and type(approval) is RouteApproval and type(now) is int and now >= 0, "FIXTURE_ROUTE")
    with state.authority._lock:
        stage, request, prior, result = _open(state, actor, task_id, expected_stage_sha256)
        binding = endpoint.capability.binding()
        _check(binding == stage["destination_adapter"]
               and endpoint.capability.model_id == stage["destination_model"]
               and approval.request_binding == request.binding()
               and approval.adapter_bindings == (binding,)
               and approval.policy_revision == SyntheticRoute.POLICY_REVISION
               and approval.limit_units == 0, "FIXTURE_APPROVAL_BINDING")
        scope = dict(stage_sha256=expected_stage_sha256, approval_sha256=digest(canonical(asdict(approval))),
                     endpoint_sha256=binding)

        def replay(prior, result):
            _check(all(prior[k] == scope[k] for k in _CLAIM_SCOPE), "FIXTURE_CLAIM_CONFLICT")
            return result if result is not None else dict(status="HOLD_NO_REPLAY", synthetic_only=True,
                                                         release=False)

        if prior is not None:
            return replay(prior, result)
        _check(approval.valid_from <= now < approval.expires_at, "FIXTURE_APPROVAL_TIME")
        # State.submit's exact idempotent replay is a successful operation,
        # not evidence this caller won a claim. Distinct contender payloads
        # under one W02 command ID cannot both commit or produce that replay.
        claim = dict(scope, contender=uuid4().hex)
        try:
            _write(state, actor, task_id, "claim", claim)
        except StateError as exc:
            if str(exc) not in {"command_conflict", "cas_conflict", "continuity_unconfirmed"}:
                raise
            _, _, competing, known = _open(state, actor, task_id, expected_stage_sha256)
            if competing is None:
                raise
            return replay(competing, known)
        receipt = SyntheticRoute(request, (endpoint,)).evaluate(
            approval, now, channel_id=endpoint.capability.channel_id).receipt
        if (receipt is None or receipt.outcome != "fixture_success" or receipt.result is None
                or receipt.result.fixture_id != task_id or receipt.result.text != request.fixture.text):
            return dict(status="HOLD_NO_REPLAY", synthetic_only=True, release=False)
        result = dict(status="FIXTURE_CONTINUED", synthetic_only=True, release=False,
                      stage_sha256=expected_stage_sha256, claim_sha256=digest(canonical(claim)),
                      request_sha256=request.binding(), source_sha256=stage["source_sha256"],
                      result_sha256=digest(receipt.result.text.encode("utf-8")),
                      route_receipt=receipt.receipt_ref, source_model=stage["source_model"],
                      destination_model=stage["destination_model"])
        _write(state, actor, task_id, "result", result, fault=_result_fault)
        return result
