"""Independently compare a final R25 receipt to the frozen R24 original run."""
import hashlib
import json
from pathlib import Path
import sys

# Only output fingerprint fields whose inputs include the particular build
# instance; all other keys and values, including case lists, are retained.
VARIABLE_OUTPUT={"dll_sha256","component_sha256","test_image_sha256"}
QUALIFIERS=("accepted","old_q02_accepted","production","production_bound","released",
            "real_role","qualified","roles_qualified","genuine_deployment","nc05_run",
            "actual_roles","authoritative_roles","protective_roles_qualified","formal_adoption",
            "authorized_live_file","authority","original_Q02_validated","etw_started")

def read(p):
    return json.loads(Path(p).read_bytes())

def clean(row):
    return {k:v for k,v in row.items() if k not in VARIABLE_OUTPUT}

def require(ok,why):
    if not ok: raise ValueError(why)

def main():
    if len(sys.argv)!=5:
        raise SystemExit("usage: verify_combined_r25.py FINAL R24_FIXED_RECEIPT SOURCES EXPECTED_WITNESSES")
    final, old, manifest, witnesses=map(read,sys.argv[1:])
    source_bytes=Path(sys.argv[3]).read_bytes().replace(b"\r\n",b"\n")
    digest=hashlib.sha256(source_bytes).hexdigest()
    require(final["stage"]=="complete" and final["status"]=="passed_synthetic_only"
            and final["scope"]=="synthetic_only" and final["accepted"] is False
            and final["genuine_deployment"] is False
            and final["pin_contract_verified"] is True,"replay incomplete or scope drift")
    for block in (final,final["integrated_31"]):
        require(block["manifest_lf_sha256"]==digest and
                block["sources"]=={k:v["commit"] for k,v in manifest.items()},"spill or wrong source")
    historic=final["integrated_31"]
    require(historic["acceptance"] is False and historic["status"]=="passed_synthetic_only" and
            historic["passed"]==old["integrated_31"]["passed"] and len(historic["passed"])==31,
            "historical regression drift")
    tests=final["applicable_regression"]
    old_tests=old["applicable_regression"]
    require(set(witnesses)=={"FILE_ordered_delivery_R25","Q04_enrollment_R25",
             "shared_held_reader_R25","test_context_coverage_r25.py"},"invalid fixed witness groups")
    require(len(old_tests)==13 and set(tests)==set(old_tests)|set(witnesses)
            and not set(old_tests)&set(witnesses),"targeted regression drift")
    for key,row in tests.items():
        require(any(k in row for k in ("accepted","old_q02_accepted"))
                and all(row[k] is False for k in QUALIFIERS if k in row),
                "acceptance or qualifier drift: "+key)
        if key in old_tests:
            require(clean(row)==clean(old_tests[key]),"old targeted group drift: "+key)
        else:
            for field,expected in witnesses[key].items():
                require(field in row and type(row[field]) is type(expected) and row[field]==expected,
                        "witness mismatch: "+key+":"+field)
    native=tests["Q04_enrollment_R25"]["executor_negative_link"]
    require(native["negative_link_confirmed"] is True and native["loaded"] is False
            and set(native["expected_unbound"])==set(witnesses["Q04_enrollment_R25"]["remaining_binding_inputs"]),
            "native executor fail-closed release evidence missing")
    print(json.dumps(dict(historical_groups=31,prior_targeted_groups=13,
        new_targeted_groups=len(witnesses),formal_acceptance=False,source_manifest=digest),sort_keys=True))
if __name__=="__main__":
    main()
