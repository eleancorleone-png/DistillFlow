"""R34 quality-gated, non-billing summary of a preregistered campaign."""
from decimal import Decimal
from datetime import datetime, timedelta, timezone

from distillflow._ollama import count


def _exact_usage(row):
    receipt = row.get("receipt") or {}
    if receipt.get("status") != "COMPLETE":
        return None
    use = receipt["usage"]
    inp, out, total = (count(use[k]) for k in ("input","output","total"))
    if inp + out != total:
        raise ValueError("inconsistent reported total")
    return {"input": inp, "output": out, "total": total}


def _provably_offpeak(row):
    # Only use a window that is off-peak on *all* Beijing calendar days.
    try:
        a, b = [datetime.fromisoformat(row[k]).astimezone(timezone(timedelta(hours=8)))
                for k in ("started_utc","finished_utc")]
        return a.date() == b.date() and a <= b and b.hour < 9
    except (KeyError,ValueError,TypeError):
        return False


def evaluate(plan, rows):
    """All declared arms stay in the denominator. Unknown never becomes zero."""
    index = {}
    expected = [(s["id"], arm) for s in plan["public_tasks"] for arm in s["order"]]
    for i, row in enumerate(rows, 1):
        if i > len(expected) or row["sequence"]!=i or (row["id"], row["arm"])!=expected[i-1]:
            raise ValueError("out of preregistered order")
        index[expected[i-1]] = row
    pairs=[]
    aggregate = {"original": {"input":0,"output":0,"total":0}, "optimized": {"input":0,"output":0,"total":0}}
    for case in plan["public_tasks"]:
        arms = [index.get((case["id"], arm), {}) for arm in ("original","optimized")]
        use = [_exact_usage(row) for row in arms]
        eligible = all(u is not None and row.get("quality_pass") is True
                       and row["receipt"].get("finish") == "stop" for u,row in zip(use,arms))
        delta = (dict((k,use[0][k]-use[1][k]) for k in use[0]) if eligible else None)
        cost = None
        if eligible:
            for side, u in zip(("original","optimized"),use):
                for k,n in u.items(): aggregate[side][k] += n
            tariff = "off_peak" if all(_provably_offpeak(row) for row in arms) else None
            if tariff and all(arm["receipt"].get("priced_cny") is not None for arm in arms):
                values = [arm["receipt"]["priced_cny"].get(tariff) for arm in arms]
                if all(value is not None for value in values):
                    cost = str(Decimal(values[0]) - Decimal(values[1]))
        pairs.append({"id":case["id"],"original_pass":arms[0].get("quality_pass"),"optimized_pass":arms[1].get("quality_pass"),
                      "original_provider_usage":use[0],"optimized_provider_usage":use[1],"equal_quality_gate":eligible,
                      "saved_tokens":delta,"saved_by_offpeak_tariff_estimate_cny":cost,
                      "verified_bill_savings_cny":None})
    eligible_count = sum(p["equal_quality_gate"] for p in pairs)
    return {"declared_cases":len(pairs),"attempted_arms":len(rows),"equal_quality_pairs":eligible_count,
            "all_cases_equal_quality":eligible_count==len(pairs) and bool(pairs),"pairs":pairs,
            "quality_passed_arms":sum(row.get("quality_pass") is True for row in rows),
            "eligible_pair_totals":aggregate if eligible_count else None,
            "billing_actual_cny":None,"verified_net_benefit_cny":None}
