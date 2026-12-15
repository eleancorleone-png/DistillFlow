"""Validate R23 synthetic receipt boundaries; performs no FILE or Q02 operation."""
import hashlib
import json
from pathlib import Path
import sys

Q02={
    "test_personal_read_r19.py","test_held_read_r20.py","test_observe_finished_fixture_r20.py",
    "test_workspace_selection_r21.py","test_selected_native_context_r22.py","test_context_state_r23.py","test_context_reconcile_r24.py"
}
FILE={"FILE_B23_E2","FILE_R22_B16","FILE_R22_loan","FILE_delivery_R24"}
Q04={"Q04_custody_R24","shared_held_policy_R24"}

def check(value, message):
    if not value:
        raise ValueError(message)

def load(path):
    return json.loads(Path(path).read_bytes())

def main():
    if len(sys.argv)!=4:
        raise SystemExit("usage: verify receipt historical_r18 sources_manifest")
    result,base=map(load,sys.argv[1:3])
    manifest_bytes=Path(sys.argv[3]).read_bytes().replace(b"\r\n",b"\n")
    manifest=json.loads(manifest_bytes)
    check(result["status"]=="passed_synthetic_only" and result["genuine_deployment"] is False
          and result["accepted"] is False and result["pin_contract_verified"] is True,"unexpected main result")
    for q in (result,result["integrated_31"]):
        check(q["manifest_lf_sha256"]==hashlib.sha256(manifest_bytes).hexdigest(),"manifest drift")
        check(q["sources"]=={k:x["commit"] for k,x in manifest.items()},"source identity drift")
    check(result["integrated_31"]["status"]=="passed_synthetic_only"
          and result["integrated_31"]["acceptance"] is False
          and result["integrated_31"]["passed"]==base["passed"]
          and len(base["passed"])==31,"baseline group mismatch")
    tests=result["applicable_regression"]
    check(set(tests)==Q02|FILE|Q04,"unexpected or missing targeted fixture")
    for kind,row in tests.items():
        keys={"accepted","old_q02_accepted"} & row.keys()
        check(keys and all(row[k] is False for k in keys),"non-false acceptance flag: "+kind)
        for flag in ("authoritative_roles","actual_roles","protective_roles_qualified",
                     "production","authorized_live_file","released","formal_adoption","authority",
                     "qualified","original_Q02_validated","etw_started","production_bound",
                     "nc05_run","accepted","deployed","roles_qualified","real_role"):
            check(flag not in row or row[flag] is False,"non-false qualifier: "+kind)
        check("status" not in row or row["status"] in ("PASS","MATCHED_ISOLATED_ONLY",
               "HELD_CANDIDATE_TERMINAL","passed_original_native_isolated_only", "passed_synthetic_only"),"unexpected fixture status: "+kind)
    print(json.dumps({"receipt_accepted_for_synthetic_reporting_only":True,
                      "qualification_or_formal_acceptance":False,"groups":31,
                      "targeted_groups":len(tests)},sort_keys=True))

if __name__=="__main__":
    main()
