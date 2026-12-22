"""P156 occurrence-bound decoded source footprint, not a token/cache forecast."""
import hashlib,json,zipfile,sqlite3,collections
from pathlib import Path
TRIAL="338f2c64290ac46c6e91f1c51ecaf9a2ce7671a4";RUN=51049861321
FIXTURE="4ca1335fe1ff5ba6d80fedda84a6fca540c01a3268ec7befac2f7d1604a5050b"
NAMES=("storage.py","continuity.py","current_reader.py","read_history.py","test_kit.py","unit.py","integration.py")
def h(b):return hashlib.sha256(b).hexdigest()
def need(x):
 if not x:raise ValueError("HOLD_CONTEXT_FOOTPRINT")
def analyze(root,fixture,verify):
 root=Path(root);a=root/"engine/private-audit";fixture=Path(fixture)
 need(h(fixture.read_bytes())==FIXTURE)
 g=verify(root,TRIAL,RUN,expected_mode="paid");need(g["attempts"]==120 and g["known_usage_complete"])
 with zipfile.ZipFile(fixture) as z:files={n:z.read("fixture/"+n) for n in NAMES}
 lookup={h(v):n for n,v in files.items()};need(len(lookup)==7)
 def walk(x):
  if type(x)is list:
   for v in x:yield from walk(v)
  elif type(x)is dict:
   name=lookup.get(x.get("sha256")) if type(x.get("sha256"))is str else None
   if name and type(x.get("text"))is str and x["text"].encode()==files[name]:yield name,len(files[name])
   else:
    for v in x.values():yield from walk(v)
 d=sqlite3.connect((root/"ledger/ledger.sqlite").absolute().as_uri()+"?mode=ro&immutable=1",uri=True)
 try:rows=d.execute("select id,lane from attempts order by id").fetchall()
 finally:d.close()
 out={l:dict(actual_read_responses=collections.Counter(),actual_read_body_bytes=0,request_instances=collections.Counter(),request_body_bytes=0,total_wire_request_bytes=0) for l in ("BASELINE","TREATMENT")}
 for i,lane in rows:
  s=out[lane]
  for p in a.glob(f"{i:03d}-tool-*.json"):
   for n,b in walk(json.loads(p.read_bytes())):s["actual_read_responses"][n]+=1;s["actual_read_body_bytes"]+=b
  raw=(a/f"{i:03d}-request.json").read_bytes();s["total_wire_request_bytes"]+=len(raw)
  q=json.loads(raw)
  for m in q["messages"]:
   if m["role"]!="tool":continue
   try:obj=json.loads(m["content"])
   except ValueError:continue
   for n,b in walk(obj):s["request_instances"][n]+=1;s["request_body_bytes"]+=b
 full=sum(map(len,files.values()))
 for l,s in out.items():
  s["actual_immutable_reads"]=sum(s["actual_read_responses"].values())
  s["hypothetical_full_preload_fixed_request_count_body_bytes"]=full*g["lanes"][l]["attempts"]
  s["actual_provider_input_cache_hit_rate"]=g["lanes"][l]["prompt_hit"]/(g["lanes"][l]["prompt_hit"]+g["lanes"][l]["prompt_miss"])
 return dict(schema="DF-P156-CONTEXT-FOOTPRINT/1",occurrence=g["occurrence"],run_id=RUN,source_bytes=full,distinct_immutable_sources=len(files),lanes=out,measure="Decoded exact source body instances; actual provider usage separate; full preload is constant request-count body-only math, not network bytes, token/cost forecast or hypothetical agent behavior.",provider_calls=0)
if __name__=="__main__":
 import sys
 from recover_audit import verify
 print(json.dumps(analyze(Path(sys.argv[1]),Path(sys.argv[2]),verify),sort_keys=True))
