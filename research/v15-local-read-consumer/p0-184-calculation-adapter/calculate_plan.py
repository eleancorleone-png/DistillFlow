"""Bounded synthetic model-callable calculation: data proposal, not authority.

The trusted local host supplies the exact selected state bytes and pin.
The model may only name that state pin; it cannot supply a path or code.
"""
import hashlib,json,pathlib,re,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
PINS={'solve_selected.py':'cda5fffceab3d6b3fbc77eca6add091f38ec960d5eb67436b114eee89d39f9c4',
      'oracle.py':'94ea8e86ea7c80cb3e99522473e8586e383cf6648cf2eb194ab3fc5299c95913'}
METHOD='DF-FINITE-PLAN-P179/1'
SCOPE='FIXED_SYNTHETIC_TYPED_SCHEMA_ONLY'
TOOL={
 'type':'function',
 'function':{'name':'calculate_plan','description':'Calculate exact optimum for the currently selected supported synthetic decision state. Returns proposed IDs, cost and value; does not execute any action.',
 'parameters':{'type':'object','properties':{'state_sha256':{'type':'string','pattern':'^[0-9a-f]{64}$'}},'required':['state_sha256'],'additionalProperties':False}}
}
def need(x):
    if not x:raise ValueError('HOLD_CALCULATION')
def h(b):return hashlib.sha256(b).hexdigest()
def c(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def parse(raw,cap):
    need(type(raw) is bytes and 0<len(raw)<=cap)
    def pairs(items):
        x={}
        for k,v in items:need(k not in x);x[k]=v
        return x
    def reject(_):raise ValueError('NONFINITE')
    return json.loads(raw.decode('utf-8',errors='strict'),object_pairs_hook=pairs,parse_constant=reject)
def hex64(v):need(type(v) is str and re.fullmatch('[0-9a-f]{64}',v) is not None)
def invoke(request_raw,*,trusted_state_raw,expected_state_sha256):
    # Out-of-band local host pin, not authorization.
    need(__debug__)
    hex64(expected_state_sha256)
    need(type(trusted_state_raw) is bytes and 0<len(trusted_state_raw)<=65536 and h(trusted_state_raw)==expected_state_sha256)
    q=parse(request_raw,4096);need(type(q) is dict and set(q)=={'state_sha256'});hex64(q['state_sha256'])
    need(q['state_sha256']==expected_state_sha256)
    state=parse(trusted_state_raw,65536)
    need(type(state) is dict and set(state)=={'policy','evidence','decision'} and c(state)==trusted_state_raw)
    for n,pin in PINS.items():need(h((HERE/n).read_bytes())==pin)
    from solve_selected import validated_state
    from oracle import solve
    phase=state['decision']['phase'];need(type(phase) is int and 1<=phase<=16)
    selected={'version':phase,'roles':{k:c(v).decode() for k,v in state.items()}}
    checked=validated_state(selected)
    need(checked==state)
    try:answer=solve(checked)
    except AssertionError:
        # No feasible solution in this exact finite supported space; not a general no-solution claim.
        return c(dict(status='HOLD_NO_FEASIBLE_IN_DEFINED_SPACE',method=METHOD,scope=SCOPE,state_sha256=expected_state_sha256,execution_authorized=False))
    return c(dict(status='COMPUTED_PROPOSAL_ONLY',method=METHOD,scope=SCOPE,state_sha256=expected_state_sha256,
                  selected=answer['selected'],cost=answer['cost'],value=answer['value'],
                  enumerated_subsets=answer['enumerated_subsets'],feasible_subsets=answer['feasible_subsets'],
                  execution_authorized=False))
