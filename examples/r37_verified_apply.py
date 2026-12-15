"""Public R37 case through the actual operator CLI. Does not call any provider.

The caller must provide an independently obtained operator decision accepting
this exact source, result and policy; this example cannot authenticate a person
or manufacture that decision. CLI confirmations are derived only after matching.
"""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys

from benchmarks.r34_live import digest, encode, put, utc
from .r37_pagination import EXPECTED, NAME, ORIGINAL, POLICY, SYMBOL

ROOT=Path(__file__).resolve().parents[1]

def invoke(*args):
    env={k:v for k,v in os.environ.items()
         if k.upper() in ("SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP","PATH","PATHEXT","COMSPEC")}
    done=subprocess.run([sys.executable,"-B","-S","-m","distillflow.patch_cli",*map(str,args)],
                        cwd=ROOT,env=env,encoding="ascii",capture_output=True,timeout=60,
                        check=False)
    return done.returncode,json.loads(done.stdout or done.stderr)


def main(out, ledger, authorization):
    bytepolicy=(out/"test-policy.json").read_bytes()
    approved=json.loads(authorization.read_bytes())
    expected={"authorization_kind":"OPERATOR_EXPLICIT_MATCH_ONLY","apply_isolated":True,
              "run_fixed_tests":True,"formal_workspace_delivery":False,
              "source_sha256":digest(ORIGINAL),"proposal_sha256":digest(EXPECTED),
              "policy_file_sha256":digest(bytepolicy)}
    if approved!=expected or json.loads(bytepolicy)!=POLICY:
        raise ValueError("approval or test policy mismatch")
    artifact=(out/"review.json").read_bytes()
    review=json.loads(artifact)
    api=json.loads((out/"api-result.json").read_bytes())
    if (review["status"]!="PROPOSAL_READY" or review["target"]!=NAME or review["symbol"]!=SYMBOL
            or review["source_sha256"]!=digest(ORIGINAL) or not api["exact_preapproved_one_line"]
            or review["proposed_utf8"].encode("utf-8")!=EXPECTED or not api["read_only_reconciled"]
            or digest((out/"api-response.txt").read_bytes())!=review["receipt"]["response_sha256"]):
        raise ValueError("live proposal does not equal the independently authorized bytes")
    source=out/"input"/NAME
    notes=out/"input"/"operator-notes.txt"
    before={NAME:digest(source.read_bytes()),"operator-notes.txt":digest(notes.read_bytes())}
    if before[NAME]!=digest(ORIGINAL):
        raise ValueError("original changed")
    common=("--root",out/"isolated","--transaction-id","operator-pagination-01")
    inputs=("--spec",out/"operator-spec.json","--manifest-sha256",review["manifest_sha256"],
            "--ledger",ledger,"--review",out/"review.json","--review-sha256",digest(artifact),
            "--source",source,"--source-root",source.parent,"--policy",out/"test-policy.json")
    rc,preview=invoke("preview",*common,*inputs)
    if rc!=0 or preview.get("status")!="PREVIEW":
        put(out/"application-preview-fault.json",encode({"status":preview.get("status"),"error":preview.get("error")}))
        raise ValueError("product preview refused")
    started={"at_utc":utc(),"intent_sha256":preview["intent_sha256"],
             "apply_sha256":preview["apply_sha256"],"test_sha256":preview["test_sha256"],
             "scope":approved,"source_and_unrelated_before":before}
    put(out/"application-started.json",encode(started))
    rc,result=invoke("execute",*common,*inputs,
                     "--approve-apply",preview["apply_sha256"],"--approve-test",preview["test_sha256"])
    reader=common+("--intent-sha256",preview["intent_sha256"])
    src,status=invoke("status",*reader)
    rrc,again=invoke("recover",*reader)
    after={NAME:digest(source.read_bytes()),"operator-notes.txt":digest(notes.read_bytes())}
    passed=rc==src==rrc==0 and result["status"]==status["status"]==again["status"]=="VERIFIED"
    body=dict(begin=started,finished_utc=utc(),execute_status=result.get("status"),execute_reason=result.get("reason"),
              verified=passed,baseline=result.get("baseline"),candidate=result.get("result"),status_readback=status.get("status"),
              recover_after_verified=again.get("status"),original_before=before,original_after=after,
              original_and_unrelated_unchanged=before==after,production_delivery=False,model_requests_after_generation=0)
    if passed:
        if (result["baseline"]["source_sha256"]!=digest(ORIGINAL)
                or result["baseline"]["status"]!="FAIL" or result["baseline"]["failed"]!=2
                or result["result"]["source_sha256"]!=digest(EXPECTED)
                or result["result"]["status"]!="PASS" or result["result"]["passed"]!=len(POLICY["cases"])
                or result.get("release") is not False):
            raise ValueError("verified steps do not match the approved test policy evidence")
        candidate=Path(result["delivery"])
        if candidate.resolve(strict=True).parent.parent!=(out/"isolated").resolve(strict=True) or candidate.read_bytes()!=EXPECTED:
            raise ValueError("verified delivery is not the approved isolated candidate")
        put(out/"delivered-candidate.py.txt",candidate.read_bytes())
        body["isolated_delivery_sha256"]=digest(candidate.read_bytes())
    put(out/"application-result.json",encode(body))
    print(json.dumps(body))
    if not passed or before!=after:
        return 2
    return 0


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--ledger",required=True,type=Path)
    p.add_argument("--operator-decision",required=True,type=Path)
    a=p.parse_args()
    raise SystemExit(main(a.out.resolve(strict=True),a.ledger.resolve(strict=True),
                          a.operator_decision.resolve(strict=True)))
