"""P158 exact finite planning of authorized, already-known required physical lines.

No content discovery, authority, execution, token or provider-cost inference.
Optimize nonoverlapping intervals whose endpoints are required line numbers.
Allowed ordinary workspace_batch schema, at most 200 lines/call and 8 calls/batch.
Larger response-boundary profiles are explicitly unsupported, not declared UNSAT.
"""
from hashlib import sha256
import json,re
MAX_LINES=200;MAX_BATCH=8;OUTPUT_CAP=128*1024;FILE_CAP=64*1024;MAX_POINTS=512
def C(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode("utf-8")
def h(b):return sha256(b).hexdigest()
def need(x,label):
    if not x:raise ValueError("HOLD_"+label)
def visible(raw):
    need(type(raw)is bytes and len(raw)<=FILE_CAP and b"\x00" not in raw,"SOURCE")
    parts=raw.split(b"\n")
    return [p.removesuffix(b"\r").decode("utf-8","strict") for p in parts[:-1]]+([parts[-1].decode("utf-8","strict")] if parts[-1] else [])
def call(n,a,b):return dict(op="lines",name=n,start=a,end=b)
def response(n,a,b,src):
    raw,lines=src[n];return dict(lines=[[i,lines[i-1]] for i in range(a,b+1)],sha256=h(raw))
def request(calls):return dict(name="workspace_batch",arguments=dict(calls=calls))
REQ0=len(C(request([])));RESP0=len(C([]));BATCH_OVERHEAD=REQ0+RESP0-2
def measure(calls,src,required):
    seen={n:set() for n in required};req=resp=0;groups=[]
    for i in range(0,len(calls),MAX_BATCH):
        group=calls[i:i+MAX_BATCH];answers=[]
        for x in group:
            need(set(x)=={"op","name","start","end"} and x["op"]=="lines","CALL")
            n=x["name"];a=x["start"];b=x["end"]
            need(n in required and type(a)is int and type(b)is int and 1<=a<=b<=len(src[n][1]) and b-a<MAX_LINES,"RANGE")
            s=set(range(a,b+1));need(not (seen[n]&s),"OVERLAP");seen[n].update(s)
            answers.append(response(n,a,b,src))
        req+=len(C(request(group)));body=len(C(answers));need(body<=OUTPUT_CAP,"BATCH_CAP");resp+=body;groups.append(group)
    need(all(required[n]<=seen[n] for n in required),"COVERAGE")
    return dict(request_bytes=req,response_bytes=resp,total_bytes=req+resp,calls=len(calls),batches=len(groups),plan=groups)
def source_table(name,required,src):
    raw,lines=src[name];points=sorted(required);n=len(points)
    # Prefix sums of the exact JSON encoding of each visible line pair.
    prefix=[0]
    for i,t in enumerate(lines,1):prefix.append(prefix[-1]+len(C([i,t])))
    row0=len(C(dict(lines=[],sha256=h(raw))))
    def cost(a,b):
        # Exact response item = empty row + line-pair bytes + between-item commas.
        return len(C(call(name,a,b)))+row0+prefix[b]-prefix[a-1]+b-a+2
    dp=[{} for _ in range(n+1)];dp[0][0]=(0,None)
    evals=0
    for i in range(n):
        for j in range(i,n):
            a,b=points[i],points[j]
            if b-a>=MAX_LINES:break
            w=cost(a,b);evals+=1
            # Source-specific disjoint partition of consecutive required points.
            for k,(prev,_) in dp[i].items():
                v=prev+w;cur=dp[j+1].get(k+1)
                if cur is None or v<cur[0]:dp[j+1][k+1]=(v,(i,k,a,b))
    table={}
    for k,(value,_) in dp[n].items():
        cur=n;ck=k;P=[]
        while cur:
            _,back=dp[cur][ck];i,pk,a,b=back;P.append(call(name,a,b));cur,ck=i,pk
        table[k]=(value,list(reversed(P)))
    # Sufficient universal bound for this source: every nonoverlapping solution
    # includes at most all source line-pairs, at most n item envelopes and commas.
    ub=prefix[-1]+len(lines)+n*(row0+1)
    return table,ub,evals
def solve(sources,required):
    need(type(sources)is dict and type(required)is dict and bool(required) and set(required)<=set(sources),"INPUT")
    need(len(required)<=16 and all(type(v)is set and v and all(type(i)is int and i>=1 for i in v) for v in required.values()),"POINTS")
    need(sum(map(len,required.values()))<=MAX_POINTS,"POINT_CAP")
    src={}
    for n in sorted(required):
        need(type(n)is str and re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}",n) and (n.endswith(".py") or n=="notes.md"),"NAME")
        raw=sources[n];ls=visible(raw);need(max(required[n])<=len(ls),"SOURCE_RANGE");src[n]=(raw,ls)
    global_table={0:(0,[])};upper=RESP0;evals=0
    for n in sorted(required):
        t,ub,ev=source_table(n,required[n],src);upper+=ub;evals+=ev
        # All responses together fit a single 128 KiB bound; hence any grouping
        # of them into batches of eight also fits. Otherwise this DP cannot
        # claim optimality without solving separate batch packing.
        need(upper<=OUTPUT_CAP,"BUDGET_PROFILE_UNSUPPORTED")
        new={}
        for a,(av,ap) in global_table.items():
            for b,(bv,bp) in t.items():
                v=av+bv;k=a+b;cur=new.get(k)
                if cur is None or v<cur[0]:new[k]=(v,ap+bp)
        global_table=new
    costs=[(v+((k+MAX_BATCH-1)//MAX_BATCH)*BATCH_OVERHEAD,k,p) for k,(v,p) in global_table.items()]
    predicted,k,flat=min(costs,key=lambda x:(x[0],x[1]))
    exact=measure(flat,src,required);need(exact["total_bytes"]==predicted and exact["calls"]==k,"MEASURE_MISMATCH")
    return dict(status="OPTIMAL_NORMALIZED_FINITE_PLAN_ONLY",**exact,source_sha256={n:h(sources[n]) for n in required},required_line_count=sum(map(len,required.values())),response_upper_bound=upper,intervals_evaluated=evals,table_call_counts=len(costs),metric="canonical ordinary request object + response item array bytes; known required physical lines only; static authorization and token/cost/semantic effects not inferred")
def facts_to_required(facts):
    req={}
    for r in facts.values():
        by=r["sources"] if "sources" in r else {r["source"]:r["ranges"]}
        for n,groups in by.items():
            for a,b in groups:need(type(a)is int and type(b)is int and 1<=a<=b,"FACT_RANGE");req.setdefault(n,set()).update(range(a,b+1))
    return req
