
import json, sqlite3, sys, tempfile, types
from pathlib import Path

if len(sys.argv) != 3:
    raise SystemExit("usage: python -I -B test_verifier_error_no_retry.py BASELINE PATCHED")
old=Path(sys.argv[1]).read_text(encoding='utf-8')
new=Path(sys.argv[2]).read_text(encoding='utf-8')
def make(name,src):
    m=types.ModuleType(name)
    sys.modules[name]=m
    exec(compile(src,name,'exec'),m.__dict__)
    return m

from hashlib import sha256
def pin(x):return sha256(x.encode()).digest()
def prepare(m,path,key,allow=True):
    q=m.CurrentQuery(pin(key),pin('ticket'),pin('attempt'),pin('gen'),
                     m.TrustedCut(pin('scope'),pin('epoch'),17,pin('anchor')))
    m.prepare_current(path,q)
    body=(b'DFW7FCR1'+bytes([allow])+bytes(7)+q.ticket+q.attempt+q.generation+
            q.cut.scope+q.challenge+q.cut.epoch+q.cut.ordinal.to_bytes(8,'big')+(10).to_bytes(8,'big')+bytes(8))
    assert len(body)==232
    return q,body
def fail(*_):raise OSError('not exported')
with tempfile.TemporaryDirectory() as d:
    root=Path(d)
    m=make('old',old)
    old_path=root/'old.db'
    m.provision_empty(old_path,'current')
    q,b=prepare(m,old_path,'old')
    path=old_path
    try: m.finish_current(path,q,q.cut,b,bytes(64),fail)
    except OSError: pass
    else: raise AssertionError('expected baseline exception')
    assert m.observe_current(path,q.challenge)==('PREPARED',None)
    m=make('new',new)
    path=root/'new.db'
    m.provision_empty(path,'current')
    q,b=prepare(m,path,'new')
    assert m.finish_current(path,q,q.cut,b,bytes(64),fail)=='HOLD_UNVERIFIED'
    assert m.observe_current(path,q.challenge)==('HOLD_UNVERIFIED',None)
    recalled=[]
    try: m.finish_current(path,q,q.cut,b,bytes(64),lambda *_:recalled.append(1) or 6)
    except m.Hold as e: assert str(e)=='NOT_PREPARED_NO_RETRY'
    else: raise AssertionError('reused')
    assert not recalled
    for i,allow,verdict,outcome in ((1,True,6,'OBSERVED_ALLOWED_NOT_A_GRANT'),(2,False,5,'OBSERVED_SIGNED_DENIAL'),(3,True,True,'HOLD_UNVERIFIED')):
        q,b=prepare(m,path,f'existing{i}',allow)
        assert m.finish_current(path,q,q.cut,b,bytes(64),lambda *_:verdict)==outcome
        assert m.observe_current(path,q.challenge)==(outcome,sha256(b+bytes(64)).digest())
    print(json.dumps({'baseline_PREPARED_reproduced':True,'verifier_error_terminal':True,'old_challenge_callback_not_reinvoked':True,'unchanged_prior_outcomes':3,'sqlite':sqlite3.sqlite_version,'journal_mode':'delete','real_authority_granted':False}))
