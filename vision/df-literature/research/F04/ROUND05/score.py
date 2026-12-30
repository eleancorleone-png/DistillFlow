"""R05 scoring: python score.py display.json mapping.json feedback.json mapping_sha256
Feedback list: {id,clarity,rating,chase,answer} (answer integer 0..2 or null).
Mapping held privately until response; rows contain {id,pair,condition,answer,position}.
"""
from pathlib import Path as P
import json,sys,hashlib
CL={"没看懂":0,"大致理解":1,"清楚":2}
RA={k:i for i,k in enumerate(["拉完了","尬","微尬","一般","还行","有点意思","好看"])}
CH={"愿意":1,"看情况":0,"不愿意":0}
def sha(b):return hashlib.sha256(b).hexdigest()
def score(display,mapping,feedback):
    ids=[x["id"] for x in display]
    assert len(ids)==len(set(ids))==6
    rows=mapping["rows"]
    assert [x["id"] for x in rows]==ids
    assert len({x["id"] for x in feedback})==len(feedback) and set(x["id"] for x in feedback)<=set(ids)
    f={x["id"]:x for x in feedback}
    data=[]
    for x in rows:
        a=f.get(x["id"],{})
        assert a.get("clarity") in list(CL)+[None,"未评价"]
        assert a.get("rating") in list(RA)+[None,"未评价","没看懂"]
        assert a.get("chase") in list(CH)+[None,"未评价"]
        assert a.get("answer") in [0,1,2,None]
        data.append({**x,"actual":a,"clarity":CL.get(a.get("clarity")),
          "rating_ordinal":RA.get(a.get("rating")),"willing":CH.get(a.get("chase")),
          "correct":int(a["answer"]==x["answer"]) if a.get("answer") is not None else None})
    pairs=[]
    for pair in sorted(set(x["pair"] for x in data)):
        group=[x for x in data if x["pair"]==pair];assert len(group)==2 and {x["condition"] for x in group}=={"A","B"}
        a=next(x for x in group if x["condition"]=="A");b=next(x for x in group if x["condition"]=="B")
        delta={k:b[k]-a[k] if a[k] is not None and b[k] is not None else None for k in ("clarity","correct","rating_ordinal","willing")}
        pairs.append({"pair":pair,"first":group[0]["condition"],"A":a,"B":b,"delta":delta})
    assert len(pairs)==3
    metrics={}
    for k in ("clarity","correct","rating_ordinal","willing"):
        d=[p["delta"][k] for p in pairs if p["delta"][k] is not None]
        metrics[k]={"n":len(d),"wins":sum(x>0 for x in d),"ties":sum(x==0 for x in d),"losses":sum(x<0 for x in d),"mean_B_minus_A":sum(d)/len(d) if d else None}
    return {"metrics":metrics,"pairs":pairs}
if __name__=="__main__":
    dp,mp,fp,commit=sys.argv[1:]
    m=P(mp).read_bytes();assert sha(m)==commit
    d=P(dp).read_bytes();mapping=json.loads(m);assert sha(d)==mapping["display_sha256"]
    print(json.dumps(score(json.loads(d),mapping,json.loads(P(fp).read_bytes())),ensure_ascii=False,indent=2))
