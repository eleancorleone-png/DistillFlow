"""Use existing fake transport only, never paid dispatch."""
import json,pathlib,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from test_preflight import Mock,fixture
from pair_runner import run,h,ledger_mod
from grade import grade
def need(x):
    if not x:raise AssertionError('DF173_ASSERTION')
def main():
    with tempfile.TemporaryDirectory(prefix='df173-') as d:
        p=pathlib.Path(d)
        for name,transport in [('success',Mock()),('wrong',Mock(bad=1)),('unknown',Mock(fail=2))]:
            run(p/name,fixture,transport,cap_units=20*ledger_mod.U,occurrence=h(name.encode()))
        cap=20*ledger_mod.U
        g=grade(p/'success',h(b'success'),cap);b=grade(p/'wrong',h(b'wrong'),cap);u=grade(p/'unknown',h(b'unknown'),cap)
        need(g['both_quality_pass'] and g['attempts']==8 and all(v['known_estimate_units']==4*(900*4+100*200+100*800) for v in g['lanes'].values()))
        need(not b['both_quality_pass'] and b['attempts']==8 and b['lanes']['BASELINE']['phases'][0]['status']=='FAIL')
        need(not u['both_quality_pass'] and u['attempts']==2 and u['unknown']==1 and u['pending_obligation_units']==216268800)
        try:grade(p/'success',h(b'success'),cap-1)
        except ValueError:pass
        else:raise AssertionError('PINNED_CAP_MISMATCH_NOT_DENIED')
        extra=p/'success/09-request.json';extra.write_bytes(b'{}')
        try:grade(p/'success',h(b'success'),cap)
        except ValueError:pass
        else:raise AssertionError('EXTRA_TRANSCRIPT_NOT_DENIED')
        extra.unlink()
        target=p/'success/01-response.json';target.write_bytes(target.read_bytes()+b' ')
        try:grade(p/'success',h(b'success'),cap)
        except ValueError:pass
        else:raise AssertionError('TAMPER_NOT_DENIED')
        print('DF173_RESULT '+json.dumps({'scope':'OFFLINE_MOCK_ONLY','eight_mock_quality_pass':True,'invalid_answer_grade_fail':True,'unknown_quality_not_pass':True,'tampered_receipt_denied':True,'expected_cap_pin_denied':True,'extra_transcript_denied':True,'raw_model_answers_disclosed':False,'actual_model_calls':0},sort_keys=True),flush=True)
    print('DF173_CLEANUP_PASS',flush=True)
if __name__=='__main__':main()
