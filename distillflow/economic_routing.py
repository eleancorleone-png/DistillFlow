"""Conservative route advice for trusted, reconciled R34 text receipts.

Do not use as a sender, retry grant, billing verifier or selector for other tasks.
The caller supplies independently graded booleans. Every tariff comparison holds
output and input counts fixed, varies cache hits and compares the same rate band.
Neither future cache state nor future model quality can be inferred from a pair.
"""
import re

from ._ollama import count, is_digest, require
from .deepseek import _RATES, _VERSION, _money, _price

_SCOPE = ("project_sha256", "task_sha256", "manifest_sha256", "settings_sha256")
_BIND = ("prompt_sha256", "request_sha256", "selection_sha256",
         "provider_id_sha256", "result_sha256", "response_sha256")


def _amount(nano):
    return ("-" if nano < 0 else "") + _money(abs(nano))


def _bands(nano):
    # Both R34 peak nanoyuan rates and their differences are even.
    return {"peak": _amount(nano), "off_peak": _amount(nano // 2)}


def _fee(model, usage, cached):
    return _price(model, {**usage, "cached_input": cached,
                          "uncached_input": usage["input"] - cached})


def _usage(row):
    require(type(row) is dict and row["status"] == "COMPLETE" and
            count(row["generate_requests"], 1) == 1 and
            row["semantics"] == "deepseek.chat.completions/v1" and
            row["tariff"] == _VERSION and type(row["model"]) is str and
            row["model"] in _RATES, "INCOMPLETE_OR_UNSUPPORTED")
    require(type(row["attempt_id"]) is str and
            re.fullmatch(r"r33-[a-f0-9]{32}", row["attempt_id"]) and
            all(is_digest(row[k]) for k in _SCOPE + _BIND), "BINDING")
    use = row["usage"]
    require(type(use) is dict, "USAGE")
    inp = count(use["input"], 1048576)
    limit = count(row["max_tokens"], 8192)
    out = count(use["output"], limit)
    hit = count(use["cached_input"], inp)
    miss = count(use["uncached_input"], inp)
    require(limit and inp and inp == hit + miss and
            count(use["total"]) == inp + out, "USAGE")
    result = dict(input=inp, output=out, total=inp+out,
                  cached_input=hit, uncached_input=miss)
    for k in ("reasoning", "safety"):
        result[k] = None if use.get(k) is None else count(use[k], out)
    fee = _fee(row["model"], result, hit)
    require(row["priced_cny"] == {**_bands(fee), "actual": None}, "PRICE")
    return result, fee


def assess_pair(original, optimized, *, quality, overhead=None):
    """Describe both arms, never filter failed cases out of the denominator.

    'route' advises on a context choice for a future, separately authorized
    task only. Missing/uncertain records never allow resending either attempt.
    Only recommend the reduced context if cheaper even against a fully cached
    original and a fully uncached candidate at the observed token counts.
    """
    report = dict(route="original", reason="INCOMPLETE_OR_INVALID", comparable=False,
                  quality_gate=False, observed=None, cache_scenarios=None, overhead=None,
                  authorized_dispatch=False, billing_actual_cny=None, net_benefit_cny=None,
                  forecast="FIXED_OBSERVED_TOKEN_COUNTS_SAME_TARIFF_BAND",
                  future_cache="UNKNOWN")
    try:
        require(type(quality) is tuple and len(quality) == 2 and
                all(q is None or type(q) is bool for q in quality), "QUALITY")
        if overhead is not None:
            require(type(overhead) is dict, "OVERHEAD")
            report["overhead"] = {k: count(overhead[k], 2**63-1)
                                  for k in ("wall_ns", "process_cpu_ns")}
        a, left = _usage(original)
        b, right = _usage(optimized)
        require(all(original[k] == optimized[k] for k in _SCOPE +
                    ("model", "max_tokens", "semantics", "tariff")) and
                all(original[k] != optimized[k] for k in
                    ("attempt_id", "provider_id_sha256")), "INCOMPARABLE")
    except (ValueError, KeyError, TypeError):
        return report

    model = original["model"]
    # Counterfactual cost differences, not measurements, not a bound on other prompts.
    cold = _fee(model, a, 0) - _fee(model, b, 0)
    worst = _fee(model, a, a["input"]) - _fee(model, b, 0)
    best = _fee(model, a, 0) - _fee(model, b, b["input"])
    delta = {k: a[k]-b[k] for k in ("input","output","total","cached_input","uncached_input")}
    gate = all(quality) and original.get("finish") == optimized.get("finish") == "stop"
    report.update(
        comparable=True, quality_gate=gate,
        observed=dict(original=a, optimized=b, quality=list(quality),
                      original_tariff_cny=_bands(left), optimized_tariff_cny=_bands(right),
                      token_delta=delta, tariff_delta_cny=_bands(left-right),
                      direction="original_minus_optimized"),
        cache_scenarios=dict(all_miss_delta_cny=_bands(cold),
                             worst_delta_cny=_bands(worst), best_delta_cny=_bands(best)),
    )
    if not gate:
        report["reason"] = "QUALITY_OR_FINISH"
    elif any(original[k] == optimized[k] for k in
             ("prompt_sha256", "selection_sha256", "request_sha256")):
        report["reason"] = "UNCHANGED_CONTEXT"
    elif delta["total"] <= 0:
        report["reason"] = "NO_TOTAL_REDUCTION"
    elif left <= right:
        report["reason"] = "NO_OBSERVED_TARIFF_GAIN"
    elif worst <= 0:
        report["reason"] = "CACHE_SENSITIVE"
    else:
        report.update(route="optimized", reason="ROBUST_AT_FIXED_COUNTS")
    return report


def choose_context(original_selection, optimized_selection, assessment):
    """Pure, non-dispatching chooser. Supply assess_pair's result for this exact
    trusted pair, never arbitrary persisted/user input or a different project.
    """
    if (type(assessment) is dict and assessment.get("route") == "optimized"
            and assessment.get("reason") == "ROBUST_AT_FIXED_COUNTS"
            and assessment.get("comparable") is True
            and assessment.get("quality_gate") is True):
        return optimized_selection
    return original_selection
