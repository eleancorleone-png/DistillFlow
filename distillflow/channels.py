"""Offline W05 channel selection and single-call synthetic fixture evaluation."""

from dataclasses import asdict, dataclass, field
from hashlib import sha256
from json import dumps
from threading import Lock

from .contracts import ErrorEnvelope, SyntheticRequest, SyntheticResult
from .synthetic import EchoFixture


EVIDENCE_KIND = "synthetic_only"
_SUPPORTED_CAPABILITIES = frozenset({"text_echo", "multiline_text"})
# Match str.splitlines() boundaries, including one at the end of the input.
_LINE_BOUNDARY_CHARS = "\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"


def _binding(record):
    payload = dumps(asdict(record), sort_keys=True, separators=(",", ":"))
    return sha256(payload.encode("ascii")).hexdigest()


def _label(value):
    return type(value) is str and bool(value.strip()) and len(value) <= 256


def _number(value):
    return type(value) is int and value >= 0


def _labels(values):
    return type(values) is tuple and all(_label(value) for value in values)


def _fixture_ref(value):
    return _label(value) and value.startswith("fixture:") and bool(value[8:].strip())


def _require(condition, message):
    if not condition:
        raise ValueError(message)


@dataclass(frozen=True)
class AdapterCapability:
    channel_id: str
    model_id: str
    model_version: str
    adapter_version: str
    price_version: str
    attempt_units: int
    max_input_chars: int
    capabilities: tuple[str, ...]
    provider_id: str = "fixture"
    protocol_version: str = "1"
    channel_kind: str = "synthetic"
    evidence_kind: str = field(default=EVIDENCE_KIND, init=False)

    def __post_init__(self):
        _require(all(_label(value) for value in (
            self.channel_id, self.model_id, self.model_version, self.adapter_version,
            self.price_version, self.provider_id, self.protocol_version, self.channel_kind,
        )), "invalid adapter identity")
        _require(_number(self.attempt_units) and _number(self.max_input_chars)
                 and self.max_input_chars > 0, "invalid adapter limits")
        _require(_labels(self.capabilities) and self.capabilities
                 and len(set(self.capabilities)) == len(self.capabilities),
                 "invalid capabilities")

    def binding(self):
        return _binding(self)


@dataclass(frozen=True)
class Qualification:
    adapter_binding: str
    status: str
    evidence_ref: str
    valid_from: int
    expires_at: int
    scope: str = EVIDENCE_KIND
    evidence_kind: str = field(default=EVIDENCE_KIND, init=False)

    def __post_init__(self):
        _require(_labels((self.adapter_binding, self.status, self.scope))
                 and _fixture_ref(self.evidence_ref)
                 and self.status in ("supported_and_authorized", "unsupported", "unknown")
                 and _number(self.valid_from) and _number(self.expires_at)
                 and self.valid_from < self.expires_at, "invalid qualification")


@dataclass(frozen=True)
class RouteRequest:
    project_id: str
    task_id: str
    task_revision: str
    fixture: SyntheticRequest
    budget_units: int
    required_capabilities: tuple[str, ...] = ("text_echo",)

    def __post_init__(self):
        _require(_labels((self.project_id, self.task_id, self.task_revision))
                 and _number(self.budget_units) and _labels(self.required_capabilities),
                 "invalid route request")
        _require(type(self.fixture) is SyntheticRequest and self.fixture.schema_version == "1"
                 and _label(self.fixture.fixture_id) and type(self.fixture.text) is str,
                 "invalid synthetic fixture")

    def binding(self):
        return _binding(self)


@dataclass(frozen=True)
class RouteApproval:
    approval_ref: str
    request_binding: str
    adapter_bindings: tuple[str, ...]
    limit_units: int
    valid_from: int
    expires_at: int
    policy_revision: str

    def __post_init__(self):
        _require(_fixture_ref(self.approval_ref)
                 and _labels((self.request_binding, self.policy_revision))
                 and _labels(self.adapter_bindings) and _number(self.limit_units)
                 and _number(self.valid_from) and _number(self.expires_at)
                 and self.valid_from < self.expires_at, "invalid route approval")


def map_retry(code: str, evidence_ref: str | None = None) -> ErrorEnvelope:
    """Interpret fixture observations. A hint never grants execution authority."""
    if _fixture_ref(evidence_ref):
        if code == "fixture_unavailable_before_effect":
            return ErrorEnvelope(code, "explicit_control_review", "no_effect",
                                 "recheck_qualification_approval_and_budget", evidence_ref)
        if code == "fixture_rejected_before_effect":
            return ErrorEnvelope(code, "never", "no_effect", "stop", evidence_ref)
    return ErrorEnvelope("effect_unknown", "reconcile_first", "unknown",
                         "reconcile_without_replay", evidence_ref if _fixture_ref(evidence_ref) else None)


@dataclass(frozen=True)
class SyntheticEndpoint:
    capability: AdapterCapability
    qualification: Qualification | None = None
    available: bool = True
    fixture_outcome: str = "echo"

    def __post_init__(self):
        _require(type(self.capability) is AdapterCapability
                 and (self.qualification is None or type(self.qualification) is Qualification)
                 and type(self.available) is bool
                 and self.fixture_outcome in (
                     "echo", "unavailable_before_effect", "rejected_before_effect",
                     "ambiguous_effect",
                 ), "invalid synthetic endpoint")

    def _evaluate(self, request, evidence_ref):
        if self.fixture_outcome == "echo":
            return EchoFixture().echo(request), None
        return None, map_retry("fixture_" + self.fixture_outcome, evidence_ref)


@dataclass(frozen=True)
class CandidateRecord:
    capability: AdapterCapability
    qualification: Qualification | None
    disposition: str


@dataclass(frozen=True)
class RouteDecision:
    request_binding: str
    approval: RouteApproval
    evaluated_at: int
    preferred_channel: str | None
    candidates: tuple[CandidateRecord, ...]
    selected_channel: str | None
    reason: str
    prior_cost_units: int
    remaining_units: int
    evidence_kind: str = field(default=EVIDENCE_KIND, init=False)

    def reference(self):
        return "fixture:decision:" + _binding(self)


@dataclass(frozen=True)
class ProviderRouteReceipt:
    receipt_ref: str
    decision_ref: str
    request_binding: str
    approval_ref: str
    policy_revision: str
    capability: AdapterCapability
    qualification: Qualification
    outcome: str
    attempt_cost_units: int | None
    full_fixture_success_cost_units: int | None
    result: SyntheticResult | None
    error: ErrorEnvelope | None
    evidence_kind: str = field(default=EVIDENCE_KIND, init=False)


@dataclass(frozen=True)
class FallbackRecord:
    request_binding: str
    prior_decision_ref: str
    prior_channel: str
    prior_approval_ref: str
    prior_receipt_ref: str | None
    next_approval_ref: str
    requested_channel: str
    next_decision_ref: str | None
    next_receipt_ref: str | None
    trigger: str
    disposition: str
    prior_cost_units: int | None
    added_cost_units: int | None
    full_fixture_success_cost_units: int | None
    evidence_kind: str = field(default=EVIDENCE_KIND, init=False)


@dataclass(frozen=True)
class RouteEvaluation:
    decision: RouteDecision | None
    receipt: ProviderRouteReceipt | None
    fallback: FallbackRecord | None = None


def _qualified_channel(endpoint, now):
    cap = endpoint.capability
    qualification = endpoint.qualification
    if (cap.channel_kind != "synthetic" or cap.protocol_version != "1"
            or not set(cap.capabilities) <= _SUPPORTED_CAPABILITIES):
        return "unsupported_channel"
    if qualification is None or qualification.status == "unknown":
        return "qualification_unknown"
    if qualification.status == "unsupported":
        return "qualification_unsupported"
    if (qualification.scope != EVIDENCE_KIND or qualification.adapter_binding != cap.binding()
            or not qualification.valid_from <= now < qualification.expires_at):
        return "qualification_out_of_scope"
    return "eligible"


def required_fixture_capabilities(request):
    required = {"text_echo", *request.required_capabilities}
    if any(boundary in request.fixture.text for boundary in _LINE_BOUNDARY_CHARS):
        required.add("multiline_text")
    return tuple(sorted(required))


def _available_within_budget(endpoint, request, remaining):
    cap = endpoint.capability
    if (not set(required_fixture_capabilities(request)) <= set(cap.capabilities)
            or len(request.fixture.text) > cap.max_input_chars):
        return "capability_mismatch"
    if not endpoint.available:
        return "channel_unavailable"
    if cap.attempt_units > remaining:
        return "budget_exceeded"
    return "eligible"


def preview_disposition(endpoint, request, now):
    """Only synthetic availability. No ticket, route decision, counter or effect."""
    _require(type(endpoint) is SyntheticEndpoint and type(request) is RouteRequest
             and _number(now), "invalid fixture preview")
    qualification = _qualified_channel(endpoint, now)
    return (qualification if qualification != "eligible"
            else _available_within_budget(endpoint, request, request.budget_units))


def _disposition(endpoint, request, approval, now, remaining):
    qualification = _qualified_channel(endpoint, now)
    if qualification != "eligible":
        return qualification
    if endpoint.capability.binding() not in approval.adapter_bindings:
        return "approval_scope_denied"
    return _available_within_budget(endpoint, request, remaining)


class SyntheticRoute:
    """One in-memory fixture scenario. Control remains responsible for any lifecycle action."""

    POLICY_REVISION = "W05-001-basic"

    def __init__(self, request: RouteRequest, endpoints: tuple[SyntheticEndpoint, ...]):
        _require(type(request) is RouteRequest and type(endpoints) is tuple, "invalid route scenario")
        registry = {}
        for endpoint in endpoints:
            _require(type(endpoint) is SyntheticEndpoint, "only builtin fixture endpoints are supported")
            channel = endpoint.capability.channel_id
            _require(channel not in registry, "duplicate fixture channel")
            registry[channel] = endpoint
        self._request = request
        self._registry = registry
        self._lock = Lock()
        self._initial = None
        self._fallback = None

    def _evaluate(self, approval, now, preferred, prior_cost, excluded=None):
        _require(type(approval) is RouteApproval and _number(now), "invalid evaluation inputs")
        binding = self._request.binding()
        remaining = min(self._request.budget_units, approval.limit_units) - prior_cost
        valid = (approval.request_binding == binding
                 and approval.policy_revision == self.POLICY_REVISION
                 and approval.valid_from <= now < approval.expires_at)
        records = []
        eligible = []
        for channel, endpoint in sorted(self._registry.items()):
            if not valid:
                disposition = "approval_invalid"
            elif channel == excluded:
                disposition = "prior_channel_excluded"
            else:
                disposition = _disposition(endpoint, self._request, approval, now, remaining)
            records.append(CandidateRecord(endpoint.capability, endpoint.qualification, disposition))
            if disposition == "eligible" and (preferred is None or channel == preferred):
                eligible.append(endpoint)
        selected = min(eligible, key=lambda endpoint: (
            endpoint.capability.attempt_units, endpoint.capability.channel_id,
        ), default=None)
        if selected:
            reason = "explicit_channel" if preferred else "lowest_eligible_fixture_price"
        elif not valid:
            reason = "approval_invalid"
        elif preferred:
            reason = next((row.disposition for row in records
                           if row.capability.channel_id == preferred), "unknown_channel")
        else:
            reason = "no_eligible_channel"
        decision = RouteDecision(binding, approval, now, preferred, tuple(records),
                                 selected.capability.channel_id if selected else None,
                                 reason, prior_cost, max(0, remaining))
        if selected is None:
            return RouteEvaluation(decision, None)

        decision_ref = decision.reference()
        ref = "fixture:receipt:" + decision_ref.rsplit(":", 1)[1]
        result, error = selected._evaluate(self._request.fixture, ref)
        cost = None if error and error.certainty == "unknown" else selected.capability.attempt_units
        receipt = ProviderRouteReceipt(
            ref, decision_ref, binding, approval.approval_ref, approval.policy_revision,
            selected.capability, selected.qualification,
            "fixture_success" if result else error.certainty, cost,
            prior_cost + cost if result else None, result, error,
        )
        return RouteEvaluation(decision, receipt)

    def evaluate(self, approval: RouteApproval, now: int, *, channel_id: str | None = None):
        """Select and evaluate at most one fixture, optionally naming an exact channel."""
        _require(channel_id is None or _label(channel_id), "invalid preferred channel")
        with self._lock:
            _require(self._initial is None, "initial evaluation already recorded")
            self._initial = self._evaluate(approval, now, channel_id, 0)
            return self._initial

    def fallback(self, approval: RouteApproval, now: int, *, channel_id: str):
        """Evaluate one explicitly named alternate after a safe fixture outcome."""
        _require(type(approval) is RouteApproval and _number(now) and _label(channel_id),
                 "invalid fallback inputs")
        with self._lock:
            _require(self._initial is not None and self._fallback is None,
                     "fallback needs an initial decision and may be recorded once")
            decision = self._initial.decision
            receipt = self._initial.receipt
            prior_channel = decision.selected_channel or decision.preferred_channel
            _require(prior_channel is not None, "fallback needs an identified prior channel")
            trigger = receipt.error.code if receipt and receipt.error else decision.reason
            prior_cost = receipt.attempt_cost_units if receipt else 0
            safe_to_consider = (
                receipt.error is not None and receipt.error.retry_class == "explicit_control_review"
                if receipt else decision.reason == "channel_unavailable"
            )
            if receipt and receipt.outcome == "unknown":
                denial = "effect_unknown"
            elif not safe_to_consider:
                denial = "prior_outcome_ineligible"
            elif (channel_id == prior_channel or now < decision.evaluated_at
                  or approval.approval_ref == decision.approval.approval_ref):
                denial = "fresh_scoped_alternate_required"
            else:
                denial = None
            next_evaluation = (self._evaluate(approval, now, channel_id, prior_cost, prior_channel)
                               if denial is None else RouteEvaluation(None, None))
            next_decision = next_evaluation.decision
            next_receipt = next_evaluation.receipt
            record = FallbackRecord(
                decision.request_binding, decision.reference(), prior_channel,
                decision.approval.approval_ref,
                receipt.receipt_ref if receipt else None, approval.approval_ref,
                channel_id, next_decision.reference() if next_decision else None,
                next_receipt.receipt_ref if next_receipt else None,
                trigger, denial or next_decision.reason,
                prior_cost, next_receipt.attempt_cost_units if next_receipt else None,
                next_receipt.full_fixture_success_cost_units if next_receipt else None,
            )
            self._fallback = RouteEvaluation(next_evaluation.decision, next_receipt, record)
            return self._fallback
