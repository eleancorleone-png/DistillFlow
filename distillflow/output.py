"""Bounded local output and explicitly requested W06 explanation fixtures."""
from dataclasses import asdict, dataclass

from .channels import RouteApproval, RouteEvaluation, RouteRequest, SyntheticRoute
from .contracts import SyntheticRequest
from .state import canonical, digest


@dataclass(frozen=True)
class FrozenResult:
    project: str
    task: str
    revision: str
    status: str
    facts: tuple[str, ...]
    constraints: tuple[str, ...]
    permission: str
    errors: tuple[str, ...]
    evidence_refs: tuple[str, ...]
    acceptance: str
    next_action: str

    def __post_init__(self):
        for value in (self.project, self.task, self.revision, self.permission,
                      self.acceptance, self.next_action):
            if type(value) is not str or not value.strip():
                raise ValueError("missing result field")
        for group in (self.facts, self.constraints, self.errors, self.evidence_refs):
            if type(group) is not tuple or any(type(item) is not str or not item.strip() for item in group):
                raise ValueError("invalid result items")
        if self.status not in ("complete", "partial", "blocked", "failed"):
            raise ValueError("invalid result status")
        if self.status != "complete" and not self.errors:
            raise ValueError("missing failure reason")

    def compact(self):
        return canonical(asdict(self))

    @property
    def reference(self):
        return "fixture:result:" + digest(self.compact())


@dataclass(frozen=True)
class OutputView:
    # Local control receipt. Only visible is charged against the output byte limit.
    source: FrozenResult
    visible: bytes
    status: str
    reason: str
    representation: str
    route: RouteEvaluation | None
    explanation_units: int | None
    total_units: int | None

    @property
    def explanation_status(self):
        if self.representation == "explanation":
            return "fixture_complete"
        if self.reason in ("default", "output_byte_limit"):
            return "not_requested"
        if self.route and self.route.receipt and self.route.receipt.outcome == "unknown":
            return "partial"
        return "blocked"

    @property
    def visible_sha256(self):
        return digest(self.visible)

    def resolve(self, reference):
        if reference != self.source.reference:
            raise KeyError(reference)
        return self.source.compact()


def _nonnegative(number):
    return type(number) is int and number >= 0


def explanation_request(source, language, max_bytes, budget_units, prior_units=0):
    """Build the exact request for trusted fixture setup to approve separately."""
    if (type(source) is not FrozenResult or language not in ("en", "zh")
            or not all(_nonnegative(n) for n in (budget_units, prior_units, max_bytes))
            or prior_units > budget_units):
        raise ValueError("invalid explanation request")
    content = canonical({"source": asdict(source), "source_ref": source.reference,
                         "language": language, "purpose": "explain", "max_bytes": max_bytes,
                         "prior_units": prior_units, "budget_units": budget_units})
    fixture = SyntheticRequest("1", "w06-explanation-v1", content.decode("utf-8"))
    return RouteRequest(source.project, source.task, source.revision, fixture,
                        budget_units - prior_units)


_FIELDS = ("project", "task", "revision", "status", "facts", "constraints", "permission",
           "errors", "evidence_refs", "acceptance", "next_action")
_LABELS = {
    "en": ("Project", "Task", "Revision", "Status", "Result", "Constraints", "Permission",
           "Errors", "Evidence", "Acceptance", "Next action"),
    "zh": ("项目", "任务", "修订", "状态", "结果", "约束", "权限", "错误", "证据", "验收", "下一步"),
}


def _explanation_fixture(source, language):
    # The labels are localized. Values remain exact JSON literals, including
    # negatives, qualifiers, numbers, evidence locators and failure states.
    lines = [label + ": " + canonical(getattr(source, key)).decode("utf-8")
             for key, label in zip(_FIELDS, _LABELS[language])]
    return "\n".join(lines).encode("utf-8")


def render_output(source, *, max_bytes, language=None, approval=None, endpoints=(),
                  now=0, budget_units=0, prior_units=0):
    """One in-process display operation. language=None requests compact output."""
    if type(source) is not FrozenResult or not all(_nonnegative(n) for n in (
            max_bytes, now, budget_units, prior_units)):
        raise ValueError("invalid output policy")
    full = source.compact()
    visible, mode, status, reason = full, "compact", source.status, "default"
    if len(full) > max_bytes:
        ref = canonical({"status": source.status, "ref": source.reference})
        visible = ref if len(ref) <= max_bytes else b""
        mode = "reference" if visible else "empty"
        status, reason = ("partial" if visible else "blocked"), "output_byte_limit"

    def view(why, route=None, units=0):
        total = None if units is None else prior_units + units
        return OutputView(source, visible, status, why, mode, route, units, total)

    if language is None:
        return view(reason)
    if language not in _LABELS:
        return view("unsupported_language")
    if type(approval) is not RouteApproval:
        return view("explanation_permission_required")
    if prior_units > budget_units:
        return view("budget_exhausted")
    # This renderer has a known exact length, so denial can happen before even
    # a synthetic channel evaluation. No generated text is exposed on denial.
    size = sum(len(label.encode("utf-8")) + 2 + len(canonical(getattr(source, key)))
               for key, label in zip(_FIELDS, _LABELS[language])) + len(_FIELDS) - 1
    if size > max_bytes:
        return view("explanation_byte_limit")
    try:
        request = explanation_request(source, language, max_bytes, budget_units, prior_units)
    except ValueError:
        # A retained result can have scope labels outside the W05 request contract.
        return view("route_request_ineligible")
    route = SyntheticRoute(request, endpoints).evaluate(approval, now)
    receipt = route.receipt
    if receipt is None:
        return view(route.decision.reason, route)
    units = receipt.attempt_cost_units
    if receipt.error:
        return view(receipt.error.code, route, units)
    if receipt.result.text != request.fixture.text or receipt.result.fixture_id != request.fixture.fixture_id:
        return view("source_verification_failed", route, units)
    sample = _explanation_fixture(source, language)
    if len(sample) != size:
        return view("explanation_length_mismatch", route, units)
    return OutputView(source, sample, source.status, "synthetic_explanation", "explanation",
                      route, units, prior_units + units)
