"""Read-only accounting over reconciled local receipts, independent of W06."""
from dataclasses import dataclass
from decimal import Context, Decimal, localcontext
import re

from ._ollama import is_digest, require


@dataclass(frozen=True)
class UsdRate:
    version: str
    model: str
    artifact_sha256: str
    input_per_million: Decimal
    output_per_million: Decimal


@dataclass(frozen=True)
class FeeEvidence:
    project_sha256: str
    attempt_id: str
    request_sha256: str
    result_sha256: str
    evidence_sha256: str
    authority: str
    currency: str
    amount: Decimal


def _label(value):
    return type(value) is str and re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", value)


def _amount(value):
    require(type(value) is Decimal and value.is_finite() and not value.is_signed()
            and -12 <= value.as_tuple().exponent <= 12 and value < 10**12, "AMOUNT")
    return value


def account(row, rate, fee):
    usage = row["usage"]
    computed = actual = None
    if rate is not None:
        require(type(rate) is UsdRate and _label(rate.version)
                and rate.model == row["model"] and rate.artifact_sha256 == row["artifact_sha256"],
                "RATE_SCOPE")
        inp, out = _amount(rate.input_per_million), _amount(rate.output_per_million)
        if usage is not None:
            with localcontext(Context(prec=48)):
                amount = (usage["input"] * inp + usage["output"] * out) / 1_000_000
            computed = dict(amount=amount, currency="USD", version=rate.version,
                            input_per_million=inp, output_per_million=out, authority="computed")
    if fee is not None:
        grades = ("fixture",) if row["synthetic"] else ("operator_report", "provider_statement")
        require(type(fee) is FeeEvidence and usage is not None
                and fee.project_sha256 == row["project_sha256"]
                and fee.attempt_id == row["attempt_id"]
                and fee.request_sha256 == row["request_sha256"]
                and fee.result_sha256 == row["result_sha256"]
                and is_digest(fee.evidence_sha256) and fee.authority in grades
                and type(fee.currency) is str and re.fullmatch("[A-Z]{3}", fee.currency),
                "FEE_SCOPE")
        actual = dict(amount=_amount(fee.amount), currency=fee.currency, authority=fee.authority,
                      evidence_sha256=fee.evidence_sha256, verified=False)
    return dict(receipt=row, synthetic=row["synthetic"], estimate=row["estimate"],
                usage=usage, computed=computed, actual_fee=actual, billing_verified=False,
                local_api_fee="NOT_APPLICABLE" if fee is None else "SUPPLIED_UNVERIFIED")


def compare_arms(left, right, evaluator, quality, rate, fees):
    require(_label(evaluator) and type(quality) is tuple and len(quality) == 2
            and all(q is None or type(q) is bool for q in quality)
            and type(fees) is tuple and len(fees) == 2, "EVALUATION")
    a, b = account(left, rate, fees[0]), account(right, rate, fees[1])
    keys = ("project_sha256", "task_sha256", "manifest_sha256", "settings_sha256",
            "artifact_sha256", "port", "semantics", "synthetic")
    comparable = (left["attempt_id"] != right["attempt_id"]
                  and all(left[k] == right[k] for k in keys))
    complete = comparable and all(r["status"] == "COMPLETE" for r in (left, right))
    delta = cost = None
    if complete:
        delta = {k: a["usage"][k] - b["usage"][k] for k in ("input", "output", "total")}
        kind = "actual_fee" if any(f is not None for f in fees) else "computed"
        x, y = a[kind], b[kind]
        if x and y and x["currency"] == y["currency"] and x["authority"] == y["authority"]:
            with localcontext(Context(prec=48)):
                cost = dict(amount=x["amount"] - y["amount"], currency=x["currency"],
                            authority=x["authority"], billing_verified=False)
    synthetic = a["synthetic"] or b["synthetic"]
    passed = (complete and all(quality) and left["finish"] == right["finish"] == "stop")
    return dict(baseline=a, candidate=b, evaluator=evaluator, quality=quality,
                synthetic=synthetic, comparable=comparable, quality_passed=passed,
                direction="baseline_minus_candidate", token_delta=delta, cost_delta=cost,
                token_reduction_observed=bool(passed and not synthetic and delta["total"] > 0),
                net_benefit=None, benefit_claim=False)
