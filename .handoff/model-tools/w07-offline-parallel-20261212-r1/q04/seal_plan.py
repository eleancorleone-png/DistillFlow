"""Q04 NC05/H1. Pipe exact R1 intent.json to stdin; emits inert R2. --test runs mutation checks."""
import hashlib, json, sys

PIN = 'c7d8f03fbb312a9ae87e79c03bcabb66a05a0a89a1bfe7951f1ae6b15431e175'
# Order: id, actor, new parent, empty slot, seals, authoritative observations, gate.
ROWS = (
    ('reconcile_original','observer',0,0,0,1,'Read original attempt only. Unknown, partial or committed: retain and stop; never reissue.'),
    ('preallocate','provisioner',1,1,0,0,'Only independently proven fresh attempt; retain exact ancestor, parent and slot handles.'),
    ('observe_empty','observer',0,0,0,1,'Read authoritative original preallocation; bind empty slot, generation, ACL and owner before sealing.'),
    ('seal','custodian',0,0,1,0,'Bind observe_empty receipt; consume separate grant. No retained write capability after seal.'),
    ('observe_sealed','observer',0,0,0,1,'Bind seal receipt; independently read same retained original and verify content and final protections.'),
)

def plan(raw):
    if hashlib.sha256(raw).hexdigest()!=PIN:
        raise ValueError('wrong_r1_bytes')
    p=json.loads(raw)
    old, end=p.pop('stages')
    p.update(schema='q04.seal.intention.r2', source_sha256=PIN, stages=[],
             all_required_bindings=['approved_original_authority','attempt','generation','scope','actor_sid',
                                    'held_object_identity_per_stage','expiry','revocation_head','distinct_unused_grant'],
             binding_evidence='unverified', stop_on_uncertainty=True)
    for name, actor, parent, slot, seals, reads, gate in ROWS:
        p['stages'].append(dict(id=name, actor=actor, grant_slot='once:'+name, grant_ref=None,
            requires_receipt_from=p['stages'][-1]['id'] if p['stages'] else 'original_attempt_record',
            current_max_effects=0, if_separately_admitted=dict(new_parent=parent,empty_slot=slot,
                seals=seals,authoritative_observations=reads),
            gate=[gate]+(old['gate'] if name=='preallocate' else end['gate'] if name in ('seal','observe_sealed') else [])))
    return p

def check(raw, candidate):
    # Compare canonical JSON bytes, not Python object equality (false == 0).
    encode=lambda x: json.dumps(x,sort_keys=True,allow_nan=False).encode()
    if encode(plan(raw))!=encode(candidate):
        raise ValueError('plan_drift')
    return 'HOLD_PLAN_ONLY'

def test(raw):
    count=0
    def reject(b,p):
        nonlocal count
        try: check(b,p)
        except ValueError: count+=1; return
        raise RuntimeError('unexpected match')
    p=plan(raw)
    if check(raw,p)!='HOLD_PLAN_ONLY' or [s['if_separately_admitted']['authoritative_observations'] for s in p['stages']]!=[1,0,1,0,1]:
        raise RuntimeError('bad control')
    reject(raw+b' ',p)
    for k in ('authority','dispatch','enabled','retry','personal_acceptance','formal_acceptance'):
        reject(raw,dict(p,**{k:True}))
    for k in p['plan_refs']:
        reject(raw,dict(p,plan_refs=dict(p['plan_refs'],**{k:'unverified'})))
    for i in range(5):
        for key,value in [('current_max_effects',False),('grant_ref','self'),('grant_slot','repeat'),('requires_receipt_from',None)]:
            q=plan(raw); q['stages'][i][key]=value; reject(raw,q)
        for k in p['stages'][i]['if_separately_admitted']:
            q=plan(raw); q['stages'][i]['if_separately_admitted'][k]+=1; reject(raw,q)
        q=plan(raw); q['stages'].pop(i); reject(raw,q)
    print(json.dumps(dict(control=1,rejections=count,status='HOLD_PLAN_ONLY',native='not_run')))

if __name__=='__main__':
    data=sys.stdin.buffer.read(2466)
    if sys.argv[1:]==['--test']: test(data)
    elif sys.argv[1:]: raise SystemExit('invalid arguments')
    else:
        output=plan(data)
        check(data,output)
        print(json.dumps(output,indent=2))
