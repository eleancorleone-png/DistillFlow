"""Verify the R27 continuity round and all frozen R26 regression groups."""
import hashlib
import copy
import json
import re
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
    clean_row={k:v for k,v in row.items() if k not in VARIABLE_OUTPUT}
    if "executor_coff" in clean_row:
        # Per-build COFF objects may embed compiler metadata. Retain exact names
        # and every graph edge; accept only shaped digests for this field.
        coff=dict(clean_row["executor_coff"])
        values=coff["sha256"]
        require(type(values) is dict and bool(values) and all(
            type(v) is str and re.fullmatch(r"[0-9a-f]{64}",v) for v in values.values()),
            "malformed COFF fingerprint")
        coff["sha256"]=sorted(values)
        clean_row["executor_coff"]=coff
    if clean_row.get("status")=="ARCHIVES_VERIFIED_RELEASE_UNBOUND":
        clean_row=normalize_role_archives(clean_row)
    return clean_row

def _digest(value):
    require(type(value) is str and re.fullmatch(r"[0-9a-f]{64}",value),"invalid build output digest")

def _digests(values):
    require(type(values) is dict and bool(values),"missing output digest inventory")
    for value in values.values():
        _digest(value)
    return sorted(values)

def normalize_role_archives(row):
    # Permit ONLY build-instance-dependent outputs to vary. Preserve SDK headers,
    # producer and source digests, exact roles, member names, graph edges, bindings,
    # all diagnostic text and raw diagnostic hashes, and no-load proof.
    row=copy.deepcopy(row)
    for name,item in row["roles"].items():
        _digest(item["archive_sha256"])
        item["archive_sha256"]="<build>"
        item["coff"]["sha256"]=_digests(item["coff"]["sha256"])
        item["member_sha256"]=_digests(item["member_sha256"])
        if name=="observer":
            _digest(item["link"]["diagnostic_sha256"])
            item["link"]["diagnostic_sha256"]="<build>"
    for key,value in row["payload_sha256"].items():
        _digest(value)
        if key.endswith(".lib"):
            row["payload_sha256"][key]="<build>"
    return row

def require(ok,why):
    if not ok: raise ValueError(why)

def main():
    if len(sys.argv)!=5:
        raise SystemExit("usage: verify_combined_r27.py FINAL R26_FIXED_RECEIPT SOURCES EXPECTED_WITNESSES")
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
    require(set(witnesses)=={"FILE_trusted_continuity_R27","FILE_native_boundary_R27"},"invalid fixed witness groups")
    require(len(old_tests)==22 and set(tests)==set(old_tests)|set(witnesses)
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
    file27=tests["FILE_native_boundary_R27"]
    require(file27["b23_sha256"]==final["dll_sha256"] and file27["independent_rollback_proven"] is False,
            "R27 native proof detached from fixed B23 or restore scope")
    native=tests["Q04_enrollment_R25"]["executor_negative_link"]
    require(native["negative_link_confirmed"] is True and native["loaded"] is False
            and set(native["expected_unbound"])==set(old_tests["Q04_enrollment_R25"]["remaining_binding_inputs"]),
            "native executor fail-closed release evidence missing")
    expected_roles={"controller":{"names":["codec.obj","controller_transport_entry_r1.obj","nc05_at_use_r1.obj","nc05_control_hash_r1.obj","protected_r16.obj","rx_r15.obj","server_lifecycle.obj","server_r15.obj","slot_r15.obj","sqlite3.obj"],"unbound":["df_nc05_authority_read_lease_r16","df_nc05_protected_nc05_only_at_use_r1","df_nc05_protected_reject_slot_r1","df_nc05_protected_retire_controller_r1","df_nc05_protected_server_retire_r1","df_nc05_protected_server_snapshot_r1"],"membership":True,"consumer_header_checked":True,"release_image_linked":False,"qualified":False,"accepted":False},"executor":{"names":["custody_r24.obj","enrollment_r25.obj","executor_r15.obj","lender_r15.obj","nc05_held_registration_review_r2_c5287_cursor_r21.obj","nc05_ipc_client_byte_r2.obj","nc05_registration_cut_r1.obj"],"unbound":["df_nc05_qualified_registrar_ed25519_root_r1","df_q04_broker_current_custody_r24","df_q04_broker_current_enrollment_r25","df_q04_controller_enrollment_public_key_r25","df_q04_release_policy_r24"],"membership":True,"consumer_header_checked":True,"release_image_linked":False,"qualified":False,"accepted":False},"observer":{"names":["observer_private_cut_r1.obj","observer_r16.obj"],"unbound":[],"membership":True,"consumer_header_checked":True,"release_image_linked":False,"qualified":False,"accepted":False}}
    roles=tests["Q04_native_roles_R26"]["roles"]
    require(set(roles)==set(expected_roles),"native role set")
    for name,row in roles.items():
        lid=row["link"]
        evidence=dict(names=sorted(row["member_sha256"]),unbound=lid.get("expected_unbound",[]),
            membership=row["membership_verified"],consumer_header_checked=row["consumer_header_checked"],
            release_image_linked=row["release_image_linked"],qualified=row["qualified"],accepted=row["accepted"])
        require(evidence==expected_roles[name] and lid["loaded"] is False and row["deployed"] is False and
                all(type(row[k]) is bool for k in ("membership_verified","consumer_header_checked",
                                                   "release_image_linked","qualified","accepted")),
                "native role mismatch: "+name)
        if name=="observer":
            require(lid["crt_private_link"] is True and lid["exports"] is False
                    and lid["standalone_entry"] is False,"observer private boundary")
        else:
            require(lid["negative_link_confirmed"] is True and
                    re.fullmatch(r"[0-9a-f]{64}",lid["raw_sha256"]),"negative role link evidence")
    print(json.dumps(dict(historical_groups=31,prior_targeted_groups=22,
        new_targeted_groups=len(witnesses),formal_acceptance=False,source_manifest=digest),sort_keys=True))
if __name__=="__main__":
    main()
