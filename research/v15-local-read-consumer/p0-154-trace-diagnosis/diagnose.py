"""Reconstruct P153 synthetic file bytes from recorded accepted operations.
Pure data reconciliation. No candidate import, execution, edits, replay or provider use.
Requires independently authenticated recovery and frozen package.
"""
import collections,hashlib,json,sqlite3,zipfile
from pathlib import Path
TRIGGER="338f2c64290ac46c6e91f1c51ecaf9a2ce7671a4"; RUN=51049861321
FIXTURE="4ca1335fe1ff5ba6d80fedda84a6fca540c01a3268ec7befac2f7d1604a5050b"
READ=("storage.py","continuity.py","current_reader.py","read_history.py","test_kit.py","unit.py","integration.py")
EDIT={"v16.py","v16_cli.py","test_v16.py","notes.md"}
def h(b):return hashlib.sha256(b).hexdigest()
def need(ok):
 if not ok:raise ValueError("HOLD_TRACE_RECONSTRUCTION")
def chunks(b):
 p=b.split(b"\n")
 return [x+b"\n" for x in p[:-1]]+([p[-1]] if p[-1] else [])
def read_json(p):return json.loads(p.read_bytes())
def classify_read(q,s):
 cause=set()
 if type(q.get("calls"))is not list:return {"malformed_batch"}
 if len(q["calls"])>8:cause.add("batch_count")
 seen=set()
 for op in q["calls"]:
  if type(op)is not dict:cause.add("malformed_op");continue
  marker=json.dumps(op,sort_keys=True)
  if marker in seen:cause.add("duplicate_op")
  seen.add(marker)
  if op.get("op")=="list":
   if set(op)!={"op"}:cause.add("list_extra_args")
   continue
  n=op.get("name")
  if n not in s:cause.add("absent_or_unknown_file");continue
  if op.get("op")=="lines":
   start,end=op.get("start"),op.get("end")
   if type(start)is not int or type(end)is not int:cause.add("line_type")
   elif start<1 or end<start:cause.add("line_order_or_start")
   else:
    if end>len(chunks(s[n])):cause.add("line_end_past_file")
    if end-start>=200:cause.add("line_window_over_200")
 return cause or {"other_read_validator"}
def diagnose(root,fixture,verify):
 root=Path(root);fixture=Path(fixture);a=root/"engine/private-audit"
 need(h(fixture.read_bytes())==FIXTURE)
 g=verify(root,TRIGGER,RUN,expected_mode="paid");need(g["known_usage_complete"] and g["attempts"]==120)
 with zipfile.ZipFile(fixture) as z:init={n:z.read("fixture/"+n) for n in READ}
 d=sqlite3.connect((root/"ledger/ledger.sqlite").absolute().as_uri()+"?mode=ro&immutable=1",uri=True)
 try:rows=d.execute("select id,lane,stage from attempts order by id").fetchall()
 finally:d.close()
 state={l:dict(init) for l in ("BASELINE","TREATMENT")};counts={l:collections.Counter() for l in state};accepted=collections.Counter();invalid=collections.Counter()
 for i,lane,stage in rows:
  s=state[lane];c=counts[lane]
  response=read_json(a/f"{i:03d}-response.json");calls=response["choices"][0]["message"].get("tool_calls") or []
  receipts=sorted(a.glob(f"{i:03d}-tool-*.json"));need(len(calls)==len(receipts))
  for call,rp in zip(calls,receipts):
   name=call["function"]["name"];r=read_json(rp);q=json.loads(call["function"]["arguments"])
   if type(r)is list and len(r)==1 and type(r[0])is dict and r[0].get("status")=="REPLACED":
    n=q["name"];need(n in EDIT and name in ("create_file","replace_file","replace_lines"));b=q["text"].encode()
    if name=="create_file":need(n not in s)
    if name in ("replace_file","replace_lines"):
     old=s[n];need(h(old)==q["old_sha256"])
     if name=="replace_lines":
      lines=chunks(old);start,end=q["start"],q["end"]
      need(1<=start<=end<=len(lines)+1)
      b=old+b if start==end==len(lines)+1 else b"".join(lines[:start-1])+b+b"".join(lines[end:])
    need(h(b)==r[0]["sha256"] and len(b)==r[0]["size"])
    s[n]=b;accepted[lane]+=1;continue
   if type(r)is not dict or r.get("status")!="INVALID_NO_EFFECT":continue
   invalid[lane]+=1
   if name=="workspace_batch":
    for cause in classify_read(q,s):c[cause]+=1
   elif name=="replace_lines":
    n=q.get("name");old=s.get(n)
    if old is None:c["write_absent"]+=1
    elif q.get("old_sha256")!=h(old):c["write_stale_sha"]+=1
    elif type(q.get("start"))is not int or type(q.get("end"))is not int:c["write_line_type"]+=1
    elif not 1<=q["start"]<=q["end"]<=len(chunks(old))+1:c["write_line_range"]+=1
    elif q["end"]==len(chunks(old))+1 and q["start"]!=q["end"]:c["write_range_includes_append"]+=1
    elif q["start"]==q["end"]==len(chunks(old))+1 and old and not old.endswith(b"\n"):c["write_append_nonterminated"]+=1
    elif r.get("reason")=="INVALID_ARGUMENT_SHAPE":c["write_shape"]+=1
    else:
     new=q["text"].encode();suffix=b"".join(chunks(old)[q["end"]:]);sep=b"\r\n" if b"\r\n" in old else b"\n"
     reason="replacement_missing_final_newline_before_suffix" if suffix and new and not new.endswith(sep) else "write_other_validator"
     c[reason]+=1
   elif name=="create_file":c["create_existing"]+=1
   else:c["other_rejected"]+=1
 for lane,s in state.items():
  final=read_json(a/f"{lane}-4-checkpoint.json")["report"]["source_hashes"]
  need({n:h(b) for n,b in s.items()}==final)
 return dict(schema="DF-P154-TRACE-DIAGNOSIS/1",trial=TRIGGER,run_id=RUN,occurrence=g["occurrence"],attempts=120,accepted_writes=dict(accepted),rejected_receipts=dict(invalid),invalid_causes={l:dict(c) for l,c in counts.items()},count_rule="a receipt may have multiple validation conflicts; not independent counts",exact_final_byte_maps=True,candidate_executions=0,provider_calls=0,actual_quality_inference=False)
if __name__=="__main__":
 import sys
 from recover_audit import verify
 print(json.dumps(diagnose(Path(sys.argv[1]),Path(sys.argv[2]),verify),sort_keys=True))
