"""P157 exact predeclared span coverage/local wire comparison, no model."""
import json,hashlib,sys
from pathlib import Path
import orchestrator as O
import workspace_adapter as W
HOST=Path(sys.argv[1]).resolve();F=Path(__file__).resolve().parent/"facts.json"
NAMES=("continuity.py","storage.py","test_kit.py")
def h(b):return hashlib.sha256(b).hexdigest()
def need(x):
 if not x:raise ValueError("HOLD_SUBSTITUTION")
def ranges(lines):
 if not lines:return []
 a=prev=None;out=[]
 for i in sorted(lines):
  if prev is None:a=i
  elif i!=prev+1:out.append((a,prev));a=i
  prev=i
 return out+[(a,prev)]
def C(x):return O.c(x)
def compare():
 facts=json.loads(F.read_bytes());need(set(facts)=={f"F{i}" for i in range(1,10)})
 source={n:(HOST/"fixture"/n).read_bytes() for n in NAMES}
 need({n:h(source[n]) for n in source}=={"continuity.py":"2eaee5742aef20111f5bb33f69ed8cf6885d1e5e886c727025073a99d6cba01a","storage.py":"51b888a785c0ef008a64931d81d519f9d6c8cc6b0ce95ee7a527a5e4610afe18","test_kit.py":"05659ad9357a51f8f35656facef48b495e542b7ca8552959504c122169c7a52c"})
 required={}
 by_fact={}
 for id,r in facts.items():
  s=r["sources"] if "sources" in r else {r["source"]:r["ranges"]}
  by_fact[id]={n:{i for a,b in rs for i in range(a,b+1)} for n,rs in s.items()}
  for n,ls in by_fact[id].items():
   need(n in source and max(ls)<=len(W.visible_lines(source[n])));required.setdefault(n,set()).update(ls)
 def ordinary(sets):
  choices=[]
  for compact in (False,True):
   calls=[]
   for n in sorted(sets):
    ls=sets[n]
    spans=[] if not ls else ([(min(ls),max(ls))] if compact else ranges(ls))
    for a,b in spans:
     for start in range(a,b+1,200):
      calls.append(dict(op="lines",name=n,start=start,end=min(b,start+199)))
   need(all(x["end"]-x["start"]<200 for x in calls))
   req=resp=0; batches=[]
   for i in range(0,len(calls),8):
    batch=calls[i:i+8];batches.append(batch)
    responses=[dict(lines=list(enumerate(W.visible_lines(source[x["name"]])[x["start"]-1:x["end"]],x["start"])),sha256=h(source[x["name"]])) for x in batch]
    req+=len(C(dict(name="workspace_batch",arguments=dict(calls=batch))));resp+=len(C(responses))
   choices.append(dict(policy="per_source_contiguous" if compact else "exact_disjoint",batches=batches,request_bytes=req,response_bytes=resp))
  return min(choices,key=lambda q:q["request_bytes"]+q["response_bytes"])
 baseline=ordinary(required)
 N=O.load_pinned("portable_navigation",HOST/"nav/adapter.py");N.verify()
 snap=tuple((n,source[n],h(source[n])) for n in ("continuity.py","test_kit.py"))
 meta=N.navigate(snap,"continuity.py","test_kit.py","append_version",[])
 m=json.loads(meta);ids=["target"]+[q["id"] for q in m["direct_helper_candidates"]][:7]
 raw=N.navigate(snap,"continuity.py","test_kit.py","append_version",ids);p=json.loads(raw)
 span={"target":p["target"]["span"]};span.update({x["id"]:x["span"] for x in p["direct_helper_candidates"]})
 provided={n:set() for n in source};compact=[]
 for x in p["selected_excerpts"]:
  t=span[x["id"]];s=source["continuity.py"];start,end=t["start_line"],t["end_line"]
  exact=b"".join(W.line_chunks(s)[start-1:end]);need(exact.decode()==x["utf8_text"] and h(exact)==x["utf8_sha256"])
  provided["continuity.py"].update(range(start,end+1))
  compact.append(dict(id=x["id"],start=start,end=end,sha256=h(exact),text=exact.decode()))
 # Direct helper model is explicitly partial: source/test pins and no discovered tests; no test bodies claimed.
 compact_frame=dict(schema="DF-GOAL-BOUND-EXCERPTS/1",source="continuity.py",source_sha256=h(source["continuity.py"]),test="test_kit.py",test_sha256=h(source["test_kit.py"]),target="append_version",selected=compact,test_candidates=len(p["test_candidates"]),coverage="UNKNOWN_STATIC_ONLY",fallback="Read exact missing source spans with ordinary read_page/lines.")
 fully=[f for f,ss in by_fact.items() if all(ls<=provided[n] for n,ls in ss.items())]
 partial=[f for f,ss in by_fact.items() if f not in fully and any(ls&provided[n] for n,ls in ss.items())]
 missing={n:ls-provided[n] for n,ls in required.items()}
 fallback=ordinary(missing)
 need(all(required[n]<=provided[n]|missing[n] for n in required))
 def total(x):return x["request_bytes"]+x["response_bytes"]
 return dict(schema="DF-P157-SUBSTITUTION-COMPARISON/1",facts_sha256=h(F.read_bytes()),required_fact_count=len(facts),full_span_facts=fully,partial_span_facts=partial,missing_full_facts=sorted(set(facts)-set(fully)),baseline=baseline,baseline_total_serialized_bytes=total(baseline),projection_native_bytes=len(raw),projection_compact_frame_bytes=len(C(compact_frame)),fallback=fallback,native_with_fallback_bytes=len(raw)+total(fallback),compact_with_fallback_bytes=len(C(compact_frame))+total(fallback),fallback_all_required_byte_spans_covered=True,test_candidates=len(p["test_candidates"]),semantics="Coverage of independently frozen exact physical source line spans only; oracle ranges are an optimistic strong ordinary baseline and known fallback, not model discovery or actual quality. Wire body byte comparison; provider token/cache and end-to-end costs unknown.",provider_calls=0)
if __name__=="__main__":print(json.dumps(compare(),sort_keys=True))
