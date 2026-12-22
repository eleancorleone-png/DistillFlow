"""One mock writer, one sealed artifact, one recovered reader, both summaries."""
import json,os,pathlib,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from pair_runner import run,h,ledger_mod
from test_preflight import Mock,fixture
from seal_seq import assemble,seal,open_sealed,extract
from combined_summary import combine
def need(x):
    if not x:raise AssertionError('DF180_HOLD')
def main():
    with tempfile.TemporaryDirectory(prefix='df180-') as d:
        p=pathlib.Path(d);occ=h(b'combined-mock')
        mock=Mock(bad=1);run(p/'writer',fixture,mock,cap_units=20*ledger_mod.U,occurrence=occ)
        key=os.urandom(32);trigger='b'*40;run_id='123';pin=h(fixture)
        encrypted=seal(assemble(p/'writer'),key,trigger,pin,run_id)
        extract(open_sealed(encrypted,key,trigger,pin,run_id),p/'reader')
        result=combine(p/'reader',occ,20*ledger_mod.U)
        need(len(mock.calls)==8 and not result['grade']['both_quality_pass'] and result['grade']['attempts']==8)
        need(result['diagnostics']['phases'][0]['reason']=='INVALID_STRICT_JSON')
        need(result['authority_changed'] is False and result['raw_answers_disclosed'] is False)
        print('DF180_RESULT '+json.dumps({'scope':'OFFLINE_MOCK_ONLY','encrypted_artifacts':1,'reader_recoveries':1,'combined_grade_and_labels':True,'grade_consistent':True,'authority_changed':False,'actual_model_calls':0,'actual_variable_changes':0},sort_keys=True),flush=True)
    print('DF180_CLEANUP_PASS')
if __name__=='__main__':main()
