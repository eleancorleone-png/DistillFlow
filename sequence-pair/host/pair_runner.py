"""Bounded paired sequential state machine, transport supplied by trusted caller.

This module has no network code, key access, provider entry, retry or resume.
Offline preflight only in P172. No quality feedback during the trial.
"""
import hashlib,json,os,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
PIN='e8f49aed164d210eeaa4d2000b133bc8502d37d8d10a56096e8e434557e9350a'
if hashlib.sha256((HERE/'rolling_ledger.py').read_bytes()).hexdigest()!=PIN:
    raise RuntimeError('LEDGER_PIN_MISMATCH')
import rolling_ledger as ledger_mod
FIXTURE_PIN='36b9a2bf999170af537a8977a3ca055d68a3bb7591cd9fa1b6623adbdff8dfd0'
MAX_RESPONSE=2*1024*1024
MODEL='deepseek-flash'
def h(b):return hashlib.sha256(b).hexdigest()
def c(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def need(x):
    if not x:raise ValueError('PAIR_HOLD')
def parse(b):
    need(type(b) is bytes and 0<len(b)<=MAX_RESPONSE)
    def pairs(rows):
        x={}
        for k,v in rows:need(k not in x);x[k]=v
        return x
    def constant(_):raise ValueError('NONFINITE')
    return json.loads(b.decode('utf-8','strict'),object_pairs_hook=pairs,parse_constant=constant)
def put(path,b):
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:
        need(f.write(b)==len(b));f.flush();os.fsync(f.fileno())
def run(dest,raw_fixture,transport,*,cap_units,occurrence):
    need(h((HERE/'rolling_ledger.py').read_bytes())==PIN and h(raw_fixture)==FIXTURE_PIN)
    f=parse(raw_fixture)
    need(f['schema']=='DF-P171-PROSPECTIVE-CONTINUATION/1' and len(f['full'])==len(f['delta'])==4)
    need(type(cap_units) is int and cap_units<=20*ledger_mod.U)
    dest=pathlib.Path(dest);dest.mkdir(mode=0o700)
    l=ledger_mod.Ledger.create(dest/'ledger',cap_units,occurrence)
    history={k:[{'role':'system','content':f['system']}] for k in ('BASELINE','TREATMENT')}
    observations=[];terminal='COMPLETE_ALL_EIGHT_UNGRADED'
    try:
        for stage in range(1,5):
            order=('BASELINE','TREATMENT') if stage%2 else ('TREATMENT','BASELINE')
            for lane in order:
                frame=f['full' if lane=='BASELINE' else 'delta'][stage-1]
                history[lane].append(dict(role='user',content=c(frame).decode()))
                payload=c(dict(model=MODEL,thinking={'type':'disabled'},temperature=0,top_p=1,max_tokens=8192,stream=False,messages=history[lane]))
                try:
                    ident=l.admit(lane,stage,h(payload))
                except BaseException:
                    try:pending=bool(l._pending())
                    except BaseException:pending=True
                    return {'terminal':'UNKNOWN_JOURNAL_STOP' if pending else 'HOLD_PRE_ADMISSION_NO_DISPATCH','observations':observations}

                try:
                    put(dest/f'{ident:02d}-request.json',payload)
                    response=transport(payload)
                    need(type(response) is bytes and 0<len(response)<=MAX_RESPONSE)
                    put(dest/f'{ident:02d}-response.json',response)
                    r=parse(response);choices=r['choices']
                    need(type(choices) is list and len(choices)==1 and type(choices[0]) is dict)
                    choice=choices[0];finish=choice['finish_reason'];message=choice['message']
                    need(type(message) is dict and message.get('role')=='assistant' and type(message.get('content')) is str and not message.get('tool_calls'))
                    need(finish in ('stop','length'))
                    u=r['usage'];need(type(u) is dict)
                    usage={k:u[k] for k in ledger_mod.USAGE}
                    estimate=l.complete(ident,{'model':r['model'],'fingerprint':r['system_fingerprint'],'response_sha':h(response),'usage':usage},disposition='METERED_TRUNCATED' if finish=='length' else 'USABLE')
                except BaseException:
                    try:
                        if l._pending() and not l.stopped:l.unknown(ident)
                    except BaseException:
                        pass  # preserve durable pending journal; no replay
                    terminal='UNKNOWN_STOP_NO_RETRY'
                    return {'terminal':terminal,'observations':observations}
                observations.append(dict(lane=lane,stage=stage,request_sha256=h(payload),response_sha256=h(response),usage=usage,estimate_units=estimate,finish=finish))
                if finish=='length':
                    terminal='KNOWN_TRUNCATION_STOP_NO_RETRY'
                    return {'terminal':terminal,'observations':observations}
                history[lane].append({'role':'assistant','content':message['content']})
        return {'terminal':terminal,'observations':observations}
    finally:
        l.close()
