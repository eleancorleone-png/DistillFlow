"""Analyze frozen R35 evidence, never dispatch, never infer actual billing."""
from decimal import Decimal
import json
from pathlib import Path

from distillflow.economic_routing import assess_pair
from distillflow._ollama import count
from distillflow.local_inference import _matches
from .r34_live import digest, encode, put
from .r34_report import _provably_offpeak


def validate_projection(wire, resp, row, arm, settings):
    # Keep provider fields as documentary evidence, not just a detached ledger.
    rec=row["receipt"]
    body=json.loads(wire)
    headers={k:v for k,v in body.items() if k!="messages"}
    expected={"model":settings["model"],"max_tokens":settings["max_tokens"],"stream":False,
              "thinking":{"type":"enabled" if settings["thinking"] else "disabled"}}
    if settings["json_output"]:
        expected["response_format"]={"type":"json_object"}
    if not settings["thinking"]:
        expected["temperature"]=0
    msgs=body["messages"]
    u=resp["usage"]
    f=u.get("prompt_tokens_details",{})
    c=u.get("completion_tokens_details",{})
    inp,out,hit,miss,total=(count(u[k]) for k in ("prompt_tokens","completion_tokens",
                              "prompt_cache_hit_tokens","prompt_cache_miss_tokens","total_tokens"))
    exact={"input":inp,"output":out,"cached_input":hit,"uncached_input":miss,"total":total,
           "reasoning":count(c["reasoning_tokens"],out) if "reasoning_tokens" in c else None,
           "safety":count(c["safety_tokens"],out) if "safety_tokens" in c else None}
    if (not _matches(expected,headers) or len(msgs)!=1 or set(msgs[0])!={"role","content"}
            or msgs[0]["role"]!="user" or digest(msgs[0]["content"].encode())!=arm["prompt_sha256"]
            or arm["prompt_sha256"]!=rec["prompt_sha256"] or arm["task_sha256"]!=rec["task_sha256"]
            or digest(wire)!=row["wire_sha256"] or rec["request_sha256"]!=row["wire_sha256"]
            or resp["model"]!=rec["model"] or resp["model"]!=settings["model"]
            or resp["finish_reason"]!=rec["finish"] or rec["status"]!="COMPLETE"
            or digest(resp["content"].encode())!=rec["response_sha256"]
            or resp["raw_sha256"]!=rec["result_sha256"] or row["read_only_reconciled"] is not True
            or inp!=hit+miss or total!=inp+out or count(f.get("cached_tokens",hit),inp)!=hit
            or not _matches(exact,rec["usage"])):
        raise ValueError("retained artifact mismatch")


def report(proof):
    from .r35_holdout import grade
    plan_bytes=(proof/"plan.json").read_bytes()
    plan=json.loads(plan_bytes)
    run=json.loads((proof/"summary.json").read_bytes())
    if run["plan_sha256"]!=digest(plan_bytes):
        raise ValueError("plan does not bind execution")
    expected=[(d["id"],a) for d in plan["cases"] for a in d["order"]]
    rows={}
    totals={k:0 for k in ("input","output","total","cached_input","uncached_input")}
    measured=0
    independent_answers=0
    peak=off=Decimal(0)
    offpeak_window=True
    for pos,row in enumerate(run["attempts"],1):
        identity=(row["id"],row["arm"])
        if row["sequence"]!=pos or pos>len(expected) or identity!=expected[pos-1]:
            raise ValueError("dispatch order mismatch")
        rows[identity]=row
        if row["status"]!="COMPLETE":
            continue
        wire=(proof/f"{pos:02d}-request.json").read_bytes()
        resp=json.loads((proof/f"{pos:02d}-response.json").read_bytes())
        rec=row["receipt"]
        scope=next(x for x in plan["cases"] if x["id"]==row["id"])
        validate_projection(wire,resp,row,scope["arms"][row["arm"]],plan["provider_settings"])
        correct=resp["finish_reason"]=="stop" and grade(row["id"],resp["content"])
        if correct is not row["quality_pass"]:
            raise ValueError("quality grade mismatch")
        independent_answers+=int(correct)
        measured+=1
        for k in totals: totals[k]+=rec["usage"][k]
        peak+=Decimal(rec["priced_cny"]["peak"])
        off+=Decimal(rec["priced_cny"]["off_peak"])
        offpeak_window &= _provably_offpeak(row)
    results=[]
    qtot={"original":{k:0 for k in ("input","output","total")},
          "optimized":{k:0 for k in ("input","output","total")}}
    n=0
    for descriptor in plan["cases"]:
        id=descriptor["id"]
        a=rows.get((id,"original"),{})
        b=rows.get((id,"optimized"),{})
        ass=assess_pair(a.get("receipt"),b.get("receipt"),quality=(a.get("quality_pass"),b.get("quality_pass")),
                        overhead=a.get("local_preparation",{}).get("selection"))
        fps=[]
        for arm in (a,b):
            if arm.get("status")=="COMPLETE":
                fps.append(json.loads((proof/f'{arm["sequence"]:02d}-response.json').read_bytes()).get("system_fingerprint_sha256"))
            else:
                fps.append(None)
        fp_status="UNREPORTED" if None in fps else "SAME" if fps[0]==fps[1] else "DIFFERENT"
        pair={"id":id,"fallback_reason":descriptor["fallback_reason"],"assessment":ass,
              "original_quality":a.get("quality_pass"),"optimized_quality":b.get("quality_pass"),
              "fingerprint_status":fp_status,"quality_qualified":ass["quality_gate"] and fp_status!="DIFFERENT",
              "original_finish":(a.get("receipt") or {}).get("finish"),
              "optimized_finish":(b.get("receipt") or {}).get("finish")}
        if pair["quality_qualified"]:
            n+=1
            for k in qtot:
                for x in qtot[k]: qtot[k][x]+=ass["observed"][k][x]
        results.append(pair)
    return {"declared_pairs":len(plan["cases"]),"complete_provider_calls":measured,"graded_passes":independent_answers,
            "quality_qualified_pairs":n,"qualified_pair_tokens":qtot if n else None,"pairs":results,
            "provider_totals":totals if measured else None,"all_same_verified_offpeak_band":offpeak_window and bool(measured),
            "peak_tariff_estimate_cny":str(peak) if measured else None,
            "off_peak_tariff_estimate_cny":str(off) if measured else None,
            "bill_actual_cny":None,"net_benefit_cny":None,"cache_behavior":"UNCONTROLLED",
            "initial_peak_reservation_cny":run["prior"]["peak_plus_holds_cny"],
            "final_peak_reservation_cny":run["budget"]["peak_plus_holds_cny"]}
 

if __name__=="__main__":
    import sys
    p=Path(sys.argv[1]).resolve(strict=True)
    result=report(p)
    put(p/"quality-and-economic.json",encode(result))
    print(json.dumps(result))
