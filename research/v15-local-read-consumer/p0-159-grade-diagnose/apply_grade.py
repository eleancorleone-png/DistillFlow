"""P159 second task: use unchanged P158 planner on fixed trusted grader sources."""
from pathlib import Path
from planner import solve,h,measure,visible
import workspace_adapter as W
import tempfile,json,sys
PINS={"grade.py":"dfc8e771abc8166c0512c838536724a722f3b4a9b466e44271b141d037a86530","supervisor.py":"cba80b3cf14c8a14542206a69bffd3c0a6f49267e411417432c88f5f7eceaf21","lifetime.py":"3c50bf36b4422e74ed31773ae4ce5084cf111093f062a768a1609500bddb7d6f"}
def main(path,fact_path):
    assert h(Path(W.__file__).read_bytes())=="3224d4d4cf31e62338da1d9c410b1c40baa42856d7f924a3cb6ee1c06dcf6df2"
    assert h(Path(__file__).with_name("planner.py").read_bytes())=="db9615030e38e8347dd85d611c9c2945aab1195d191f3f57e8631aa8a53b69f2"
    sources={n:(Path(path)/n).read_bytes() for n in PINS};assert all(h(sources[n])==pin for n,pin in PINS.items())
    raw=Path(fact_path).read_bytes()
    required={n:{i for a,b in r for i in range(a,b+1)} for n,r in json.loads(raw).items()};assert set(required)==set(PINS)
    plan=solve(sources,required)
    # A strong deterministic ordinary two-policy baseline: exact disjoint ranges vs contiguous per file.
    def ranges(ls):
       out=[]
       for i in sorted(ls):
          if out and i==out[-1][1]+1:out[-1]=(out[-1][0],i)
          else:out.append((i,i))
       return out
    view={n:(b,visible(b)) for n,b in sources.items()}
    candidates=[]
    for contiguous in (False,True):
      flat=[]
      for n in sorted(required):
       rr=[(min(required[n]),max(required[n]))] if contiguous else ranges(required[n])
       for a,b in rr:
        for start in range(a,b+1,200):flat.append(dict(op="lines",name=n,start=start,end=min(start+199,b)))
      candidates.append(measure(flat,view,required))
    baseline=min(candidates,key=lambda q:q["total_bytes"])
    with tempfile.TemporaryDirectory() as tmp:
      private=Path(tmp)
      for n,b in sources.items():(private/n).write_bytes(b)
      a=W.Adapter(private,{n:"read_only" for n in sources});bytes_read=0;covered={n:set() for n in sources};pack=[]
      try:
       for group in plan["plan"]:
        raw_resp=a.batch(W.encode(group));bytes_read+=len(raw_resp);answers=json.loads(raw_resp);assert len(answers)==len(group)
        for req,row in zip(group,answers):
         n=req["name"];assert row["sha256"]==PINS[n];covered[n].update(i for i,_ in row["lines"])
         pack.append(dict(file=n,start=req["start"],end=req["end"],lines=row["lines"]))
       assert bytes_read==plan["response_bytes"] and all(required[n]<=covered[n] for n in required) and a._snapshot()==sources
      finally:a.close()
    summary=dict(plan=plan,baseline_bytes=baseline["total_bytes"],baseline_calls=baseline["calls"],baseline_batches=baseline["batches"],actual_response_bytes=bytes_read,unchanged_sources=True,coverage=True,facts_sha256=h(raw),extra_lines=sum(len(covered[n]-required[n]) for n in required),provider_calls=0)
    return summary,pack
if __name__=="__main__":
 s,p=main(*sys.argv[1:]);print(json.dumps(s,sort_keys=True))
 for item in p:
  print("=== "+item["file"]+":"+str(item["start"])+"-"+str(item["end"])+" ===")
  for n,line in item["lines"]:print(f"{n:03}: {line}")
