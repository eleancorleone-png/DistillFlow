"""Score a revealed R04 forecast against real user answers; stdlib only.
Usage: python score.py final.json prediction.json feedback.json commitment_sha256
Feedback JSON: [{"id":"01","rating":"还行","chase":"愿意"},...]
Missing or 未评价 excluded separately by dimension.
"""
import sys,json,hashlib
from pathlib import Path
RATINGS=["拉完了","尬","微尬","一般","还行","有点意思","好看"]
CHASE=["愿意","看情况","不愿意"]
USES=["主线剧情","支线剧情","世界观填充","人物关系与成长","情绪与氛围","不值得保留","说不准"]
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(Path(p).read_bytes())
def score(samples,predict,feedback):
    ids=[r["id"] for r in samples]
    assert len(ids)==len(set(ids))==6
    assert [r["id"] for r in predict["forecasts"]]==ids
    assert len({r["id"] for r in feedback})==len(feedback)
    assert set(r["id"] for r in feedback)<=set(ids)
    actual={r["id"]:r for r in feedback}
    model={r["id"]:r for r in predict["forecasts"]}
    for f in model.values():
        assert f["rating"] in RATINGS+["没看懂"] and f["chase"] in CHASE and f["use"] in USES
    for a in actual.values():
        assert a.get("rating") in RATINGS+["没看懂","未评价",None]
        assert a.get("chase") in CHASE+["未评价",None]
        assert a.get("use") in USES+["未评价",None]
    methods={"model":model,
             "R02_mode":{i:{"rating":"还行","chase":"愿意"} for i in ids},
             "pooled_mode":{i:{"rating":"还行","chase":"看情况"} for i in ids}}
    out={}
    for name,m in methods.items():
        rec=[]
        for i in ids:
            a=actual.get(i,{})
            p=m[i]
            rating=a.get("rating");chase=a.get("chase")
            rec.append(dict(id=i,actual_rating=rating,predicted_rating=p["rating"],
                actual_chase=chase,predicted_chase=p["chase"],
                rating_match=(rating==p["rating"]) if rating not in (None,"未评价") else None,
                chase_match=(chase==p["chase"]) if chase not in (None,"未评价") else None,
                binary_match=((chase=="愿意")== (p["chase"]=="愿意")) if chase not in (None,"未评价") else None,
                ordinal_error=abs(RATINGS.index(rating)-RATINGS.index(p["rating"])) if rating in RATINGS and p["rating"] in RATINGS else None))
        metrics={}
        for key in ("rating_match","chase_match","binary_match","ordinal_error"):
            vals=[r[key] for r in rec if r[key] is not None]
            metrics[key]={"sum":sum(vals),"n":len(vals),"mean":sum(vals)/len(vals) if vals else None}
        out[name]={"metrics":metrics,"rows":rec}
    rows=[{"id":i,"actual_use":actual.get(i,{}).get("use"),"predicted_use":model[i]["use"],"match":actual.get(i,{}).get("use")==model[i]["use"] if actual.get(i,{}).get("use") not in (None,"未评价") else None} for i in ids]
    vals=[r["match"] for r in rows if r["match"] is not None]
    out["use_exploratory"]={"sum":sum(vals),"n":len(vals),"mean":sum(vals)/len(vals) if vals else None,"rows":rows}
    return out
if __name__=="__main__":
    sp,pp,fp,commit=sys.argv[1:]
    raw=Path(pp).read_bytes()
    assert sha(raw)==commit,"forecast commitment mismatch"
    pred=json.loads(raw)
    assert sha(Path(sp).read_bytes())==pred["sample_sha256"],"sample hash mismatch"
    print(json.dumps(score(read(sp),pred,read(fp)),ensure_ascii=False,indent=2))
