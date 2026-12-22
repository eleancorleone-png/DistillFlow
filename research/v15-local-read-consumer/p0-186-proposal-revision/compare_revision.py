"""Compare independently pinned local proposal receipts, no decision authority."""
import copy,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from calculate_plan import c,h,parse,need,hex64
from solve_selected import validated_state
OLD_CALL='dot-native-calculation-1'
NEW_CALL='dot-native-calculation-p186-1'
def keys(x,*k):need(type(x) is dict and set(x)==set(k))
def check(state_raw,receipt_raw,*,state_pin,receipt_pin,call_id):
    for pin in (state_pin,receipt_pin):hex64(pin)
    need(h(state_raw)==state_pin and h(receipt_raw)==receipt_pin)
    s=parse(state_raw,65536);r=parse(receipt_raw,65536);need(c(s)==state_raw and c(r)==receipt_raw)
    keys(s,'decision','evidence','policy')
    s=validated_state({'version':s['decision']['phase'],'roles':{k:c(v).decode() for k,v in s.items()}})
    keys(r,'scope','state_sha256','model_request_sha256','result_sha256','result','provider_calls','launches')
    need(r['scope']=='LOCAL_SYNTHETIC_FIXED_STATE_ONLY' and r['state_sha256']==state_pin and type(r['provider_calls']) is int and r['provider_calls']==0 and type(r['launches']) is int and r['launches']==1)
    p=r['result']
    keys(p,'status','method','scope','state_sha256','selected','cost','value','enumerated_subsets','feasible_subsets','execution_authorized')
    need(p['status']=='COMPUTED_PROPOSAL_ONLY' and p['method']=='DF-FINITE-PLAN-P179/1' and p['scope']=='FIXED_SYNTHETIC_TYPED_SCHEMA_ONLY' and p['state_sha256']==state_pin and p['execution_authorized'] is False)
    req=c({'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':call_id,'type':'function','function':{'name':'calculate_plan','arguments':c({'state_sha256':state_pin}).decode()}}]}})
    envelope=c(dict(role='tool',tool_call_id=call_id,content=c(p).decode()))
    need(h(req)==r['model_request_sha256'] and h(envelope)==r['result_sha256'])
    ids=p['selected'];need(type(ids) is list and all(type(i) is str for i in ids) and ids==sorted(set(ids)))
    t={x['id']:x for x in s['evidence']['tasks']};d=s['decision'];policy=s['policy'];selected=set(ids);done=set(d['done'])
    need(selected.issubset(t) and not selected&(done|set(d['blocked'])|set(policy['forbidden'])))
    need(len(selected)<=policy['max_actions'] and len(selected&{'04','05'})==1)
    need(all(set(t[k]['requires']).issubset(selected|done) and not set(t[k]['conflicts'])&selected for k in selected))
    need(type(p['cost']) is int and type(p['value']) is int and p['cost']==sum(t[k]['cost'] for k in selected)<=d['budget'] and p['value']==sum(t[k]['value'] for k in selected))
    need(type(p['enumerated_subsets']) is int and p['enumerated_subsets']==65536 and type(p['feasible_subsets']) is int and 0<p['feasible_subsets']<=65536)
    return s,p

def compare(old_state,old_receipt,new_state,new_receipt,*,old_state_pin,old_receipt_pin,new_state_pin,new_receipt_pin):
    a,x=check(old_state,old_receipt,state_pin=old_state_pin,receipt_pin=old_receipt_pin,call_id=OLD_CALL)
    b,y=check(new_state,new_receipt,state_pin=new_state_pin,receipt_pin=new_receipt_pin,call_id=NEW_CALL)
    need(old_state_pin!=new_state_pin)
    expected=copy.deepcopy(a);expected['decision']['phase']=2;expected['decision']['budget']=23
    need(a['decision']['phase']==1 and a['decision']['budget']==26 and b==expected)
    return c(dict(status='VERSIONED_PROPOSAL_COMPARISON_ONLY',old_state_sha256=old_state_pin,new_state_sha256=new_state_pin,
                  changed_fact={'budget_before':26,'budget_after':23,'phase_before':1,'phase_after':2},
                  added_ids=sorted(set(y['selected'])-set(x['selected'])),removed_ids=sorted(set(x['selected'])-set(y['selected'])),
                  cost_change=y['cost']-x['cost'],value_change=y['value']-x['value'],execution_authorized=False))
