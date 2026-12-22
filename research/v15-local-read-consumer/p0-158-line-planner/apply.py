"""Apply exact planner to fixed public/synthetic P157 fixture and facts.
Requires independently pinned trusted P155 adapter on import path.
"""
import json,tempfile,zipfile,sys
from pathlib import Path
from planner import solve,facts_to_required,h
import workspace_adapter as W
def main(fixture,facts):
    fixture=Path(fixture);facts=Path(facts)
    assert h(fixture.read_bytes())=="4ca1335fe1ff5ba6d80fedda84a6fca540c01a3268ec7befac2f7d1604a5050b"
    assert h(facts.read_bytes())=="15b187d2e7545e03d7ef76f8fd5f5848e6e65827532dc1ba963d5af0f8107619"
    assert h(Path(W.__file__).read_bytes())=="3224d4d4cf31e62338da1d9c410b1c40baa42856d7f924a3cb6ee1c06dcf6df2"
    req=facts_to_required(json.loads(facts.read_bytes()))
    with zipfile.ZipFile(fixture) as z:src={n:z.read("fixture/"+n) for n in req}
    r=solve(src,req)
    with tempfile.TemporaryDirectory() as t:
        p=Path(t)
        for n,b in src.items():(p/n).write_bytes(b)
        a=W.Adapter(p,{n:"read_only" for n in src})
        try:
            bytes_read=0;covered={n:set() for n in src}
            for group in r["plan"]:
                raw=a.batch(W.encode(group));bytes_read+=len(raw);out=json.loads(raw)
                assert len(group)==len(out)
                for call,row in zip(group,out):
                    n=call["name"];assert row["sha256"]==h(src[n])
                    assert row["lines"]==[list(x) for x in enumerate(W.visible_lines(src[n])[call["start"]-1:call["end"]],call["start"])]
                    covered[n].update(x[0] for x in row["lines"])
            assert bytes_read==r["response_bytes"] and all(req[n]<=covered[n] for n in req) and a._snapshot()==src
        finally:a.close()
        return dict(plan=r,actual_adapter_response_bytes=bytes_read,actual_read_calls=r["calls"],actual_batches=r["batches"],exact_required_coverage=True,unchanged_sources=True,extra_same_file_lines=sum(len(covered[n]-req[n]) for n in req),prior_baseline_bytes=13788,savings_bytes=13788-r["total_bytes"],provider_calls=0)
if __name__=="__main__":print(json.dumps(main(sys.argv[1],sys.argv[2]),sort_keys=True))
