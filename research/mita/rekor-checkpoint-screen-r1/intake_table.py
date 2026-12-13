"""Offline decision table for externally VERIFIED inputs. Not an evidence verifier."""
import json

def classify(view):
    if view.get("control")=="shared": return "REJECT_SHARED_CONTROL"
    if view.get("binding")=="mismatch": return "REJECT_BINDING"
    if view.get("control")!="independent" or view.get("binding")!="same_attempt": return "HOLD_UNVERIFIED_ADMISSION"
    if view.get("head")!="authenticated_current_continuous": return "HOLD_STALE"
    if view.get("observation")!="full_window_known_terminal": return "HOLD_UNKNOWN_NO_REPLAY"
    if view.get("custody")!="original_bytes_private_verified": return "HOLD_MISSING_ORIGINAL"
    if view.get("resolution")!="independently_verified": return "HOLD_UNVERIFIED_RESOLUTION"
    return "BOUNDED_ONE_ATTEMPT_INTAKE_PASS"

def main():
    # These dictionaries represent fictional results of verifications that this model does not do.
    base=dict(control="independent",binding="same_attempt",
              head="authenticated_current_continuous",observation="full_window_known_terminal",
              custody="original_bytes_private_verified",resolution="independently_verified")
    cases=[
       ("all_test_inputs_marked_verified",{},"BOUNDED_ONE_ATTEMPT_INTAKE_PASS"),
       ("public_inclusion_only",{"custody":"public_digest_only"},"HOLD_MISSING_ORIGINAL"),
       ("valid_historical_head",{"head":"valid_signature_without_freshness"},"HOLD_STALE"),
       ("developer_can_reset_root",{"control":"shared"},"REJECT_SHARED_CONTROL"),
       ("matched_bytes_other_generation",{"binding":"mismatch"},"REJECT_BINDING"),
       ("observation_gap",{"observation":"unknown_terminal"},"HOLD_UNKNOWN_NO_REPLAY"),
       ("resolution_not_checked",{"resolution":"unknown"},"HOLD_UNVERIFIED_RESOLUTION"),
       ("unknown_control_even_with_remaining_assertions",{"control":"unknown"},"HOLD_UNVERIFIED_ADMISSION"),
    ]
    out=[]
    for name, delta, want in cases:
        verdict=classify({**base, **delta})
        assert verdict==want, name
        out.append(dict(case=name,result=verdict))
    print(json.dumps(dict(mode="synthetic_decision_table_only",passed=len(out),results=out,formal_acceptance=False),indent=2))
if __name__=="__main__": main()
