"""Tiny policy-counterexample experiment, not runtime evidence or an authorizer."""
from itertools import product
import json

H = ("selected_and_confirmed", "live_grant_for_actor_action_target_at_read",
     "direct_exact_current_read", "stale_rejected_without_payload")
HX = H + ("grant_changed_since_selection", "ordinary_chatgpt")
B = ("original_request_complete", "original_response_complete", "same_occurrence",
     "independent_custody_control", "sender_write_excluded",
     "authorized_distinct_read_after_producer_exit")
BX = B + ("response_first_byte_observed", "windows")

def domain(fields):
    for values in product((False, True), repeat=len(fields)):
        yield dict(zip(fields, values))

def required(case, fields):
    return all(case[f] for f in fields)

def directions(items, ref, candidate):
    wider, narrower = [], []
    for case in items:
        expected, proposed = ref(case), candidate(case)
        if proposed and not expected:
            wider.append(case)
        elif expected and not proposed:
            narrower.append(case)
    return {"false_accept_count": len(wider), "false_reject_count": len(narrower),
            "false_accept_example": wider[0] if wider else None,
            "false_reject_example": narrower[0] if narrower else None}

def main():
    host = tuple(domain(HX))
    # Complete response implies at least a first byte. Do not compare impossible traces.
    keeper = tuple(c for c in domain(BX)
                   if not c["original_response_complete"] or c["response_first_byte_observed"])
    href = lambda c: required(c, H)
    bref = lambda c: required(c, B)
    mutants = {
        "selection_grant_substituted_for_live_grant": (
            host, href, lambda c: required(c, H[:1] + H[2:]), (4, 0)),
        "reject_all_grant_changes_even_if_fresh_grant_matches": (
            host, href, lambda c: href(c) and not c["grant_changed_since_selection"], (0, 2)),
        "require_one_host_brand_for_host_agnostic_probe": (
            host, href, lambda c: href(c) and c["ordinary_chatgpt"], (0, 2)),
        "omit_same_occurrence": (
            keeper, bref, lambda c: required(c, B[:2] + B[3:]), (2, 0)),
        "first_byte_as_complete_response": (
            keeper, bref, lambda c: c["response_first_byte_observed"]
                                    and required(c, B[:1] + B[2:]), (2, 0)),
        "require_windows_for_method_neutral_custody": (
            keeper, bref, lambda c: bref(c) and c["windows"], (0, 1)),
    }
    differences = {}
    for name, (cases, baseline, changed, expect) in mutants.items():
        value = directions(cases, baseline, changed)
        assert (value["false_accept_count"], value["false_reject_count"]) == expect, name
        differences[name] = value
    assert directions(host, href, href)["false_accept_count"] == 0
    assert directions(keeper, bref, bref)["false_reject_count"] == 0

    # Two frozen paired human examples from independent review, expressed here.
    revoked = {k: True for k in H}
    revoked["live_grant_for_actor_action_target_at_read"] = False
    assert not href(revoked)
    assert href({**revoked, "live_grant_for_actor_action_target_at_read": True,
                 "grant_changed_since_selection": True})
    complete = {k: True for k in B}
    assert not bref({**complete, "same_occurrence": False})
    assert not bref({**complete, "original_response_complete": False,
                     "response_first_byte_observed": True})
    assert bref({**complete, "windows": False})
    print(json.dumps({"kind": "FINITE_SEMANTIC_COUNTEREXAMPLES", "host_rows": len(host),
                      "custody_rows": len(keeper), "differences": differences,
                      "runtime_execution_authorized": False,
                      "requirements_equivalence_proven_in_reality": False},
                     sort_keys=True, separators=(",", ":")))
    print("FGAO_SEMANTIC_CONTROLS_PASS_MUTANTS=6")

if __name__ == "__main__":
    main()
