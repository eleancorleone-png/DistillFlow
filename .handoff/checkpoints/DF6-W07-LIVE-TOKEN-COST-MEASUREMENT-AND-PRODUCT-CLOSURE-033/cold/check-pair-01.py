"""Offline independent recheck of one public synthetic benchmark, actual local Ollama responses.
Run: python -I -S -B check_pair.py ARCHIVE_DIR FIXTURE_JSON [--check-db]
No model invocation or code execution from model output.
"""
import base64, hashlib, json, sqlite3, sys
from decimal import Decimal
from pathlib import Path

def unique(items):
    d=dict(items)
    assert len(items)==len(d)
    return d

def parse(b):
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda n: int(n))

def sha(b):
    return hashlib.sha256(b).hexdigest()

def cjson(d):
    return json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf8")

def emit(**d):
    print(json.dumps(d,sort_keys=True,allow_nan=False),flush=True)

def checked_scalar(x):
    assert type(x) is int and x>=0
    return x

def independent_grade(s):
    try:
        doc=parse(s)
    except (TypeError, ValueError, AssertionError):
        return False
    if type(doc)!=dict or set(doc)!={"operator","results"}:
        return False
    # Only >= satisfies every case, and the public 5-vector is independently derived.
    if doc["operator"]!=">=" or type(doc["results"])!=list:
        return False
    for stock in range(0,20):
        for held in range(0,20):
            for requested in range(-3,25):
                expected = requested>0 and stock-held>=requested+2
                actual = requested>0 and max(0, stock-held-2)>=requested
                assert expected==actual
    return cjson(doc["results"])==b'[true,false,false,false,true]'

folder=Path(sys.argv[1])
raw_fixture=Path(sys.argv[2]).read_bytes()
assert sha(raw_fixture)=="6013c9c3c69823d7ef14ec96176427f239cf8d1c81432d5d5b6e7078e6698f71"
corpus=parse(raw_fixture)
def read(file):
    return parse((folder/file).read_bytes())
summary=read("summary.json")
assert summary["arm_order"]==["original","optimized"]
assert summary["generate_invocations_observed"]==2 and summary["bill_actual"] is None
assert not summary.get("run_failure")
assert summary["provider_tag_digest"]=="359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7"
assert summary["model"]=="qwen3:4b"
result=[]
for seq,arm,labels in [(1,"original",["orders.py","inventory.py","shipping.py","receipts.py"]),(2,"optimized",["orders.py","inventory.py"])]:
    a=summary["arms"][arm]
    r=a["receipt"]
    assert r["status"]=="COMPLETE" and r["synthetic"] is False
    assert r["attempt_id"]==a["attempt_id"] and a["read_only_reconcile_exact"] is True
    assert r["manifest_sha256"]==summary["benchmark_manifest"]
    assert r["artifact_sha256"]==summary["provider_tag_digest"]
    w=read(f"wire-{seq}.json")
    b=base64.b64decode(w["body_base64"],validate=True)
    assert len(b)==w["bytes"]==r["request_bytes"] and w['method']=='POST' and w['path']=='/api/generate'
    assert sha(b)==w["sha256"]==r["request_sha256"]==a["approved_payload_sha256"]
    body=parse(b)
    prompt=body.pop("prompt")
    assert body["model"]==summary["model"]==r["model"] and body["stream"] is False
    assert sha(cjson(body))==r["settings_sha256"]
    assert sha(prompt.encode())==r["prompt_sha256"] and len(prompt.encode())==r["prompt_bytes"]
    assert sha(corpus["task"].encode())==r["task_sha256"]
    expected="".join(f"--- {label} (current, byte 0) ---\n"+corpus["files"][label]+"\n" for label in labels)+"--- Task ---\n"+corpus["task"]
    assert prompt==expected and sum(len(corpus["files"][k].encode()) for k in labels)==r["context_bytes"]
    p=read(f"provider-{seq}.json")
    actual=p["payload"]
    assert p["raw_response_sha256"]==r["result_sha256"]
    raw_checked=False
    for key in ("raw_body_base64",):
        if key in p:
            raw=base64.b64decode(p[key],validate=True)
            assert sha(raw)==r["result_sha256"] and cjson(parse(raw))==cjson(actual)
            raw_checked=True
    assert raw_checked
    assert actual["model"]==r["model"] and actual["done"] is True and actual["done_reason"]==r["finish"]
    assert actual["response"]==a["answer"] and sha(a["answer"].encode())==r["response_sha256"]
    ok=independent_grade(a["answer"])
    assert a["quality_pass"] is ok
    i=checked_scalar(actual["prompt_eval_count"])
    o=checked_scalar(actual["eval_count"])
    cached=actual.get("prompt_eval_cached_count")
    assert cached is None or checked_scalar(cached)<=i
    counts=dict(input=i,output=o,total=i+o,cached_input=cached,reasoning=None)
    assert cjson(r["usage"])==cjson(counts)
    d={k:actual.get(k) for k in ("total_duration","load_duration","prompt_eval_duration","eval_duration")}
    assert cjson(r["provider_ns"])==cjson(d)
    assert all(checked_scalar(n)>=0 for n in d.values() if n is not None)
    result.append((r,ok))
    emit(arm=arm,request_sha256=sha(b),result_sha256=r["result_sha256"],raw_response_recomputed=raw_checked,
         answer_sha256=r["response_sha256"],quality=ok,usage=counts,ns=d,bytes=r["context_bytes"],settings=body)

(a,qa),(b,qb)=result
assert a["attempt_id"]!=b["attempt_id"]
assert all(a[k]==b[k] for k in ("project_sha256","manifest_sha256","task_sha256","model","artifact_sha256","settings_sha256","port","semantics"))
diff={k:a["usage"][k]-b["usage"][k] for k in ("input","output","total")}
comp=summary["comparison"]
assert comp["comparable"] is True and comp["token_delta"]==diff and comp["cost_delta"] is None
assert comp["quality_passed"] is bool(qa and qb and a["finish"]==b["finish"]=="stop")
for side,row in zip(("baseline","candidate"),(a,b)):
    billing=comp[side]
    assert billing["billing_verified"] is False and billing["actual_fee"] is None and billing["computed"] is None
    assert cjson(billing["receipt"])==cjson(row)
costs=summary["offline_benchmark_timing"]
assert costs and all(isinstance(x,dict) and checked_scalar(x["wall_ns"])>=0 and checked_scalar(x["process_cpu_ns"])>=0 for x in costs.values())
dbchecked=False
if "--check-db" in sys.argv:
    db=sqlite3.connect((folder/"inference.sqlite3").resolve().as_uri()+"?mode=ro", uri=True)
    try:
        rows=db.execute("SELECT id,body,checksum FROM attempts").fetchall()
        assert len(rows)==2
        for attempt,body,digest in rows:
            assert sha(body)==digest
            row,=[r for r,_ in result if r["attempt_id"]==attempt]
            assert cjson(parse(body))==cjson(row)
        dbchecked=True
    finally:
        db.close()
emit(input_output_total_baseline_minus_optimized=diff,quality_both=comp["quality_passed"],
     total_reduction_basis_points=round(Decimal(diff["total"])*10000/a["usage"]["total"]),
     provider_bill=None,local_cost_unknown=True,db_receipts_verified=dbchecked,cold_preparation=costs)
