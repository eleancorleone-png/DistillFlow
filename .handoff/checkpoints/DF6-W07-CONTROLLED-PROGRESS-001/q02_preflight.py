"""Read-only pinned Q02 negative admission replay, not a capture or authorization."""
import json,hashlib,sys
from pathlib import Path
from copy import deepcopy
P="Q02-Q04-NATIVE-LINK-AND-Q03-ORDER-20261214/"
paths=[P+"q02/q02_fixture_driver.cpp","Q03-DOCS-AND-FOUR-LANE-20261214/q02_fixture_pair_r2.cpp","FOUR-LANE-NATIVE-SYNTAX-AND-REGISTRATION-20261214.json","FOUR-LANE-OBJECT-COMPILE-AND-TDH-20261214.json","Formal-First-20261212/Q02-one-shot-admission-R1.json",P+"evidence.json","R2-NATIVE-COMPILE-AND-DEFENSIVE-20261214/evidence.json"]
def sha(b): return hashlib.sha256(b).hexdigest()
def check(v):
    driver,source,reg,tdh,policy,link,build=v
    if not (sha(source)==build["source_sha256"]=="7ab60e756a1a5d6f5a16ff8de4365029cb131c589a4771f1e33705042088ff86" and sha(driver)==link["driver_sha256"]=="ceaa17d54a89fbdd1d69b31bd7abc230a6155ba42d46e276fb799b791bade562" and build["obj_sha256"]==link["fixture_obj_sha256"]=="c4130758b24d951f9ed20b80f9590666fa1e1eed23f39f4eb82c55e7a9cf80a1" and link["image_sha256"]=="ecd8e916c867fc4b6d9b98eb5217cdd1031fb47a9b3072303bfb6af036831873"):
        return "HOLD_CHAIN"
    if link["state"]!="NATIVE_NULL_ABI_DRIVER_LINKED_NOT_RUN" or link["etw_or_source_qualification"] is not False or reg["registered"] is not False or reg["target_acquisition"] is not False or tdh["actual_manifest_filter_query"]["manifest_filter_metadata_is_scope_proof"] is not False:
        return "HOLD_PROMOTION"
    if [(g["gate"],g["pass"] is False) for g in policy["decisions"]]!=[(k,True) for k in ("scope","physical_bounds","terminal","custody")]:
        return "HOLD_RULE_DRIFT"
    return "HOLD_NULL_DRIVER_NOT_SOURCE"
def main(read):
    d,s,r,t,p,l,b=[read(f) for f in paths]
    v=[d,s,json.loads(r)["Q02"],json.loads(t)["Q02"],json.loads(p),json.loads(l)["q02"],json.loads(b)["q02"]]
    tests=[check(v)]
    for i,k,z in [(0,None,b"staged"),(1,None,b"stale"),(5,"fixture_obj_sha256","mixed"),(5,"image_sha256","other"),(5,"etw_or_source_qualification",True),(2,"registered",True),(4,"decisions",[])]:
        w=deepcopy(v)
        if k is None:w[i]=z
        else:w[i][k]=z
        tests.append(check(w))
    if tests!=["HOLD_NULL_DRIVER_NOT_SOURCE"]+["HOLD_CHAIN"]*4+["HOLD_PROMOTION"]*2+["HOLD_RULE_DRIFT"]:raise ValueError(tests)
    print(json.dumps(dict(tests=tests,capture_allowed=False,archive_projection_only=True)))
if __name__=="__main__":
    main(lambda f:(Path(sys.argv[1])/(".handoff/checkpoints/W07-"+f)).read_bytes())
