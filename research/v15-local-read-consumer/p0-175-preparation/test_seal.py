import os,pathlib,sys,tempfile
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
from pair_runner import run,h,ledger_mod
from test_preflight import Mock,fixture
from grade import grade
from seal_seq import assemble,seal,open_sealed,extract,profile
def need(x):
    if not x:raise AssertionError('DF175_MOCK_HOLD')
def main():
    with tempfile.TemporaryDirectory(prefix='df175-') as d:
        p=pathlib.Path(d);occurrence=h(b'mock-seal')
        run(p/'writer',fixture,Mock(),cap_units=20*ledger_mod.U,occurrence=occurrence)
        raw=assemble(p/'writer');k=os.urandom(32);trigger='a'*40;pin=h(fixture);run_id='123'
        cipher=seal(raw,k,trigger,pin,run_id);need(open_sealed(cipher,k,trigger,pin,run_id)==raw)
        for bad,t,r in [(cipher[:-1]+bytes([cipher[-1]^1]),trigger,run_id),(cipher,'b'*40,run_id),(cipher,trigger,'124')]:
            try:open_sealed(bad,k,t,pin,r)
            except Exception:pass
            else:raise AssertionError('AUTH_FAILURE_EXPECTED')
        extract(open_sealed(cipher,k,trigger,pin,run_id),p/'reader')
        g=grade(p/'reader',occurrence,20*ledger_mod.U);need(g['both_quality_pass'] and g['attempts']==8)
        print('DF175_MOCK_SEALED_AUDIT_PASS 8 mock responses, exact transferred bytes, wrong AAD/tamper denied; local crypto '+profile()['cryptography'])
if __name__=='__main__':main()
