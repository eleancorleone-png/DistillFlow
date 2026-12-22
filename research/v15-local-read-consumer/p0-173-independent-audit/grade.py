"""Independent local read-only transcript/ledger grader, synthetic fixture only.

No transport, no secrets, no raw answer output. This validates internal
consistency of a supplied audit, not independent provider authentication.
"""
import hashlib,json,os,pathlib,re,sqlite3,stat,sys
from contextlib import closing
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
def h(b):return hashlib.sha256(b).hexdigest()
def need(x):
    if not x:raise ValueError('HOLD_AUDIT')
def c(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def parse(b):
    need(type(b) is bytes and 0<len(b)<=2*1024*1024)
    def pairs(rows):
        x={}
        for k,v in rows:need(k not in x);x[k]=v
        return x
    def reject(_):raise ValueError('NONFINITE')
    return json.loads(b.decode('utf-8',errors='strict'),object_pairs_hook=pairs,parse_constant=reject)
PINS={'oracle.py':'94ea8e86ea7c80cb3e99522473e8586e383cf6648cf2eb194ab3fc5299c95913',
      'oracle_input.json':'c4e53cf8a8627224d25a9722a1d9e3d4462d2f71efac494f77da544f775cd51f',
      'model_frames.json':'36b9a2bf999170af537a8977a3ca055d68a3bb7591cd9fa1b6623adbdff8dfd0'}
RATES={'prompt_cache_hit_tokens':4,'prompt_cache_miss_tokens':200,'completion_tokens':800}
USAGE=set(RATES)|{'prompt_tokens','total_tokens'}
SCHEDULE=[(lane,n) for n in range(1,5) for lane in (('BASELINE','TREATMENT') if n%2 else ('TREATMENT','BASELINE'))]
def bounded(path):
    with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        before=os.fstat(f.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_uid==os.geteuid() and 0<before.st_size<=2*1024*1024)
        data=f.read(2*1024*1024+1)
        need(len(data)==before.st_size==os.fstat(f.fileno()).st_size)
        return data

def grade(root,expected_occurrence,expected_cap):
    need(type(expected_occurrence) is str and re.fullmatch('[0-9a-f]{64}',expected_occurrence) is not None)
    need(type(expected_cap) is int and 0<expected_cap<=20*100000000)
    for n,pin in PINS.items():need(h((HERE/n).read_bytes())==pin)
    from oracle import solve
    f=parse((HERE/'model_frames.json').read_bytes());states=parse((HERE/'oracle_input.json').read_bytes())
    answers=[{k:v for k,v in solve(s).items() if k in ('selected','cost','value')} for s in states]
    histories={l:[dict(role='system',content=f['system'])] for l in ('BASELINE','TREATMENT')}
    result={l:{'phases':[],'known_estimate_units':0,'usage':{k:0 for k in USAGE}} for l in histories}
    db=(pathlib.Path(root)/'ledger/ledger.sqlite').absolute().as_uri()+'?mode=ro'
    with closing(sqlite3.connect(db,uri=True)) as d:
        d.execute('BEGIN')
        schema=set(d.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_autoindex_%'"))
        need(schema=={('table','config'),('table','attempts'),('table','receipts'),('trigger','attempt_immutable'),('trigger','attempt_no_delete'),('trigger','receipt_immutable'),('trigger','receipt_no_delete')})
        config=d.execute('SELECT occurrence,cap FROM config').fetchall();need(config==[(expected_occurrence,expected_cap)])
        receipt_ids={i for (i,) in d.execute('SELECT id FROM receipts')}
        rows=d.execute('SELECT a.id,a.lane,a.stage,a.request_sha,a.reserve,r.status,r.usage,r.estimate,r.model,r.fingerprint,r.response_sha,r.disposition FROM attempts a LEFT JOIN receipts r ON r.id=a.id ORDER BY a.id').fetchall()
    need(len(rows)<=8 and receipt_ids.issubset({r[0] for r in rows}))
    expected_names={f'{i:02d}-{kind}.json' for i in range(1,len(rows)+1) for kind in ('request','response')}
    need(all(p.name in expected_names for p in pathlib.Path(root).iterdir() if re.fullmatch(r'[0-9]+-(request|response)\.json',p.name)))
    fingerprints=set();unknown=0;pending_obligation=0
    spent=0;lane_spent={k:0 for k in histories}
    for i,row in enumerate(rows,1):
        ident,lane,n,request_sha,reserve,status,usage_raw,estimate,model,fp,response_sha,disposition=row
        need(ident==i and (lane,n)==SCHEDULE[i-1] and reserve==216268800)
        need(spent+reserve<=expected_cap and lane_spent[lane]+reserve<=expected_cap//2)
        frame=f['full' if lane=='BASELINE' else 'delta'][n-1]
        histories[lane].append(dict(role='user',content=c(frame).decode()))
        expected=c(dict(model='deepseek-flash',thinking={'type':'disabled'},temperature=0,top_p=1,max_tokens=8192,stream=False,messages=histories[lane]))
        need(h(expected)==request_sha)
        req=pathlib.Path(root)/f'{i:02d}-request.json'
        if status!='COMPLETE':
            need(i==len(rows) and status in (None,'UNKNOWN'))
            need((ident in receipt_ids)==(status=='UNKNOWN') and all(v is None for v in (usage_raw,estimate,model,fp,response_sha,disposition)))
            if req.exists():need(bounded(req)==expected)
            spent+=reserve;lane_spent[lane]+=reserve
            unknown+=1;pending_obligation+=reserve
            result[lane]['phases'].append(dict(phase=n,status='UNKNOWN'))
            break
        need(ident in receipt_ids and bounded(req)==expected and model=='deepseek-flash' and type(fp) is str and bool(fp));fingerprints.add(fp);need(len(fingerprints)==1)
        raw=bounded(pathlib.Path(root)/f'{i:02d}-response.json');need(h(raw)==response_sha)
        r=parse(raw);need(r['model']==model and r['system_fingerprint']==fp)
        u=parse(usage_raw.encode());need(set(u)==USAGE and all(type(v) is int and v>=0 for v in u.values()))
        need(all(r['usage'][k]==v and type(r['usage'][k]) is int for k,v in u.items()) and u['prompt_tokens']==u['prompt_cache_hit_tokens']+u['prompt_cache_miss_tokens'] and u['total_tokens']==u['prompt_tokens']+u['completion_tokens'])
        need(u['prompt_tokens']<=1048576 and u['completion_tokens']<=8192 and sum(u[k]*v for k,v in RATES.items())==estimate and estimate<=reserve)
        output=r['choices'];need(type(output) is list and len(output)==1);choice=output[0];msg=choice['message'];text=msg['content']
        need(msg['role']=='assistant' and type(text) is str and not msg.get('tool_calls'))
        if disposition=='METERED_TRUNCATED':
            need(choice['finish_reason']=='length' and u['completion_tokens']==8192 and i==len(rows));status='TRUNCATED'
        else:
            need(disposition=='USABLE' and choice['finish_reason']=='stop')
            try:
                a=parse(text.encode());want=answers[n-1]
                valid=type(a) is dict and set(a)==set(want) and type(a['cost']) is int and type(a['value']) is int and type(a['selected']) is list and all(type(x) is str for x in a['selected'])
                status='PASS' if valid and a==want else 'FAIL'
            except (ValueError,TypeError,KeyError,RecursionError):status='FAIL'
        for k,v in u.items():result[lane]['usage'][k]+=v
        result[lane]['known_estimate_units']+=estimate
        spent+=estimate;lane_spent[lane]+=estimate
        result[lane]['phases'].append(dict(phase=n,status=status,request_sha256=request_sha,response_sha256=response_sha))
        histories[lane].append(dict(role='assistant',content=text))
    need(spent<=expected_cap and all(v<=expected_cap//2 for v in lane_spent.values()))
    quality=all(len(v['phases'])==4 and all(p['status']=='PASS' for p in v['phases']) for v in result.values())
    return dict(schema='DF-P173-AUDIT-GRADE/1',scope='INTERNAL_SYNTHETIC_AUDIT_CONSISTENCY_ONLY',lanes=result,
                attempts=len(rows),unknown=unknown,pending_obligation_units=pending_obligation,conservative_total_obligation_units=spent,cap_units=expected_cap,
                both_quality_pass=quality,actual_billed_cny=None,provider_independently_authenticated=False,
                causal_effect_proven=False,raw_answers_disclosed=False)
if __name__=='__main__':
    print(json.dumps(grade(pathlib.Path(sys.argv[1]),sys.argv[2],int(sys.argv[3])),sort_keys=True,separators=(',',':')))
