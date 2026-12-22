"""Synthetic host invokes deterministic calculator, not a real model call."""
import pathlib,sys,json,copy
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from calculate_plan import invoke,TOOL,c,h,parse,need
EXPECTED=[(24,61,['00','01','02','03','05','12']),(19,53,['02','05','07','12']),(23,53,['04','07','09','12','15']),(22,62,['02','05','07','09','10','11'])]
def refuse(f):
    try:f()
    except (ValueError,TypeError,KeyError,RecursionError):return
    raise AssertionError('EXPECTED_DENIAL')
def main():
    raw=(HERE/'oracle_input.json').read_bytes();need(h(raw)=='c4e53cf8a8627224d25a9722a1d9e3d4462d2f71efac494f77da544f775cd51f')
    states=parse(raw,65536);need(len(states)==len(EXPECTED)==4);sizes=[]
    for state,want in zip(states,EXPECTED):
        state_raw=c(state);pin=h(state_raw);q=c({'state_sha256':pin})
        out=invoke(q,trusted_state_raw=state_raw,expected_state_sha256=pin);r=parse(out,4096)
        need((r['cost'],r['value'],r['selected'])==want and r['status']=='COMPUTED_PROPOSAL_ONLY' and r['execution_authorized'] is False)
        sizes.append({'request_bytes':len(q),'response_bytes':len(out),'selected_host_state_bytes':len(state_raw)})
    state=states[0];raw=c(state);pin=h(raw)
    refuse(lambda:invoke(c({'state_sha256':'0'*64}),trusted_state_raw=raw,expected_state_sha256=pin))
    refuse(lambda:invoke(c({'state_sha256':pin,'path':'anything'}),trusted_state_raw=raw,expected_state_sha256=pin))
    refuse(lambda:invoke(('{"state_sha256":"'+pin+'","state_sha256":"'+pin+'"}').encode(),trusted_state_raw=raw,expected_state_sha256=pin))
    refuse(lambda:invoke(c({'state_sha256':pin}),trusted_state_raw=raw,expected_state_sha256='1'*64))
    changed=copy.deepcopy(state);changed['policy']['optimize']='minimize cost';bad=c(changed);refuse(lambda:invoke(c({'state_sha256':h(bad)}),trusted_state_raw=bad,expected_state_sha256=h(bad)))
    changed=copy.deepcopy(state);changed['decision']['phase']=True;bad=c(changed);refuse(lambda:invoke(c({'state_sha256':h(bad)}),trusted_state_raw=bad,expected_state_sha256=h(bad)))
    changed=copy.deepcopy(state);changed['decision']['budget']=0;empty=c(changed)
    result=parse(invoke(c({'state_sha256':h(empty)}),trusted_state_raw=empty,expected_state_sha256=h(empty)),4096)
    need(result['status']=='HOLD_NO_FEASIBLE_IN_DEFINED_SPACE' and result['execution_authorized'] is False)
    need(TOOL['function']['parameters']['additionalProperties'] is False)
    print('DF183_RESULT '+json.dumps({'scope':'LOCAL_SYNTHETIC_FIXED_STATE_ONLY','four_exact_proposals':True,'negative_controls':6,'finite_no_feasible_hold':True,'actual_model_calls':0,'sizes':sizes,'model_tool_descriptor_fixed':True,'no_execution_authority':True},sort_keys=True),flush=True)
if __name__=='__main__':main()
