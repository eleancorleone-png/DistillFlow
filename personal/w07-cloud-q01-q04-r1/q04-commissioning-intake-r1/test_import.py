"""python3 -I -B test_import.py [exact K/W JSON path, exact disabled JSON path]"""
from pathlib import Path
import json
import runpy
import sys
import subprocess
from copy import deepcopy
from types import SimpleNamespace

src=Path(__file__).resolve().with_name('commissioning.py')
m=SimpleNamespace(**runpy.run_path(str(src)))
b={name:m.sha(name.encode()) for name in m.BIND}
checks={gate:dict(binding_sha256=m.sha(m.encode(b)),status='claimed_current',
                  refs={k:m.sha(k.encode()) for k in names.split()})
        for (gate,_),names in zip(m.GATES,m.PROOFS)}
p=dict(version=m.VERSION,scope=m.SCOPE,binding=b,checks=checks)
raw=m.encode(p)
cases={}
def check(label,packet,reason='INVALID_METADATA',expected='same'):
    body=packet if type(packet) is bytes else m.encode(packet)
    detached=m.sha(body) if expected=='same' else expected
    out=m.inspect(body,detached)
    if (out['reason']!=reason or out['decision']!='HOLD' or out['live_checks_verified']!=0
            or out['matched_gate_count']!=(4 if reason=='HOLD_REFERENCES_ONLY_NOT_AUTHENTICATED' else 0)
            or any(out[k] is not False for k in ('authorized','retry','role_launch','dispatch','acceptance','formal_acceptance'))):
        raise RuntimeError(label,out['reason'])
    cases[label]=reason

check('all_claimed',raw,'HOLD_REFERENCES_ONLY_NOT_AUTHENTICATED')
check('absent_pin',raw,'HOLD_NO_EXACT_DETACHED_PIN',None)
check('different_pin',raw,'HOLD_NO_EXACT_DETACHED_PIN',m.sha(b'drift'))
check('legacy_mutated',dict(schema='q04_commissioning_pending_r1',enabled=True),'HOLD_CHANGED_ORIGINAL')
check('extra_selector',dict(p,selector='proposed name'))
check('wrong_profile',dict(p,scope='q04 cloud'))
check('duplicate_key',b'{"version":"other",'+raw[1:])
check('oversize',raw+b' '*m.LIMIT)
check('wrong_structure',b'[]')
for k in m.BIND:
    check('alias_'+k,dict(p,binding=dict(b,**{k:'Q04.Reader.01'})))
    check('unjoined_'+k,dict(p,binding=dict(b,**{k:m.sha(b'other')})))
for gate,why in m.GATES:
    q=deepcopy(p)
    del q['checks'][gate]
    check('missing_'+gate,q,why)
    for key in checks[gate]['refs']:
        q=deepcopy(p)
        del q['checks'][gate]['refs'][key]
        check('missing_proof_'+key,q)
    for field,value in [('status','revoked'),('status','unknown'),('binding_sha256',m.sha(b'old'))]:
        q=deepcopy(p)
        q['checks'][gate][field]=value
        check('changed_'+gate+'_'+value[:8],q)
for role in ('issuer','custodian','executor'):
    q=deepcopy(p)
    q['checks'][m.GATES[1][0]]['refs']['observer']=m.sha(role.encode())
    check('collision_'+role,q)
cli=subprocess.run([sys.executable,'-I','-B',str(src),m.sha(raw)],input=raw,capture_output=True,timeout=5)
if cli.returncode!=79 or json.loads(cli.stdout)!=m.inspect(raw,m.sha(raw)):
    raise RuntimeError('CLI')
originals=0
if len(sys.argv)>1:
    if len(sys.argv)!=3:
        raise ValueError('expected exactly two frozen sources')
    for i,file in enumerate(sys.argv[1:]):
        raw=Path(file).read_bytes()
        check('pinned_'+str(i),raw,['HOLD_LIVE_REGISTRY_NOT_BOUND','HOLD_DISABLED_14_UNBOUND'][i])
        if i==1:
            data=json.loads(raw)
            if any(data[group][field] is not None for group,field in (s.split('.') for s in m.NULLS)):
                raise ValueError('legacy ref')
        originals+=1
print(json.dumps(dict(scope='read_only_offline_intake',source=m.sha(src.read_bytes()),test=m.sha(Path(__file__).read_bytes()),
                      cases=cases,case_count=len(cases),cli_exit=cli.returncode,originals=originals,
                      live_checks_verified=0,personal_acceptance=False,real_authorization=False,dispatch=False,
                      original_host='not_run'),indent=2,sort_keys=True))
