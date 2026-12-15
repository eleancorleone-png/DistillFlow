"""R34 preregistered public-code comparison; deliberately separate from deployment.

Run with an approved project CNY budget and secure process-only API credential.
One local campaign and one live attempt per case/arm; no automatic retry.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from datetime import datetime, timezone
from decimal import Decimal
from time import perf_counter_ns

MODEL = "deepseek-v4-pro"
SETTINGS = {"model": MODEL, "max_tokens": 1024, "json_output": True, "thinking": False}
PLAN_KIND = "DF.W07.R34.PUBLIC-CODE.PAIRED/1.0"
PIN = "9861ca4ae2cd02ebf04dc36e9a07a27575a8251a"
PRICE_SOURCE = "https://api-docs.deepseek.com/zh-cn/quick_start/pricing/"
QUALITY_RULE = "both completed responses must independently pass the frozen deterministic grader"
BILLING_RULE = "provider-reported tokens and rate arithmetic differ from a bill; balance window is not request-level attribution"
ORDER_RULE = "two prespecified AB/BA orders; prefixes can be cached across tasks and arms"
HANDOFF_RULE = "do not replay unknown attempts; reconcile once only for known receipts"
 
def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode("utf-8")

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def put(path, data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())

def utc():
    return datetime.now(timezone.utc).isoformat()
 
def prepare(out):
    from benchmarks.r34 import CASES, benchmark_case
    bench_path = Path(__file__).with_name("r34.py")
    if len(CASES) != 4 or len(set(CASES)) != 4:
        raise ValueError("expected four distinct fixed cases")
    tasks = []
    for case in CASES:
        with benchmark_case(case, scratch=out) as (_, _, pair):
            row = {"id":case, "order": list(pair["order"]),
                   "task_sha256": pair["task_sha256"], "fixture_sha256": pair["fixture_sha256"],
                   "arms": {arm:{k:row[k] for k in ("selection","prompt_sha256","prompt_bytes","logical_source_bytes","source_sha256")}
                            for arm,row in pair["arms"].items()}}
            if set(row["order"]) != set(row["arms"]) or len(row["order"]) != 2:
                raise ValueError("malformed pair")
            tasks.append(row)
    ids=[t["order"][0] for t in tasks]
    if set(ids) != {"original","optimized"} or ids.count("original") != 2:
        raise ValueError("unbalanced arm order")
    plan={"kind":PLAN_KIND,"declared_utc":utc(),"r33_corpus_commit":PIN,"settings":SETTINGS,
          "benchmark_sha256":digest(bench_path.read_bytes()),
          "runner_sha256":digest(Path(__file__).read_bytes()),
          "quality_rule":QUALITY_RULE,"billing_rule":BILLING_RULE,"order_rule":ORDER_RULE,
          "handoff_rule":HANDOFF_RULE,"price_source":PRICE_SOURCE,"provider_tools":False,
          "retry":False,"public_tasks":tasks}
    put(out/"plan.json",encode(plan))
    print(json.dumps({"status":"PREREGISTERED","plan_sha256":digest((out/"plan.json").read_bytes()),"cases":len(tasks)}))
 
def _cny_balance(obj):
    if not isinstance(obj,dict):
        return None
    rows=obj.get("balance_infos")
    if isinstance(rows,list):
        rows=[r for r in rows if r.get("currency") == "CNY"]
        if len(rows)==1:
            return str(Decimal(str(rows[0]["total_balance"])))
    value=obj.get("total_balance") if obj.get("currency")=="CNY" else None
    return None if value is None else str(Decimal(str(value)))
 
def run(out, pin_hex):
    from distillflow.deepseek import Budget, DeepSeek
    from benchmarks.r34 import CASES, benchmark_case, grade
    raw_plan=(out/"plan.json").read_bytes()
    if digest(raw_plan)!=pin_hex:
        raise ValueError("plan mismatch")
    plan=json.loads(raw_plan)
    if plan["settings"]!=SETTINGS or plan["kind"]!=PLAN_KIND or [a["id"] for a in plan["public_tasks"]]!=list(CASES):
        raise ValueError("plan identity mismatch")
    if digest(Path(__file__).with_name("r34.py").read_bytes())!=plan["benchmark_sha256"] or digest(Path(__file__).read_bytes())!=plan["runner_sha256"]:
        raise ValueError("code changed after preregistration")
    put(out/"campaign.started",encode({"started_utc":utc(),"plan_sha256":pin_hex}))
    budget=Budget.initialize(out/"campaign.sqlite3")
    rows=[]; before=after=None; started=utc(); stopped=None
    try:
        for spec in plan["public_tasks"]:
            case=spec["id"]
            with benchmark_case(case,scratch=out) as (view, installation, pair):
                if pair["task_sha256"]!=spec["task_sha256"] or pair["fixture_sha256"]!=spec["fixture_sha256"] or list(pair["order"])!=spec["order"]:
                    raise ValueError("case bytes changed")
                sdk=DeepSeek(budget=budget,installation=installation)
                if before is None:
                    before={"at_utc":utc(),"balance":_cny_balance(sdk.account_balance())}
                for arm in spec["order"]:
                    pos=len(rows)+1
                    chosen=pair["arms"][arm]
                    for key in ("prompt_sha256","prompt_bytes","logical_source_bytes","source_sha256"):
                        if chosen[key]!=spec["arms"][arm][key]:
                            raise ValueError("arm bytes changed")
                    approval=sdk.approve_new(view,task=pair["task"],selection=chosen["selection"],
                                             attempt_key=f"r34-formal-{pos:02d}",public_data=True,**SETTINGS)
                    payload=approval.payload
                    wire=json.loads(payload)
                    if (wire.get("tools") or wire.get("stream") or wire.get("model")!=MODEL
                            or len(wire.get("messages",[]))!=1
                            or digest(wire["messages"][0]["content"].encode("utf-8"))!=chosen["prompt_sha256"]):
                        raise ValueError("unapproved wire request shape")
                    put(out/f"{pos:02d}-request.json",payload)
                    start=utc()
                    t=perf_counter_ns()
                    try:
                        res=sdk.generate(approval)
                        elapsed_ns=perf_counter_ns()-t
                    except Exception as err:
                        failure={"sequence":pos,"id":case,"arm":arm,"attempt_id":approval.attempt_id,
                                 "quality_pass":None,"started_utc":start,"finished_utc":utc(),
                                 "attempt_state":"NOT_PROVEN_COMPLETE","error_class":type(err).__name__}
                        put(out/f"{pos:02d}-attempt.json",encode(failure))
                        rows.append(failure)
                        stopped=type(err).__name__
                        break
                    body=res["raw"]
                    receipt=res["receipt"]
                    reconciled=sdk.reconcile(approval.attempt_id,receipt=receipt)
                    if receipt.get("status")!="COMPLETE" or body is None:
                        failure={"sequence":pos,"id":case,"arm":arm,"attempt_id":approval.attempt_id,
                                 "quality_pass":None,"started_utc":start,"finished_utc":utc(),
                                 "attempt_state":receipt.get("status"),"receipt":receipt,
                                 "raw_sha256":digest(body) if body is not None else None,
                                 "reconciliation":reconciled}
                        put(out/f"{pos:02d}-attempt.json",encode(failure))
                        rows.append(failure)
                        stopped="PROVIDER_RESULT_UNCONFIRMED"
                        break
                    # Only publish the bounded, public benchmark answer and usage; omit
                    # provider account/metadata and any unexpected reasoning body.
                    raw_fields=json.loads(body)
                    one=raw_fields["choices"][0]
                    msg=one["message"]
                    finish=one["finish_reason"]
                    text=msg.get("content")
                    normalized={"model":raw_fields.get("model"),"finish_reason":finish,"content":text,
                                "usage":raw_fields.get("usage"),"raw_sha256":digest(body),"raw_bytes":len(body)}
                    put(out/f"{pos:02d}-response.json",encode(normalized))
                    row={"sequence":pos,"id":case,"arm":arm,"attempt_id":approval.attempt_id,"wire_sha256":digest(payload),
                         "started_utc":start,"finished_utc":utc(),"elapsed_ns":elapsed_ns,
                         "finish_reason":finish,"quality_pass":bool(finish=="stop" and grade(case,text)),
                         "reconciliation":reconciled,"receipt":receipt,"local_preparation":pair["local_preparation"]}
                    put(out/f"{pos:02d}-attempt.json",encode(row))
                    rows.append(row)
                after={"at_utc":utc(),"balance":_cny_balance(sdk.account_balance())}
                if stopped: break
    except Exception as err:
        stopped=type(err).__name__
    finally:
        # No raw balances in the public result. The private file is never included
        # in product or GitHub copying and is under a separate proof directory.
        put(out/"private-account-window.json",encode({"before":before,"after":after}))
        account_delta=None
        if before and after and before["balance"] is not None and after["balance"] is not None:
            account_delta=str(Decimal(before["balance"])-Decimal(after["balance"]))
        report={"kind":PLAN_KIND,"plan_sha256":pin_hex,"started_utc":started,"finished_utc":utc(),
                "rows":rows,"stop_reason":stopped,"budget":budget.summary(),"bill_actual":None,
                "observed_account_balance_change_cny":account_delta,"account_window_exclusivity":"UNVERIFIED",
                "billing_note":BILLING_RULE}
        put(out/"summary.json",encode(report))
        print(json.dumps({"rows":len(rows),"passing":sum(row["quality_pass"] is True for row in rows),
                          "stop_reason":stopped,"plan_sha256":pin_hex}))
 
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("plan","run"))
    parser.add_argument("directory",type=Path)
    parser.add_argument("--plan-sha256")
    args=parser.parse_args()
    path=args.directory.resolve(strict=True)
    if args.mode=="plan": prepare(path)
    else: run(path,args.plan_sha256)
