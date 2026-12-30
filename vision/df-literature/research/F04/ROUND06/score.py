"""Usage: python score.py display.json mapping.json feedback.json mapping_sha256"""
import json,sys,hashlib
from pathlib import Path as P
def sha(b):return hashlib.sha256(b).hexdigest()
def ordinal(xs):return {x:i for i,x in enumerate(xs)}
SCALES={
 'rating':ordinal(['拉完了','尬','微尬','一般','还行','有点意思','好看']),
 'clarity':ordinal(['没看懂','大致理解','清楚']),
 'chase':ordinal(['不愿意','看情况','愿意']),
 'motivation':ordinal(['不清楚','大致清楚','清楚']),
 'world':ordinal(['生硬','一般','自然']),
 'ai':ordinal(['明显','有一点','不明显'])}
MISSING={None,'未评价'}
def score(display,mapping,feedback):
 ids=[x['id'] for x in display];assert len(ids)==len(set(ids))==6
 rows=mapping['rows'];assert [x['id'] for x in rows]==ids
 assert len({x['id'] for x in feedback})==len(feedback) and set(x['id'] for x in feedback)<=set(ids)
 f={x['id']:x for x in feedback};data=[]
 for x in rows:
  a=f.get(x['id'],{})
  for k,scale in SCALES.items():
   allowed=set(scale)|MISSING|({'没看懂'} if k=='rating' else {'不适用'} if k=='world' else set())
   assert a.get(k) in allowed,(k,a.get(k))
  vals={k:s.get(a.get(k)) for k,s in SCALES.items()}
  vals['willing']=int(a['chase']=='愿意') if a.get('chase') in SCALES['chase'] else None
  vals['not_unreadable']=int(a['rating']!='没看懂') if a.get('rating') in set(SCALES['rating'])|{'没看懂'} else None
  data.append({**x,'actual':a,'values':vals})
 pairs=[]
 for pair in sorted({x['pair'] for x in data}):
  group=[x for x in data if x['pair']==pair];assert len(group)==2 and {x['condition'] for x in group}=={'A','B'}
  a=next(x for x in group if x['condition']=='A');b=next(x for x in group if x['condition']=='B')
  delta={k:b['values'][k]-a['values'][k] if a['values'][k] is not None and b['values'][k] is not None else None for k in a['values']}
  pairs.append({'pair':pair,'first':group[0]['condition'],'A':a,'B':b,'delta':delta})
 assert len(pairs)==3
 metrics={}
 for k in pairs[0]['delta']:
  d=[p['delta'][k] for p in pairs if p['delta'][k] is not None]
  metrics[k]={'n':len(d),'wins':sum(x>0 for x in d),'ties':sum(x==0 for x in d),'losses':sum(x<0 for x in d),'mean_B_minus_A':sum(d)/len(d) if d else None}
 return {'metrics':metrics,'pairs':pairs}
if __name__=='__main__':
 dp,mp,fp,commit=sys.argv[1:]
 m=P(mp).read_bytes();assert sha(m)==commit
 d=P(dp).read_bytes();mapping=json.loads(m);assert sha(d)==mapping['display_sha256']
 print(json.dumps(score(json.loads(d),mapping,json.loads(P(fp).read_bytes())),ensure_ascii=False,indent=2))
