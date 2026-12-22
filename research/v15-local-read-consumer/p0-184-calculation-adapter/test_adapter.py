"""Only simulated provider messages. No actual model calls."""
import copy,json,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from tool_adapter import SelectedCalculation,c,h,parse,need
EXPECTED=[(24,61,['00','01','02','03','05','12']),(19,53,['02','05','07','12']),(23,53,['04','07','09','12','15']),(22,62,['02','05','07','09','10','11'])]
def response(pin):
    return {'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':'synthetic-call-1','type':'function','function':{'name':'calculate_plan','arguments':c({'state_sha256':pin}).decode()}}]}}
def refuse(f):
    try:f()
    except (ValueError,TypeError,KeyError,RecursionError):return
    raise AssertionError('EXPECTED_DENIAL')
def main():
    raw=(HERE/'oracle_input.json').read_bytes();need(h(raw)=='c4e53cf8a8627224d25a9722a1d9e3d4462d2f71efac494f77da544f775cd51f')
    states=parse(raw,65536);need(len(states)==4);sizes=[]
    for st,want in zip(states,EXPECTED):
        b=c(st);pin=h(b);gate=SelectedCalculation(state_raw=b,state_sha256=pin);q=c(response(pin))
        result=gate.handle(q);r=parse(result,4096);out=parse(r['content'].encode(),4096)
        need(r['role']=='tool' and r['tool_call_id']=='synthetic-call-1' and (out['cost'],out['value'],out['selected'])==want and out['status']=='COMPUTED_PROPOSAL_ONLY' and out['execution_authorized'] is False)
        refuse(lambda:gate.handle(q));sizes.append({'tool_call_bytes':len(q),'tool_result_bytes':len(result)})
    b=c(states[0]);pin=h(b)
    def denied(x):refuse(lambda:SelectedCalculation(state_raw=b,state_sha256=pin).handle(c(x)))
    x=response(pin);x['message']['tool_calls'][0]['function']['name']='unknown';denied(x)
    x=response(pin);x['message']['tool_calls'].append(x['message']['tool_calls'][0]);denied(x)
    x=response(pin);x['message']['tool_calls'][0]['function']['arguments']=c({'state_sha256':'0'*64}).decode();denied(x)
    x=response(pin);x['message']['tool_calls'][0]['function']['arguments']=c({'state_sha256':pin,'path':'unused'}).decode();denied(x)
    x=response(pin);x['message']['tool_calls'][0]['function']['arguments']='{"state_sha256":"'+pin+'","state_sha256":"'+pin+'"}';denied(x)
    x=response(pin);x['message']['tool_calls'][0]['id']='invalid id';denied(x)
    x=response(pin);x['finish_reason']='stop';denied(x)
    x=response(pin);x['message']['content']='unexpected prose';denied(x)
    gate=SelectedCalculation(state_raw=b,state_sha256=pin);x=response(pin);x['message']['tool_calls'][0]['function']['name']='unknown';refuse(lambda:gate.handle(c(x)))
    need(parse(gate.handle(c(response(pin))),4096)['role']=='tool')
    empty=copy.deepcopy(states[0]);empty['decision']['budget']=0;eb=c(empty);ep=h(eb)
    out=parse(SelectedCalculation(state_raw=eb,state_sha256=ep).handle(c(response(ep))),4096)
    need(parse(out['content'].encode(),4096)['status']=='HOLD_NO_FEASIBLE_IN_DEFINED_SPACE')
    print('DF184_RESULT '+json.dumps({'scope':'LOCAL_SYNTHETIC_MODEL_SHAPE_ONLY','actual_model_calls':0,'four_exact_tool_results':True,'replay_refusals':4,'invalid_pre_admission_does_not_consume_slot':True,'other_negative_controls':8,'finite_hold':True,'no_execution_authority':True,'sizes':sizes},sort_keys=True),flush=True)
if __name__=='__main__':main()
