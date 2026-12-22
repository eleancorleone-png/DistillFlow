"""Local fake fixtures, no provider."""
import pathlib,sys,json,tempfile
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from diagnose import classify,diagnose
from oracle import solve
from pair_runner import run,h,c,ledger_mod
from test_preflight import Mock,fixture
def need(x):
    if not x:raise AssertionError('DF177_HOLD')
def main():
    state=json.loads((HERE/'oracle_input.json').read_text())[0];want={k:v for k,v in solve(state).items() if k in ('selected','cost','value')}
    cases=[
      (c(want).decode(),'PASS'),('```json\n'+c(want).decode()+'```','MARKDOWN_FENCED_NOT_STRICT_JSON'),
      ('not json','INVALID_STRICT_JSON'),('[]','NOT_OBJECT'),('{}','FIELD_SET_MISMATCH'),
      (json.dumps(dict(want,cost=True)),'FIELD_TYPE_MISMATCH'),
      (json.dumps(dict(want,selected=['00','00'])),'DUPLICATE_ID'),
      (json.dumps(dict(want,selected=list(reversed(want['selected'])))),'ORDER_MISMATCH'),
      (json.dumps(dict(want,selected=['99'])),'UNKNOWN_ID'),
      (json.dumps(dict(want,selected=['13'])),'BLOCKED_DONE_OR_FORBIDDEN'),
      (json.dumps(dict(want,selected=['05'])),'PREREQUISITE_MISSING'),
      (json.dumps(dict(want,selected=['00','01','02','03','04','05'])),'CONFLICT'),
      (json.dumps(dict(want,selected=['00'])),'ROUTE_CARDINALITY'),
      (json.dumps(dict(want,selected=['00','01','02','03','05','07','08','09','10'])),'BUDGET_EXCEEDED'),
      (json.dumps(dict(want,cost=want['cost']+1)),'REPORTED_TOTAL_MISMATCH'),
    ]
    tasks={x['id']:x for x in state['evidence']['tasks']};picked=['00','01','02','03','05']
    cases.append((json.dumps(dict(selected=picked,cost=sum(tasks[k]['cost'] for k in picked),value=sum(tasks[k]['value'] for k in picked))),'SUBOPTIMAL_VALUE'))
    for text,label in cases:need(classify(text,state,want)==label)
    with tempfile.TemporaryDirectory(prefix='df177-') as d:
        p=pathlib.Path(d);run(p/'mock',fixture,Mock(bad=1),cap_units=20*ledger_mod.U,occurrence=h(b'p177-mock'))
        result=diagnose(p/'mock',h(b'p177-mock'),20*ledger_mod.U)
        need(result['phases'][0]['reason']=='INVALID_STRICT_JSON' and all(x['reason']=='PASS' for x in result['phases'][1:]))
        print('DF177_RESULT '+json.dumps({'scope':'OFFLINE_MOCK_ONLY','classification_cases':len(cases),'mock_audit_phases':8,'original_quality_unchanged':True,'raw_answers_disclosed':False,'actual_p175_failure_reason':'UNKNOWN_NOT_REEXAMINED','actual_model_calls':0},sort_keys=True),flush=True)
    print('DF177_CLEANUP_PASS',flush=True)
if __name__=='__main__':main()
