"""Counterfactual read-page availability on P153 recorded pre-action states.
No model re-execution, no mutation, no legacy request auto-routing.
"""
import collections,hashlib,json,sqlite3,zipfile,sys
from pathlib import Path
import workspace_adapter as A
def h(b):return hashlib.sha256(b).hexdigest()
def need(x):
 if not x:raise ValueError("HOLD_TRACE_PAGE")
def main(root,fixture):
 root=Path(root);fixture=Path(fixture);audit=root/"engine/private-audit"
 need(h(fixture.read_bytes())=="4ca1335fe1ff5ba6d80fedda84a6fca540c01a3268ec7befac2f7d1604a5050b")
 with zipfile.ZipFile(fixture) as z:init={n.split("/")[-1]:z.read(n) for n in z.namelist() if n.startswith("fixture/") and n.endswith(".py")}
 d=sqlite3.connect((root/"ledger/ledger.sqlite").absolute().as_uri()+"?mode=ro&immutable=1",uri=True)
 try:
  need(d.execute("select occurrence from config").fetchone()[0]==h(b"338f2c64290ac46c6e91f1c51ecaf9a2ce7671a4:51049861321"))
  rows=d.execute("select id,lane from attempts order by id").fetchall()
 finally:d.close()
 need(len(rows)==120)
 state={l:dict(init) for l in ("BASELINE","TREATMENT")};counts={l:collections.Counter() for l in state}
 for i,l in rows:
  s=state[l]
  calls=json.loads((audit/f"{i:03d}-response.json").read_text())["choices"][0]["message"].get("tool_calls") or []
  rs=sorted(audit.glob(f"{i:03d}-tool-*.json"));need(len(calls)==len(rs))
  for call,p in zip(calls,rs):
   name=call["function"]["name"];q=json.loads(call["function"]["arguments"]);r=json.loads(p.read_bytes())
   if type(r)is list and len(r)==1 and type(r[0])is dict and r[0].get("status")=="REPLACED":
    n=q["name"];b=q["text"].encode()
    if name=="replace_lines":
     old=s[n];need(h(old)==q["old_sha256"]);b=A.splice(old,q)
    need(h(b)==r[0]["sha256"] and len(b)==r[0]["size"]);s[n]=b
   if name!="workspace_batch" or type(r)is not dict or r.get("status")!="INVALID_NO_EFFECT":continue
   for op in q.get("calls",[]):
    if type(op)is not dict or op.get("op")!="lines" or op.get("name") not in s:continue
    start,end=op.get("start"),op.get("end");raw=s[op["name"]];line_count=len(A.line_chunks(raw))
    if type(start)is not int or type(end)is not int or not 1<=start<=end or end<=line_count:continue
    before=h(raw);page=A.read_page(raw,start,min(end-start+1,200))
    need(page["sha256"]==before==h(raw) and page["line_count"]==line_count and len(page["lines"])<=200)
    if page["lines"]:
     want=[list(pair) for pair in enumerate(A.visible_lines(raw)[page["actual_start"]-1:page["actual_end"]],page["actual_start"])]
     need(page["lines"]==want)
     counts[l]["read_page_has_exact_body"]+=1
    else:counts[l][page["status"]+"_NO_BODY"]+=1
    counts[l]["historical_line_end_past_file_requests"]+=1
 for l,s in state.items():need({n:h(b) for n,b in s.items()}==json.loads((audit/f"{l}-4-checkpoint.json").read_text())["report"]["source_hashes"])
 return dict(counters={l:dict(c) for l,c in counts.items()},exact_final_state=True,provider_calls=0,candidate_executions=0,comparison="new explicit read-page request on historical state; not automatic replay or provider behavior proof")
if __name__=="__main__":print(json.dumps(main(sys.argv[1],sys.argv[2]),sort_keys=True))
