"""Independent deterministic overlay on R2, no Git writes or persisted simulated approval."""
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import subprocess
import copy
import sys
from urllib.parse import quote,unquote

sys.path[:0]=[".handoff/model-tools/df-aem-001/r1",".handoff/governance/prompt-workflow"]
import aem002 as a, aem002_delta as d,aem002_pending as p, aem002_refresh as pub,aem002_governance as g,strategy as st
E="507925e032519404e10cdd66edb0a8fc1b2f0752"
C="15766ec9113529ae7b0ecdb64b02ff217c415b76"
T="DF-AEM-002-R2"
U=".handoff/checkpoints/"+T+"/"
I=U+"integration-receipt.json"
R=U+"replay-results.json"
J=U+"review-overlay.json"
S=".handoff/STATE.json"
N=".handoff/NEXT_TASK.json"
V="d"*40
P="e"*40
Z="f"*40
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda obj:json.dumps(obj,ensure_ascii=False,sort_keys=True).encode()
@lru_cache(None)
def underlying(url):
    return a.git_transport(Path.cwd())(url)
def raw(ref,path):
    return underlying(st.RAW+ref+"/"+quote(path,safe="/"))
original=pub.prior(raw,E)
assert len(original["pending"])==3 and original["coverage_commit"]==C
receipt=original["pending"][I]
assert raw(E,R)==raw(C,R) and raw(E,I)==raw(C,I) and H(raw(C,I))==receipt["sha256"]=="44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06"
assert H(raw(C,R))=="2f6f9889c86f71f8404f9cb104fda169dbf990eb0d84c8d4f13c711550ed13a2"
parsed=d.strict_json(raw(C,R))
assert parsed["passed"] is True and type(parsed["assertions"]) is int and parsed["assertions"]==111
assert sum(len(t["checks"]) for t in parsed["trials"])==111 and all(t["checks"] and all(v is True for v in t["checks"].values()) for t in parsed["trials"])
from replay_aem002_r2 import R1_HEAD,R1_COVERED,r1
ids={(name,mode,pair[0],pair[1]) for name,pair in list(r1.SLICES.items())+[("aem002_r1",(R1_COVERED,R1_HEAD))] for mode in ("brief","full")}
ids.add(("r1_live_recollection","brief",R1_COVERED,R1_HEAD))
assert len(parsed["trials"])==11 and ids=={(t["slice"],t["mode"],t["base"],t["head"]) for t in parsed["trials"]}
print('pins PASS; verified 11 unique historical [slice,mode,base,head] and 111 exact booleans, actual pending=3')
def proof(*, identity=receipt, rawreport=None, rawreceipt=None, path=R, delta=0, verified=True, wrongdigest=False, mirror=True, dup=False, missing=False):
    if rawreport is None: rawreport=raw(C,R)
    if rawreceipt is None: rawreceipt=raw(C,I)
    rv=D({"receipt":identity,"disposition":"outside_W07","formal_W07_acceptance_delta":delta,"independent_verification":{"verified":verified,"path":path,"sha256":H(rawreport) if not wrongdigest else "a"*64}})
    binding={**identity,"review":{"path":J,"sha256":H(rv)}}
    maps={}
    for name in [S,N]:
        q=json.loads(raw(E,name))
        if name==S or mirror:q["strategy_navigation"]["reconciled_receipts"]=[binding]*(2 if dup else 1)
        maps[(V,name)]=D(q)
    if not missing: maps[(V,J)]=rv
    maps[(identity["source_ref"],identity["path"])]=rawreceipt
    maps[(identity["source_ref"],path)]=rawreport
    return maps
def overlayread(overlay):
    def read(ref,path):
        if (ref,path) in overlay:return overlay[ref,path]
        if ref in (V,P,Z):
            if (V,path) in overlay:return overlay[V,path]
            if path==J:raise FileNotFoundError(path)
            return raw(E,path)
        return raw(ref,path)
    return read

def resolves(**kwargs):
    f=overlayread(proof(**kwargs))
    return p.nonproduct(kwargs.get("identity",receipt),V,d.strict_json(f(V,S)),d.strict_json(f(V,N)),f)
for options in [dict(path=U+"other.json"),dict(verified=1),dict(missing=True),dict(delta=False),dict(delta=1),dict(dup=True),dict(mirror=False),dict(wrongdigest=True),dict(identity=dict(receipt,source_ref=E)),dict(identity=dict(receipt,sha256="f"*64)),dict(identity=dict(receipt,task=T+"X"))]:
    assert not resolves(**options),options
for kind in ("drop","substitute","blank","count","nonbool","duplicate","wrong_cut","explicit","top"):
    b=copy.deepcopy(parsed)
    t=b["trials"][0]
    if kind=="drop":b["trials"].pop()
    if kind=="substitute":t["checks"]={**dict(list(t["checks"].items())[1:]),"other":True}
    if kind=="blank":t["checks"]={}
    if kind=="count":b["assertions"]=True
    if kind=="nonbool":t["checks"]["pins_and_task"]=1
    if kind=="duplicate":b["trials"][1]=t
    if kind=="wrong_cut":t["head"]=E
    if kind=="explicit":t["passed"]=False
    if kind=="top":b["passed"]=False
    assert not resolves(rawreport=D(b)),kind
print('negative probes PASS (11 binding + 9 replay mutations)')
print('R2 fixed raw report direct release:',bool(resolves()))

def run(overlay, cut=V, base=C):
    read=overlayread(overlay)
    def compare(src,last):
        assert (src,last) in [(C,E),(C,V),(V,P),(V,Z),(P,Z),(E,V)]
        if (src,last)==(C,E):return True,list(pub.MANAGED)
        if (src,last)==(C,V):return True,[S,N,J,*pub.MANAGED]
        if (src,last)==(E,V):return True,[S,N,J]
        if (src,last)==(P,Z):return True,[".handoff/model-tools/df-aem-001/r1/README.md"]
        if (src,last)==(V,Z):return True,[".handoff/model-tools/df-aem-001/r1/README.md",*pub.MANAGED]
        return True,list(pub.MANAGED)
    def transport(url):
        if url==st.API+"git/ref/heads/"+st.BRANCH: return D({"object":{"sha":cut}})
        if url.startswith(st.API+"compare/"):
            src,last=url.split("/")[-1].split("...")
            return D(dict(status="ahead",merge_base_commit=dict(sha=src),files=[dict(filename=x,status="added" if x==J else "modified") for x in compare(src,last)[1]]))
        if url.startswith(st.RAW):
            ref,path=url[len(st.RAW):].split("/",1)
            return read(ref,unquote(path))
        return underlying(url)
    def collect(ref,base):return a.make_packet(at=ref,base=base,read=transport)
    def prepare():
        return pub.prepare(expected_head=cut,source=cut,implementation=V,head=lambda:cut,read=read,compare=compare,collect=collect,render=a.markdown,governance_plan=lambda r,h:g.prepare_update(read,r,h))
    q=a.make_packet(read=transport)
    assert q['live_rechecked'] and q['base']==base and q['execution_authorized'] is False
    assert not q['conflicts'] and not q['gaps'],(q['conflicts'],q['gaps'])
    assert q['current']['formal_W07_acceptance_delta']==0 and q['current']['task_id'].endswith('053')
    return q,prepare,read

def tasks(q):
    return sorted(t["task"] for t in q["receipt_continuity"]["pending"])
no,_,rr=run({},cut=E)
assert len(tasks(no))==3 and p.publication_preserves(original,no,rr)
print('unmodified real head plus fixed HEAD transport: all three obligations present')
q,prepare,rr=run(proof())
print('real packet with in-memory paired registration:',tasks(q))
assert tasks(q)==["DF-AEM-002","DF-AEM-002-R1"], str(q["receipt_continuity"])
assert len(q["receipt_continuity"]["reconciled"])==1 and p.publication_preserves(original,q,rr)
assert not p.publication_preserves(original,q,overlayread(proof(mirror=False)))
assert not p.publication_preserves(original,q,overlayread(proof(missing=True)))
assert not p.publication_preserves(original,q,overlayread(proof(rawreport=raw(C,R)+b" ")))
plan=prepare()
assert plan['status']=='READY_TO_ARCHIVE',plan["status"]
layer=proof()
for tag in [P,Z]:
    for name,val in plan["files"].items():layer[tag,name]=val.encode()
pubbed=pub.prior(overlayread(layer),P)
assert len(pubbed["pending"])==2 and I not in pubbed["pending"]
for tag,expected in ((P,"NO_RELEVANT_CHANGE"),(Z,"READY_TO_ARCHIVE")):
    new,again,read=run(layer,tag,V)
    assert tasks(new)==tasks(q) and not new["receipt_continuity"]["reconciled"] and p.publication_preserves(pubbed,new,read)
    assert again()["status"]==expected
print("direct release, merge, publication_preserves (plus missing/changed review and mirror withdrawal), prepare, publication-only and fresh update PASS; no W07 effects")
