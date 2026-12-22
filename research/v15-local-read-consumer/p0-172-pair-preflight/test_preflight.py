"""Deterministic transport doubles only. No provider module imported."""
import json, pathlib,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from pair_runner import run,parse,c,h,ledger_mod
from oracle import solve
def need(x):
    if not x:raise AssertionError('DF172_ASSERTION')
fixture=(HERE/'model_frames.json').read_bytes()
answers=[{k:v for k,v in solve(x).items() if k in ('selected','cost','value')} for x in json.loads((HERE/'oracle_input.json').read_text())]
class Mock:
    def __init__(self,fail=None,bad=None):self.calls=[];self.fail=fail;self.bad=bad
    def __call__(self,payload):
        q=parse(payload);self.calls.append(q)
        n=len(self.calls)
        if n==self.fail:raise TimeoutError('synthetic unknown')
        # Each phase is two calls. Dummy oracle responses are only for state-machine tests.
        stage=(n+1)//2
        answer='not json' if n==self.bad else c(answers[stage-1]).decode()
        return c(dict(model='deepseek-flash',system_fingerprint='mock-only',choices=[dict(finish_reason='stop',message=dict(role='assistant',content=answer))],
            usage=dict(prompt_tokens=1000,prompt_cache_hit_tokens=900,prompt_cache_miss_tokens=100,completion_tokens=100,total_tokens=1100)))
def main():
    with tempfile.TemporaryDirectory(prefix='df172-') as d:
        p=pathlib.Path(d);mock=Mock();r=run(p/'complete',fixture,mock,cap_units=20*ledger_mod.U,occurrence=h(b'mock-complete'))
        audit=ledger_mod.audit(p/'complete/ledger')
        need(r['terminal']=='COMPLETE_ALL_EIGHT_UNGRADED' and len(mock.calls)==8 and len(r['observations'])==8 and audit['complete']==8)
        order=[('BASELINE' if i in (0,3,4,7) else 'TREATMENT') for i in range(8)]
        histories={k:[] for k in set(order)}
        for q,lane in zip(mock.calls,order):
            m=q['messages'];stage=len(histories[lane])+1
            need(len(m)==2*stage and m[0]['role']=='system' and [u['role'] for u in m[1:]]==['user','assistant']*(stage-1)+['user'])
            if stage>1:need(m[:-2]==histories[lane][-1])
            histories[lane].append(m)
            frame=parse(m[-1]['content'].encode())
            need(frame['mode']==('FULL' if lane=='BASELINE' or stage==1 else 'DELTA'))
            need('tools' not in q)
        failed=Mock(fail=2);r2=run(p/'unknown',fixture,failed,cap_units=20*ledger_mod.U,occurrence=h(b'mock-unknown'))
        a2=ledger_mod.audit(p/'unknown/ledger')
        need(r2['terminal']=='UNKNOWN_STOP_NO_RETRY' and len(failed.calls)==2 and a2['unknown_or_pending']==1 and a2['complete']==1)
        capped=Mock();r4=run(p/'cap',fixture,capped,cap_units=ledger_mod.U,occurrence=h(b'mock-cap'))
        need(r4['terminal']=='HOLD_PRE_ADMISSION_NO_DISPATCH' and not capped.calls and ledger_mod.audit(p/'cap/ledger')['attempts']==0)
        bad=Mock(bad=1);r3=run(p/'bad_answer',fixture,bad,cap_units=20*ledger_mod.U,occurrence=h(b'mock-bad-answer'))
        need(r3['terminal']=='COMPLETE_ALL_EIGHT_UNGRADED' and len(bad.calls)==8)
        need(any(x.get('content')=='not json' for x in bad.calls[3]['messages']))
        # Grade after completion, never provide answer feedback within histories.
        first=parse((p/'bad_answer/01-response.json').read_bytes())['choices'][0]['message']['content']
        try:parse(first.encode())
        except ValueError:pass
        else:raise AssertionError('INVALID_ANSWER_NOT_IDENTIFIED')
        result=dict(scope='OFFLINE_MOCK_ONLY',mock_success_calls=8,independent_histories=True,known_complete=audit['complete'],
                    unknown_calls_before_stop=2,unknown_journal_count=a2['unknown_or_pending'],pre_admission_cap_stop_no_dispatch=True,bad_answer_retained_no_feedback=True,
                    no_network_provider_import=True,actual_model_calls=0,actual_billed_cny=None,
                    historical_conservative_max_all_eight_cny=8*ledger_mod.RESERVE/ledger_mod.U)
        print('DF172_RESULT '+json.dumps(result,sort_keys=True),flush=True)
    print('DF172_CLEANUP_PASS',flush=True)
if __name__=='__main__':main()
