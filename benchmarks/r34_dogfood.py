"""One R34 dogfood engineering request; never counted in the paired trial."""
from pathlib import Path
import json
import os
from datetime import datetime, timezone
from benchmarks.r34 import benchmark_case
from benchmarks.r34_live import encode, put, digest
from distillflow.deepseek import DeepSeek, Budget

TASK = """Design one compact regression case for a real DistillFlow issue:
the shorter input (and fewer total logical tokens) can cost more than the
longer request because the longer has more cached prefix. Use DeepSeek V4
Pro CNY off-peak rates per million: cache hit 0.15, miss 4.5, output 13.5.
Choose YOUR OWN counts in the range 10..4000, no zero input or output,
zero cached input permitted; optimized output must equal baseline output.
Baseline and optimized costs must differ by at least 0.001 CNY.
Give exact nonnegative integer nanoyuan, not rounded currency.
Return only a JSON object with "baseline" and "optimized" (each containing
only "input", "cached", "output", and "nano_cny" integer fields) and
"reason": a short explanation (max 180 chars).
The attached public excerpt is a legacy flat-rate comparator. Do not copy
its billing authority or assume flat-rate pricing for this test."""
 
if __name__=="__main__":
    parent=Path(os.environ["USERPROFILE"])/"DF17N"/"R34-Proof"
    out=parent/"dogfood"
    out.mkdir()
    spec={"kind":"ENGINEERING_FIXTURE_ONLY","task_sha256":digest(TASK.encode()),
          "paired_comparison":False,"utc":datetime.now(timezone.utc).isoformat(),
          "model":"deepseek-v4-pro","max_tokens":700,"thinking":False,"attempt_key":"r34-dogfood-cache-01"}
    put(out/"intent.json",encode(spec))
    budget=Budget.open(parent/"campaign.sqlite3")
    with benchmark_case("charges",scratch=out) as (view,pin,pair):
        sdk=DeepSeek(budget=budget,installation=pin)
        choices=tuple(t for t in pair["arms"]["optimized"]["selection"] if t[0]=="cost.py")
        if len(choices)!=1:
            raise ValueError("unexpected public excerpt")
        approval=sdk.approve_new(view,task=TASK,selection=choices,model=spec["model"],max_tokens=700,
                                 thinking=False,attempt_key=spec["attempt_key"],public_data=True)
        put(out/"request.json",approval.payload)
        result=sdk.generate(approval)
        receipt=result["receipt"]
        check=sdk.reconcile(approval.attempt_id,receipt=receipt)
        if check!=receipt: raise ValueError("read back")
        put(out/"receipt.json",encode(receipt))
        if receipt["status"]=="COMPLETE":
            obj=json.loads(result["raw"])
            resp={"content":result["response"],"model":obj.get("model"),"usage":obj.get("usage"),
                  "finish_reason":receipt["finish"],"raw_sha256":digest(result["raw"])}
            put(out/"response.json",encode(resp))
        put(out/"campaign-budget.json",encode(budget.summary()))
        print(json.dumps({"status":receipt["status"],"input":(receipt.get("usage") or {}).get("input"),
                          "output":(receipt.get("usage") or {}).get("output")}))
