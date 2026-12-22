"""Exact constrained-planning dispatch for the explicitly supported synthetic schema.

No natural-language formalization claim, no model, no authorization or action.
Returns a deterministic proposed choice for this finite problem only.
"""
import hashlib,json,pathlib,re,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
def need(x):
    if not x:raise ValueError('HOLD_UNSUPPORTED_OR_MISMATCH')
def h(b):return hashlib.sha256(b).hexdigest()
def c(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def parse(raw):
    def pairs(rows):
        x={}
        for k,v in rows:need(k not in x);x[k]=v
        return x
    def reject(_):raise ValueError('NONFINITE')
    need(type(raw) is bytes and 0<len(raw)<=65536)
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_constant=reject)
def keys(x,*k):need(type(x) is dict and set(x)==set(k))
def ref(text):
    need(type(text) is str)
    b=text.encode('utf-8');need(1<=len(b)<=32768)
    return {'sha256':h(b),'size':len(b)}
def hex64(v):need(type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None)
def check_ref(v):
    keys(v,'sha256','size');hex64(v['sha256']);need(type(v['size']) is int and 1<=v['size']<=32768)
ROLES={'decision','evidence','policy'}
RULES=['only select tasks not in done, blocked, or forbidden',
       'all prerequisites of selected tasks must be selected or in done',
       'no selected conflicting pair in either direction',
       'exactly one of 04 and 05 must be selected',
       'total cost <= budget, count <= max_actions',
       'done tasks satisfy prerequisites but do not contribute new cost or value']
OBJECTIVE='maximize sum value; ties lower sum cost, then lexicographically smaller sorted selected IDs'

def restore(frame,base=None):
    need(type(frame) is dict);mode=frame.get('mode')
    if mode=='FULL':
        keys(frame,'mode','version','target_sha256','roles')
        prior={}
    elif mode=='DELTA':
        keys(frame,'mode','version','base_version','base_sha256','target_sha256','roles')
        need(type(frame['base_version']) is int and 1<=frame['base_version']<=16);hex64(frame['base_sha256'])
        need(base is not None and frame['base_version']==base['version'] and frame['base_sha256']==base['target_sha256'] and frame['version']>base['version'])
        prior=base['roles']
    else:raise ValueError('UNSUPPORTED_MODE')
    need(type(frame['version']) is int and 1<=frame['version']<=16);hex64(frame['target_sha256'])
    keys(frame['roles'],*ROLES)
    result={}
    for k,v in frame['roles'].items():
        if mode=='FULL':
            keys(v,'ref','text');check_ref(v['ref']);need(v['ref']==ref(v['text']));result[k]=v['text']
        elif v.get('kind')=='REUSE':
            keys(v,'kind','ref');check_ref(v['ref']);need(k in prior and v['ref']==ref(prior[k]));result[k]=prior[k]
        elif v.get('kind')=='CHANGED':
            keys(v,'kind','ref','text');check_ref(v['ref']);need(v['ref']==ref(v['text']));result[k]=v['text']
        else:raise ValueError('UNSUPPORTED_DELTA')
    return {'version':frame['version'],'target_sha256':frame['target_sha256'],'roles':result}

def validated_state(selected):
    keys(selected['roles'],*ROLES)
    s={k:parse(text.encode()) for k,text in selected['roles'].items()}
    need(all(c(s[k]).decode()==t for k,t in selected['roles'].items()))
    p,e,d=s['policy'],s['evidence'],s['decision']
    keys(p,'optimize','rules','forbidden','max_actions');keys(e,'tasks');keys(d,'phase','budget','done','blocked')
    need(p['optimize']==OBJECTIVE and p['rules']==RULES and p['forbidden']==['13'])
    need(type(p['max_actions']) is int and 1<=p['max_actions']<=16)
    need(type(d['phase']) is int and d['phase']==selected['version'] and type(d['budget']) is int and 0<=d['budget']<=1000)
    tasks=e['tasks'];need(type(tasks) is list and len(tasks)==16)
    names=set()
    for t in tasks:
        keys(t,'id','label','cost','value','requires','conflicts')
        need(type(t['id']) is str and re.fullmatch('[0-9]{2}',t['id']) is not None and t['id'] not in names)
        names.add(t['id']);need(type(t['label']) is str and 0<len(t['label'])<=256)
        need(type(t['cost']) is int and 0<=t['cost']<=1000 and type(t['value']) is int and 0<=t['value']<=1000)
    need({'04','05','13'}.issubset(names))
    def ids(v):
        need(type(v) is list and all(type(x) is str and x in names for x in v) and len(set(v))==len(v));return set(v)
    for t in tasks:
        need(t['id'] not in ids(t['requires']) and t['id'] not in ids(t['conflicts']))
    need(not(ids(d['done'])&ids(d['blocked'])))
    # Exact supported oracle implementation pinned, not arbitrary user-supplied code.
    need(h((HERE/'oracle.py').read_bytes())=='94ea8e86ea7c80cb3e99522473e8586e383cf6648cf2eb194ab3fc5299c95913')
    return s

def run(frame_file):
    raw=frame_file.read_bytes();need(h(raw)=='36b9a2bf999170af537a8977a3ca055d68a3bb7591cd9fa1b6623adbdff8dfd0')
    f=parse(raw);need(f['schema']=='DF-P171-PROSPECTIVE-CONTINUATION/1' and len(f['full'])==len(f['delta'])==4)
    need(h((HERE/'oracle.py').read_bytes())=='94ea8e86ea7c80cb3e99522473e8586e383cf6648cf2eb194ab3fc5299c95913')
    from oracle import solve
    rows={};states={}
    for lane in ('full','delta'):
        base=None;out=[];restored=[]
        for frame in f[lane]:
            base=restore(frame,base);state=validated_state(base);restored.append(state)
            answer=solve(state);out.append(answer)
        rows[lane]=out;states[lane]=restored
    need(states['full']==states['delta'] and rows['full']==rows['delta'])
    return rows
if __name__=='__main__':print(json.dumps(run(HERE/'model_frames.json'),sort_keys=True,separators=(',',':')))
