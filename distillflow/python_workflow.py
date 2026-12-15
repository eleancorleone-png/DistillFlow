"""Product-facing bounded Python selection plus reuse of exact-scope evidence.

Advice only. Important non-import requirements (policies, call sites, history)
must be named explicitly. Caller still grants public-data dispatch separately.
An observed recommendation is conditional on fixed token counts, not an SLA.
"""
from .economic_routing import assess_pair, choose_context
from .local_inference import _prepare
from .python_selection import select_python_context


def advise_python_context(view, *, allowed, roots, task, required=(), feedback=None):
    """Return planned original and reduced contexts and a safe recommendation.

    Optional trusted feedback is a dict with original/optimized reconciled
    receipts, independent quality tuple and the settings SHA selected for the
    next request. Do not pass arbitrary model replies as trusted feedback.
    No provider calls and no automatic replay or extra dispatch here.
    """
    plan=select_python_context(view,allowed=allowed,roots=roots,required=required,task=task)
    result={"selection":plan["original"],"candidate":plan["optimized"],
            "route":"original","reason":plan["fallback_reason"] or "NO_EXACT_TRUSTED_EVIDENCE",
            "assessment":None,"authorized_dispatch":False}
    if feedback is None or plan["original"]==plan["optimized"]:
        return result
    try:
        exact=("task_sha256","manifest_sha256","prompt_sha256","selection_sha256")
        for kind in ("original","optimized"):
            _, facts=_prepare(view,task,plan[kind],{})
            receipt=feedback[kind]
            if (any(receipt[k]!=facts[k] for k in exact) or
                    receipt["settings_sha256"]!=feedback["settings_sha256"]):
                result["reason"]="EVIDENCE_SCOPE_MISMATCH"
                return result
        score=assess_pair(feedback["original"],feedback["optimized"],
                          quality=feedback["quality"],overhead=feedback.get("overhead"))
    except (ValueError,TypeError,KeyError):
        result["reason"]="INVALID_TRUSTED_EVIDENCE"
        return result
    result["selection"]=choose_context(plan["original"],plan["optimized"],score)
    result["route"]=score["route"]
    result["reason"]=score["reason"]
    result["assessment"]=score
    return result
