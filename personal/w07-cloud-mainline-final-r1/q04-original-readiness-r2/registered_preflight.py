"""DF W07 Q04 registered-selector manifest intake. Read-only, never authorizes."""
import hashlib
import json
from pathlib import Path
import re
import sys

BASE='50a2f1608144106efb3581e48c516edb1deacebe'
PATH='personal/w07-cloud-q01-q04-r1/q04-commissioning-intake-r1/commissioning.py'
BLOB='34322ef836942ed2bf67b8a90d93a1eddbe6c4b4'
H1='DF-Q04-PERSONAL-READONLY-IMPORT-R1'
SCHEMA='DF-Q04-ORIGINAL-REGISTERED-METADATA-R2'
A=('R1.current_registration','R2.K_and_W_role_roster')
K=('R3.protected_parent_and_source_lease','R4.private_receipt_sink_and_observer_reply')
LIMIT=24000

def sha(b): return hashlib.sha256(b).hexdigest()
def pack(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')
def pin(x): return type(x) is str and re.fullmatch('[0-9a-f]{64}',x) is not None and x!='0'*64

def exact(x,keys): return type(x) is dict and set(x)==set(keys)

def need(ok, why='HOLD_INVALID_METADATA'):
    if not ok: raise ValueError(why)

def pairs(x):
    d=dict(x)
    need(len(d)==len(x))
    return d

def original(repo):
    data=(repo/PATH).read_bytes()
    need(hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()==BLOB,'HOLD_FROZEN_INTAKE_CHANGED')
    m={'__name__':'q04_frozen_metadata_intake'}
    exec(compile(data,PATH,'exec'),m)
    return m

def result(why,matched=0):
    return dict(schema=SCHEMA,decision='HOLD',reason=why,metadata_lanes_matched=matched,
                live_checks_verified=0,original_host='not_run',current_roles_verified=0,
                raw_original_read=False,consume=False,dispatch=False,retry=False,
                role_launch=False,ports_bound=0,personal_acceptance=False,formal_acceptance=False)

def check(raw,pins,repo):
    try:
        need(type(raw) is bytes and len(raw)<=LIMIT)
        p=json.loads(raw.decode('ascii'),object_pairs_hook=pairs)
        need(exact(p,('schema','authority','custody')) and p['schema']==SCHEMA)
        a,c=p['authority'],p['custody']
        need(exact(a,('origin','selector_ref','prior','binding','checks')),'HOLD_AUTHORITY_SELECTOR_UNBOUND')
        need(exact(c,('origin','parent_ref','private_sink_ref','binding','checks')),'HOLD_CUSTODY_SELECTOR_UNBOUND')
        need(a['origin']=='original_current_registry_metadata_claim' and
             c['origin']=='original_current_protected_custody_metadata_claim','HOLD_SOURCE_CLASS_NOT_ORIGINAL')
        need(all(map(pin,(a['selector_ref'],c['parent_ref'],c['private_sink_ref']))) and
             len({a['selector_ref'],c['parent_ref'],c['private_sink_ref']})==3,'HOLD_SPLIT_SELECTORS_REQUIRED')
        need(a['binding']==c['binding'],'HOLD_CROSS_ATTEMPT_BINDING')
        need(exact(a['checks'],A),'HOLD_AUTHORITY_METADATA_UNBOUND')
        need(exact(c['checks'],K),'HOLD_CUSTODY_METADATA_UNBOUND')
        need(a['checks'][A[0]]['refs']['registration']==a['selector_ref'],'HOLD_REGISTRY_SELECTOR_MISMATCH')
        need(c['checks'][K[0]]['refs']['protected_parent']==c['parent_ref'] and
             c['checks'][K[1]]['refs']['private_sink']==c['private_sink_ref'],'HOLD_CUSTODY_SELECTOR_MISMATCH')
        need(exact(a['prior'],('state','readback_ref')) and pin(a['prior']['readback_ref']) and
             a['prior']['readback_ref']==a['checks'][A[0]]['refs']['prior_outcome_readback'])
        need(a['prior']['state'] in ('UNKNOWN','TERMINAL_REFERENCE_ONLY','NO_PRIOR_EFFECT_REFERENCE_ONLY'))
        need(len(pins)==2 and all(map(pin,pins)) and pins[0]!=pins[1] and
             [sha(pack(a)),sha(pack(c))]==list(pins),'HOLD_DETACHED_METADATA_PINS_UNBOUND')
        m=original(repo)
        joined=pack(dict(version=H1,scope=m['SCOPE'],binding=a['binding'],checks={**a['checks'],**c['checks']}))
        # Internal digest reuses the frozen shape parser; it is not external evidence.
        old=m['inspect'](joined,sha(joined))
        need(old['reason']=='HOLD_REFERENCES_ONLY_NOT_AUTHENTICATED','HOLD_FROZEN_INTAKE_SHAPE')
        if a['prior']['state']=='UNKNOWN':
            return result('HOLD_PRIOR_UNKNOWN_AUTHORITATIVE_READBACK_ONLY',2)
        return result('HOLD_REGISTERED_METADATA_ONLY_LIVE_ORIGINAL_UNVERIFIED',2)
    except ValueError as e:
        why=str(e)
        return result(why if re.fullmatch('HOLD_[A-Z_]+',why) else 'HOLD_INVALID_METADATA')
    except (KeyError,TypeError,RecursionError,OSError,OverflowError):
        return result('HOLD_INPUT_OR_FROZEN_INTAKE_UNAVAILABLE')

def contract():
    return dict(schema=SCHEMA,baseline=BASE,old_intake={'path':PATH,'git_blob':BLOB},
        exact_input='STDIN single JSON packet {schema,authority,custody}; lowercase detached SHA256 of each independently supplied canonical envelope',
        sources={'authority':'original_current_registry_metadata_claim','custody':'original_current_protected_custody_metadata_claim'},
        first_window=['explicit Owner authorization for read-only original metadata','already authenticated current exact registered selector (no discovery)','same-scope registry roles and current authorization/revocation','separately protected parent effective rights + private original sink metadata'],
        absence='HOLD; no guessed alias, no stale attempt, no replay, no host connection implied',
        not_first_window=['create or enable identity','change ACL or registry','allocate new lease or consume','read any sample','seal or upload raw evidence','launch W or Candidate'],
        fresh_attempt_only=['protected raw source identity and at-use receipts','authenticated current W lease','durable raw original and independent reply readback'],
        limit='split/detached digests prove structure and exact packet binding only, not original trust or freshness')

def selftest(repo):
    import copy
    m=original(repo)
    def h(x): return sha(x.encode())
    b={k:h(k) for k in m['BIND']}
    sel={g:dict(binding_sha256=sha(pack(b)),status='claimed_current',refs={k:h(g+'#'+k) for k in f.split()})
         for (g,_),f in zip(m['GATES'],m['PROOFS'])}
    a=dict(origin='original_current_registry_metadata_claim',selector_ref=sel[A[0]]['refs']['registration'],
          prior=dict(state='TERMINAL_REFERENCE_ONLY',readback_ref=sel[A[0]]['refs']['prior_outcome_readback']),
          binding=b,checks={g:sel[g] for g in A})
    c=dict(origin='original_current_protected_custody_metadata_claim',parent_ref=sel[K[0]]['refs']['protected_parent'],
          private_sink_ref=sel[K[1]]['refs']['private_sink'],binding=copy.deepcopy(b),checks={g:sel[g] for g in K})
    packet=dict(schema=SCHEMA,authority=a,custody=c)
    def verify(x,why,pins=None):
        if pins is None: pins=[sha(pack(x['authority'])),sha(pack(x['custody']))]
        ans=check(pack(x),pins,repo)
        if ans['reason']!=why or ans['decision']!='HOLD' or ans['dispatch'] or ans['consume']:
            raise RuntimeError('preflight negative control failed')
    verify(packet,'HOLD_REGISTERED_METADATA_ONLY_LIVE_ORIGINAL_UNVERIFIED')
    verify(packet,'HOLD_DETACHED_METADATA_PINS_UNBOUND',[])
    x=copy.deepcopy(packet);x['custody']['binding']['attempt_ref']=h('other')
    verify(x,'HOLD_CROSS_ATTEMPT_BINDING')
    x=copy.deepcopy(packet);x['authority']['origin']='hosted_fixture'
    verify(x,'HOLD_SOURCE_CLASS_NOT_ORIGINAL')
    x=copy.deepcopy(packet);x['authority']['prior']['state']='UNKNOWN'
    verify(x,'HOLD_PRIOR_UNKNOWN_AUTHORITATIVE_READBACK_ONLY')
    x=copy.deepcopy(packet);x['custody']['private_sink_ref']=a['selector_ref']
    verify(x,'HOLD_SPLIT_SELECTORS_REQUIRED')
    x=copy.deepcopy(packet);x['custody']['checks'].pop(K[0])
    verify(x,'HOLD_CUSTODY_METADATA_UNBOUND')
    print('Q04_REGISTERED_PREFLIGHT tests=7 synthetic_only=1 live_checks=0 ports_bound=0')

if __name__=='__main__':
    root=Path(__file__).resolve().parents[3]
    if sys.argv[1:]==['--contract']:
        print(pack(contract()).decode('ascii'))
    elif sys.argv[1:]==['--selftest']:
        selftest(root)
    else:
        print(pack(check(sys.stdin.buffer.read(LIMIT+1),sys.argv[1:],root)).decode('ascii'))
        raise SystemExit(79)
