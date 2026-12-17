"""W09 opt-in installed fixture. No re-entry, execution grant or W04 settlement.

Only the live stack that won both inserts can call W05.fallback. Durable
history is readback evidence, never a way to recreate a scenario or consent.
"""
from contextlib import closing
from dataclasses import asdict, fields, is_dataclass
import hmac
from uuid import uuid4

from . import channels as w05, fixture_handoff as handoff, handoff_review_cli as ui
from .contracts import Command, ErrorEnvelope, SyntheticResult
from .state import FixtureAuthority, Session, State, canonical, digest


_TASK = handoff.FALLBACK_TASK
_PROFILE = handoff.FALLBACK_PROFILE
_POLICY = "W05-001-basic"
_SOURCE = ("fixture-src", "fixture-alpha")
_PRIMARY = ("fixture-dst", "fixture-beta")
_ALTERNATE = ("fixture-alt", "fixture-gamma")
_CODE = "fixture_unavailable_before_effect"


def _need(value):
    if not value:
        raise handoff.HandoffDenied("FIXTURE_FALLBACK_UNCONFIRMED")


def _sha(value):
    return digest(canonical(value))


def _exact(actual, expected):
    # Equality alone would treat False and 0 as equal, and allow impostors.
    _need(type(actual) is type(expected))
    if is_dataclass(expected):
        for field in fields(expected):
            _exact(getattr(actual, field.name), getattr(expected, field.name))
    elif type(expected) is tuple:
        _need(len(actual) == len(expected))
        for left, right in zip(actual, expected):
            _exact(left, right)
    else:
        _need(actual == expected)


def _now():
    return int(ui._now() * 1000)


def _fixed(pair):
    return w05.AdapterCapability(*pair, "1", "1", "fixture-zero", 0, 8192,
                                 ("text_echo", "multiline_text"))


def _endpoints(start, expires):
    def endpoint(pair, mode):
        cap = ui._adapter(*pair)
        _exact(cap, _fixed(pair))
        q = w05.Qualification(cap.binding(), "supported_and_authorized",
                              "fixture:review:" + cap.channel_id, start, expires)
        return w05.SyntheticEndpoint(cap, q, fixture_outcome=mode)
    return (endpoint(_PRIMARY, "unavailable_before_effect"), endpoint(_ALTERNATE, "echo"))


def _decision(request, endpoints, approval, at, index):
    # Derive the only acceptable complete record, without evaluating an endpoint.
    cap = endpoints[index].capability
    channel = cap.channel_id
    dispositions = (("eligible", "approval_scope_denied"),
                    ("prior_channel_excluded", "eligible"))[index]
    candidates = tuple(sorted(
        (w05.CandidateRecord(ep.capability, ep.qualification, disp)
         for ep, disp in zip(endpoints, dispositions)),
        key=lambda row: row.capability.channel_id))
    return w05.RouteDecision(request.binding(), approval, at, channel, candidates,
                             channel, "explicit_channel", 0, 0)


def _verify(actual, request, endpoints, approval, at, prior=None):
    index = int(prior is not None)
    ep = endpoints[index]
    decision = _decision(request, endpoints, approval, at, index)
    ref = decision.reference()
    receipt = "fixture:receipt:" + ref.rsplit(":", 1)[1]
    err = ErrorEnvelope(_CODE, "explicit_control_review", "no_effect",
                        "recheck_qualification_approval_and_budget", receipt)
    echo = link = None
    if prior is not None:
        err = None
        echo = SyntheticResult(_TASK, request.fixture.text)
        link = w05.FallbackRecord(
            request.binding(), prior.decision.reference(), _PRIMARY[0],
            prior.receipt.approval_ref, prior.receipt.receipt_ref, approval.approval_ref,
            _ALTERNATE[0], ref, receipt, _CODE, "explicit_channel", 0, 0, 0)
    expected = w05.ProviderRouteReceipt(
        receipt, ref, request.binding(), approval.approval_ref, _POLICY,
        ep.capability, ep.qualification, "fixture_success" if index else "no_effect",
        0, 0 if index else None, echo, err)
    _exact(actual, w05.RouteEvaluation(decision, expected, link))


def _retain(observed, claim, prior):
    r = observed.receipt
    # The decision-derived receipt reference alone does not bind the outcome.
    # Commit the complete observation, but never serialize a RouteApproval.
    data = dict(status="NO_EFFECT" if prior is None else "FIXTURE_CONTINUED",
                synthetic_only=True, release=False, stage_sha256=claim["stage_sha256"],
                request_sha256=r.request_binding, claim_sha256=_sha(claim),
                evaluation_sha256=_sha(asdict(observed)), outcome=r.outcome,
                route_receipt=r.receipt_ref, cost_units=r.attempt_cost_units,
                receipt_sha256=_sha(asdict(r)), decision_ref=r.decision_ref,
                evaluated_at=observed.decision.evaluated_at,
                qualification_sha256=_sha(asdict(r.qualification)),
                policy_revision=r.policy_revision, source_sha256=digest(handoff.FALLBACK_SAMPLE))
    if prior is None:
        data["error"] = asdict(r.error)
    else:
        data.update(facts_sha256=_sha(prior), fallback=asdict(observed.fallback),
                    result_sha256=digest(r.result.text.encode("utf-8")))
    return data


def _insert(store, actor, records, phase, body):
    key = handoff._key(_TASK, phase)
    revision = len(records) + 1
    command = Command("1", key, actor.principal_id, actor.project_id, str(revision),
                      "put_record", dict(category="history", id=key, body=body))
    # Only loss of the final submit's return can enter retained-result review.
    # A bad acknowledgement, a CAS conflict or any other failure cannot.
    try:
        ack = store.submit(actor, command, _require_insert=True)
    except OSError as exc:
        if phase != "result" or type(exc) is not OSError:
            raise
        return False
    _need(canonical(ack) == canonical(dict(authorization="synthetic_fixture_only",
                                          evidence_ref=key, revision=revision + 1)))
    records[phase] = body
    return True


def _read(store, actor, records, request, pin):
    handoff._scope(store, actor, _TASK)
    exact = store._w09_history_records(actor, _TASK, _fallback=True)
    _need(store.revision(actor) == 1 + len(records)
          and canonical(exact) == canonical(records) and _sha(exact["stage"]) == pin)
    _exact(handoff._request(store, actor, _TASK, exact["stage"], _profile=_PROFILE), request)
    return exact


def _consent(index, pin, request, endpoint, facts, expires, previous, sample):
    name = ("PRIMARY", "ALTERNATE")[index]
    operation = ("PRIMARY_ONLY", "ALTERNATE_ECHO_ONCE")[index]
    details = dict(alternate="/".join(_ALTERNATE), operation=operation, cost_units=0,
                   synthetic_only=True, release=False)
    if index:
        details.update(outcome="no_effect", certainty="no_effect", code=_CODE,
                       retry_class="explicit_control_review", facts_sha256=_sha(facts))
        ui._emit(dict(details, status="PRIMARY_REVIEW"))
    challenge = ui._fresh_challenge()
    _need(type(challenge) is str and handoff.HASH.fullmatch(challenge) and challenge != previous)
    start = sample()
    end = min(expires, start + ui._INPUT_SECONDS * 1000)
    if start >= end:
        raise TimeoutError()
    prompt = dict(details, status="NO_EFFECT" if index else "SUSPENDED", task=_TASK,
                  source="/".join(_SOURCE), destination="/".join(_PRIMARY),
                  writes="LOCAL_FIXTURE_STORE_ONLY", timeout_seconds=ui._INPUT_SECONDS,
                  cancel="CANCEL", request_sha256=request.binding(), stage_sha256=pin,
                  original=handoff.FALLBACK_SAMPLE.decode("ascii"), source_sha256=request.task_revision)
    scope = _sha(dict(display=prompt, challenge=challenge, adapter=endpoint.capability.binding(),
                      start=start, end=end, policy=_POLICY))
    confirm = f"CONFIRM {name} {scope} {challenge}"
    ui._emit(dict(prompt, confirm=confirm))
    choice = ui._read_line((end - sample()) / 1000)
    if choice is None or choice == b"CANCEL":
        return None
    if type(choice) is not bytes or not hmac.compare_digest(choice, confirm.encode("ascii")):
        raise ValueError("CONFIRMATION_REJECTED")
    if not start <= sample() < end:
        raise TimeoutError()
    approval = w05.RouteApproval("fixture:consent:" + scope, request.binding(),
                                 (endpoint.capability.binding(),), 0, start, end, _POLICY)
    return challenge, scope, approval


def run(work, installed_root):
    actor = Session("fixture-owner", "fixture-w09")
    oracle = FixtureAuthority()
    path = ui._new_store(work, installed_root)
    oracle.set_grant(actor, read=True, write=True)
    epoch = oracle.acl_revision
    start = _now()
    expires = start + 2 * ui._INPUT_SECONDS * 1000
    source = ui._adapter(*_SOURCE)
    _exact(source, _fixed(_SOURCE))
    endpoints = _endpoints(start, expires)
    # The two qualifications are issued once, before any approval. Rechecks
    # compare immutable commitments, never extend either validity window.
    endpoints_pin = _sha([asdict(ep) for ep in endpoints])
    dst, alt = (e.capability for e in endpoints)
    _need(len({source.model_id, dst.model_id, alt.model_id}) == 3
          and len({source.channel_id, dst.channel_id, alt.channel_id}) == 3)
    plan = dict(alternate_adapter=alt.binding(), alternate_model=alt.model_id,
                endpoints=[asdict(e) for e in endpoints], policy=_POLICY,
                cost_limit=0, authority_epoch=epoch, condition=_CODE)
    with closing(State(path, oracle, create=True)) as created:
        created.create_project(actor)
        created.submit(actor, Command("1", ui._ARTIFACT, actor.principal_id, actor.project_id,
                       "0", "put_artifact",
                       dict(id=ui._ARTIFACT, bytes_hex=handoff.FALLBACK_SAMPLE.hex(),
                            content_type="text/plain", source="fixture-public",
                            retention_class="synthetic_local_only")))
        staged = handoff.stage(created, actor, task_id=_TASK, source_artifact=ui._ARTIFACT,
                               source_sha256=digest(handoff.FALLBACK_SAMPLE), source=source,
                               destination=dst, _fallback_plan=plan)
        records = created._w09_history_records(actor, _TASK, _fallback=True)
    pin, request = staged["stage_sha256"], staged["request"]
    stage = records["stage"]
    _need(set(records) == {"stage"} and stage["plan_sha256"] == _sha(plan)
          and stage["source_artifact"] == ui._ARTIFACT and stage["source_adapter"] == source.binding()
          and stage["source_model"] == source.model_id and stage["destination_adapter"] == dst.binding()
          and stage["destination_model"] == dst.model_id and stage["alternate_adapter"] == alt.binding()
          and stage["alternate_model"] == alt.model_id)
    route = w05.SyntheticRoute(request, endpoints)
    previous = prior = facts = None
    first_at = last_at = start

    def sample():
        nonlocal last_at
        now = _now()
        _need(type(now) is int and last_at <= now)
        last_at = now
        return now

    def check_route(alternate):
        _need(route._request is request and route.POLICY_REVISION == _POLICY
              and _sha(plan) == stage["plan_sha256"] and route._initial is prior
              and route._fallback is alternate and len(route._registry) == 2)
        _need(_sha([asdict(ep) for ep in endpoints]) == endpoints_pin)
        for ep in endpoints:
            _need(route._registry.get(ep.capability.channel_id) is ep)
        if prior is not None:
            _need(_sha(asdict(prior)) == facts["evaluation_sha256"])

    def check_state(store):
        _need(store.authority is oracle and oracle.acl_revision == epoch
              and not store._closed and not store._db.in_transaction
              and oracle._lease is store._lease and oracle.permits(actor, "read")
              and oracle.permits(actor, "write"))
        store._assert_writer()
        oracle.check_water(store._water())

    def current(store):
        _read(store, actor, records, request, pin)
        check_route(None)
        check_state(store)
        at = sample()
        _need(first_at <= at < expires)
        return at

    finalizing = False
    try:
        for index, endpoint in enumerate(endpoints):
            with closing(ui._reopen(path, oracle)) as store, oracle._lock:
                current(store)
            # Never wait for input with the store open or the authority locked.
            try:
                accepted = _consent(index, pin, request, endpoint, facts, expires, previous, sample)
            except TimeoutError:
                return ui._terminal("UNAVAILABLE", "CONFIRMATION_TIMEOUT")
            except (ValueError, OSError):
                return ui._terminal("UNAVAILABLE", "CONFIRMATION_REJECTED")
            if accepted is None:
                return ui._terminal("CANCELLED", "NOT_CONFIRMED")
            # A parsed challenge is not itself a successful approval return.
            if type(accepted) is not tuple or len(accepted) != 3:
                return ui._terminal("UNAVAILABLE", "CONTINUATION_UNCONFIRMED")
            previous, scope, approval = accepted
            binding = endpoint.capability.binding()
            claim = dict(stage_sha256=pin, approval_sha256=_sha(asdict(approval)),
                         consent_sha256=scope, endpoint_sha256=binding, contender=uuid4().hex)
            if index:
                claim["facts_sha256"] = _sha(facts)

            def authorize(store):
                at = current(store)
                _need(type(approval) is w05.RouteApproval and approval.approval_ref == "fixture:consent:" + scope
                      and approval.request_binding == request.binding()
                      and approval.adapter_bindings == (binding,)
                      and approval.policy_revision == _POLICY and type(approval.limit_units) is int
                      and approval.limit_units == 0
                      and _sha(asdict(approval)) == claim["approval_sha256"]
                      and start <= approval.valid_from <= at < approval.expires_at <= expires
                      and (not index or approval.approval_ref != prior.receipt.approval_ref))
                return at

            with closing(ui._reopen(path, oracle)) as store, oracle._lock:
                authorize(store)
                _insert(store, actor, records, ("claim", "alternate-claim")[index], claim)
                # Re-read the exact winner and sample time again after the commit.
                at = authorize(store)
                call = route.fallback if index else route.evaluate
                observed = call(approval, at, channel_id=endpoint.capability.channel_id)
                _need(observed is (route._fallback if index else route._initial))
                _verify(observed, request, endpoints, approval, at, prior)
                _need(at <= sample() < approval.expires_at and oracle.acl_revision == epoch
                      and _sha(asdict(approval)) == claim["approval_sha256"])
                if index:
                    _need(route._initial is prior and _sha(asdict(prior)) == facts["evaluation_sha256"])
                data = _retain(observed, claim, facts)
                if not index:
                    _insert(store, actor, records, "no-effect", data)
                else:
                    # Freeze independently of the mutable Command payload before
                    # crossing the sole result write boundary. No retry or repair.
                    finalizing = True
                    check_state(store)
                    frozen = canonical(dict(records, result=data))
                    identity = (store.path, store.lineage, store.generation)
                    water = store._water() + 1
                    acknowledged = _insert(store, actor, records, "result", data)
                    _need(type(acknowledged) is bool)
                    check_state(store)
                    _need(store._water() == water)
            if not index:
                with closing(ui._reopen(path, oracle)) as after, oracle._lock:
                    verified = _read(after, actor, records, request, pin)
                    _need(oracle.acl_revision == epoch)
                    prior, facts, first_at = observed, verified["no-effect"], at
                    primary_approval = approval
                continue

            # One readback on both paths. The W02 exact reader checks each
            # command/receipt beside its own history row (revisions 2..6).
            with oracle._lock:
                _need(store._closed and oracle._lease is None)
                with closing(ui._reopen(path, oracle)) as after:
                    check_state(after)
                    _need((after.path, after.lineage, after.generation) == identity)
                    expected = dict(records, result=data)
                    _need(len(expected) == 5 and canonical(expected) == frozen)
                    verified = _read(after, actor, expected, request, pin)
                    _need(canonical(verified) == frozen and after._water() == water)
                    check_state(after)

                # A clean close is part of the gate. The primary's historical
                # approval was spent at first_at; only the alternate must still
                # be current. No fresh approval or provider call occurs here.
                _need(after._closed and oracle._lease is None and oracle.is_active(*identity)
                      and oracle.acl_revision == epoch and oracle.permits(actor, "read"))
                oracle.check_water(water)
                check_route(observed)
                _verify(prior, request, endpoints, primary_approval, first_at)
                _verify(observed, request, endpoints, approval, at, prior)
                _need(_sha(asdict(primary_approval)) == verified["claim"]["approval_sha256"]
                      and _sha(asdict(approval)) == verified["alternate-claim"]["approval_sha256"]
                      and canonical(_retain(prior, verified["claim"], None)) == canonical(verified["no-effect"])
                      and canonical(_retain(observed, verified["alternate-claim"], verified["no-effect"]))
                      == canonical(verified["result"]))
                _need(at <= sample() < approval.expires_at <= expires)
                if not acknowledged:
                    return ui._terminal("RETAINED_RESULT_VERIFIED", "ACK_UNCONFIRMED_NO_REPLAY")
                return ui._terminal("FIXTURE_CONTINUED", "CONFIRMED_SYNTHETIC_FALLBACK")
    except (Exception, KeyboardInterrupt):
        # An exception around readback, validation, close or output is not
        # evidence of a committed result. Never attempt a second final read.
        if not finalizing:
            try:
                with closing(ui._reopen(path, oracle)) as after:
                    rows = after._w09_history_records(actor, _TASK, _fallback=True)
                    if "claim" in rows and "result" not in rows:
                        return ui._terminal("HOLD_NO_REPLAY", "CLAIM_RETAINED_NO_REPLAY")
            except (Exception, KeyboardInterrupt):
                pass
    return ui._terminal("UNKNOWN", "CONTINUATION_UNCONFIRMED")
