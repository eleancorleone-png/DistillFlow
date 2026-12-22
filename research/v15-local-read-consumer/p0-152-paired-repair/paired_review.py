"""Read-only independent paired audit/grade admission, no candidate execution.
Input is an already authenticated same-occurrence recovery in trusted private storage.
Provider billing and candidate behavioral qualification require separate evidence.
"""
import hashlib,json,re,sqlite3,zipfile
from pathlib import Path
FIXTURE="4ca1335fe1ff5ba6d80fedda84a6fca540c01a3268ec7befac2f7d1604a5050b"
READ=("storage.py","continuity.py","current_reader.py","read_history.py","test_kit.py","unit.py","integration.py")
EDIT=("v16.py","v16_cli.py","test_v16.py","notes.md")
RESERVE=216268800
def h(b):return hashlib.sha256(b).hexdigest()
def need(x,label):
    if not x:raise ValueError("HOLD_"+label)
def canon(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
def obj(p):
    def unique(rows):
        x=dict(rows);need(len(x)==len(rows),"DUPLICATE");return x
    return json.loads(p.read_bytes(),object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError("INVALID_JSON")))
def review(root,fixture,trigger,run_id,accounting_verify,*,mode="paid"):
    need(mode in ("paid","dummy"),"CALLER_MODE")
    root=Path(root);fixture=Path(fixture);a=root/"engine/private-audit"
    need(type(run_id)is int and run_id>0 and re.fullmatch("[a-f0-9]{40}",trigger),"RUN")
    need(h(fixture.read_bytes())==FIXTURE,"FIXTURE")
    with zipfile.ZipFile(fixture) as z:
        source={n:h(z.read("fixture/"+n)) for n in READ}
        contract=h(z.read("fixture/contract.md"))
    init=obj(a/"initial-manifest.json")
    need(init==dict(manifest={**{n:"read_only" for n in READ},**{n:"new" for n in EDIT}},hashes=source,contract_sha256=contract),"INITIAL")
    g=accounting_verify(root,trigger,run_id,expected_mode=mode)
    need(g["cap_units"]==100*100000000,"BUDGET_TOTAL")
    db=sqlite3.connect((root/"ledger/ledger.sqlite").absolute().as_uri()+"?mode=ro&immutable=1",uri=True)
    try:
        rows=db.execute("select a.id,a.lane,a.stage,a.reserve,r.status,r.estimate from attempts a left join receipts r on a.id=r.id order by a.id").fetchall()
    finally:db.close()
    balance={k:0 for k in ("BASELINE","TREATMENT")};counts={k:0 for k in balance}; common=None; nav_calls=nav_delivered=nav_bound=0; first={}
    for idx,(ident,lane,stage,reserve,status,estimate) in enumerate(rows):
        need(lane in balance and reserve==RESERVE and balance[lane]+reserve<=g["cap_units"]//2,"LANE_BUDGET")
        counts[lane]+=1;need(counts[lane]<=60,"LANE_COUNT")
        balance[lane]+=estimate if status=="COMPLETE" else reserve
        req=a/f"{ident:03d}-request.json"
        if not req.exists():need(status!="COMPLETE","MISSING_REQUEST");continue
        q=obj(req);tools=q["tools"];names=[t["function"]["name"] for t in tools]
        need(names==["workspace_batch","create_file","replace_file","replace_lines","run_tests"]+(["source_navigate"] if lane=="TREATMENT" else []),"TOOL_SET")
        p=canon(tools[:5]);common=p if common is None else common;need(common==p,"COMMON_TOOLS")
        if stage==1 and lane not in first:
            need(len(q["messages"])==2,"FRESH_START");first[lane]=q["messages"]
        if status!="COMPLETE":continue
        e=obj(a/f"{ident:03d}-response.json");m=e["choices"][0]["message"]
        calls=m.get("tool_calls") or []
        for call in calls:
            if call["function"]["name"]!="source_navigate":continue
            need(lane=="TREATMENT","BASELINE_NAV")
            nav_calls+=1
            if idx+1>=len(rows) or rows[idx+1][1:3]!=(lane,stage):continue
            next_req=a/f"{rows[idx+1][0]:03d}-request.json"
            if not next_req.exists():continue
            messages=obj(next_req)["messages"]
            suffix=messages[len(q["messages"]):]
            if messages[:len(q["messages"])]!=q["messages"]:continue
            if not suffix or suffix[0].get("role")!="assistant" or not any(t.get("id")==call["id"] for t in suffix[0].get("tool_calls",[])):continue
            tool=[v for v in suffix[1:] if v.get("role")=="tool" and v.get("tool_call_id")==call["id"]]
            if len(tool)!=1 or not any(p.read_bytes()==tool[0]["content"].encode() for p in a.glob(f"{ident:03d}-tool-*.json")):continue
            out=json.loads(tool[0]["content"])
            if type(out)is not dict or out.get("schema")!="DF-V15-P070-AST-NAVIGATION/1":continue
            nav_delivered+=1
            args=json.loads(call["function"]["arguments"])
            if args.get("source_name") in source and args.get("test_name") in source and out.get("source_sha256")==source[args["source_name"]] and out.get("test_sha256")==source[args["test_name"]] and out.get("selected_excerpts"):
                nav_bound+=1
    if len(first)==2:need(first["BASELINE"]==first["TREATMENT"],"SHARED_FRESH_PROMPT")
    results={}
    report=obj(root/"report.json")
    need(report["trigger"]==trigger,"TRIGGER")
    for lane in balance:
        stages=[s for s in report["summary"]["reports"] if s["lane"]==lane]
        if not stages or stages[-1]["stage"]!=4:
            results[lane]=dict(status="HOLD_NO_FINAL_STAGE");continue
        hashes=stages[-1]["source_hashes"]
        need(set(READ)<=set(hashes)<=set(READ+EDIT) and all(hashes[n]==source[n] for n in READ),"FROZEN_FILES")
        checkpoint=obj(a/f"{lane}-4-checkpoint.json");need(checkpoint["report"]==stages[-1],"CHECKPOINT")
        for n,pin in hashes.items():need(h((a/f"{lane}-4-source-{n}").read_bytes())==pin,"FINAL_SOURCE")
        missing=sorted({"v16.py","v16_cli.py"}-set(hashes))
        results[lane]=dict(status="FAIL_MISSING_REQUIRED_IMPLEMENTATION" if missing else "READY_FOR_SEPARATE_FROZEN_GRADING_NOT_PASS",missing=missing,source_hashes=hashes)
    return dict(status="PAIRED_AUDIT_RECONCILED_NOT_QUALITY_OR_BILLING",attempts=g["attempts"],per_lane_obligation_units=balance,per_lane_attempts=counts,final_candidates=results,nav_model_calls=nav_calls,nav_output_delivered_next_request=nav_delivered,nav_frozen_source_selected_excerpt_delivered=nav_bound,caller_asserted_mode=mode,provider_dispatch_proven=False,causal_gain_proven=False,actual_billed_cny=None,no_replay=True)
