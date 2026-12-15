"""Offline exact-wire and proposal replay; never opens credential or budget ledger."""
from decimal import Decimal
from pathlib import Path
import json
import sys

from benchmarks.r34_live import digest, encode, put
from distillflow.code_edit import CodeEdit, _review
from .r36_interval_case import BASE, assess
from .r36_windows_pair import ROOT, create_context, options

def replay(directory):
    plan_raw=(directory/"plan.json").read_bytes()
    plan=json.loads(plan_raw)
    live=json.loads((directory/"results.json").read_bytes())
    if digest(plan_raw)!=live["plan_sha256"] or len(live["arms"])!=len(plan["arms"]):
        raise ValueError("incomplete/mismatching published pair")
    attest=[]
    with create_context(directory) as (ctx,_,originals):
        for index, (arm,item,preview) in enumerate(options(CodeEdit(ctx)),1):
            row=live["arms"][index-1]
            rec=row["receipt"]
            wire=(directory/f"{index:02d}-request.json").read_bytes()
            response=(directory/f"{index:02d}-response.txt").read_bytes()
            proposed=(directory/f"{index:02d}-proposal.py.txt").read_bytes()
            diff=(directory/f"{index:02d}-review.diff").read_bytes()
            got, display=_review(item,BASE,response.decode("utf-8"))
            if not (arm==row["arm"]==plan["arms"][index-1]["arm"] and
                    preview.payload==wire and plan["arms"][index-1]["request_sha256"]==
                    digest(wire)==row["request_sha256"]==rec["request_sha256"] and
                    digest(response)==rec["response_sha256"] and
                    digest(got)==row["proposed_sha256"] and got==proposed and display.encode()==diff and
                    row["source_sha256"]==digest(BASE) and row["read_only_reconcile"] is True and
                    rec["status"]=="COMPLETE" and rec["generate_requests"]==1 and rec["finish"]=="stop" and
                    row["status"]=="PROPOSAL_READY" and assess(got)==row["quality"] and
                    assess(got)["passed"] is True and all(f.read_bytes()==x for f,x in originals.items())):
                raise ValueError("replay mismatch")
            u=rec["usage"]
            if not (u["input"]==u["cached_input"]+u["uncached_input"] and
                    u["total"]==u["input"]+u["output"] and u["reasoning"]<=u["output"]):
                raise ValueError("meter counters invalid")
            est=(u["cached_input"]*Decimal(".02")+u["uncached_input"]+
                 u["output"]*Decimal(4))/Decimal(1000000)
            if est!=Decimal(rec["priced_cny"]["off_peak"]):
                raise ValueError("offpeak estimate mismatch")
            attest.append(dict(arm=arm, wire_exact=True, proposal_exact=True, diff_exact=True,
                               fixture_quality_pass=True, estimate_cny=str(est)))
    return {"checks":attest,"paid_requests_in_offline_replay":0,"model_code_executed":False,
            "final_code_edit_sha256":digest((ROOT/"distillflow"/"code_edit.py").read_bytes()),
            "live_code_edit_sha256":plan["source_sha256"]["distillflow/code_edit.py"],
            "actual_invoice_cny":None}

if __name__=="__main__":
    directory=Path(sys.argv[1]).resolve(strict=True)
    proof=replay(directory)
    put(directory/"final-offline-replay.json",encode(proof))
    print(json.dumps(proof))
