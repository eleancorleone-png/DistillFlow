"""Approved one-off synthetic comparison; no automatic retry or resume."""
import hashlib,json,os,pathlib,stat,sys,time
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from admission import gate
def need(x):
    if not x:raise ValueError('HOLD_ENTRY')
def main():
    need(os.name=='posix' and os.geteuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    need(sys.argv[1:]==['approved-once'])
    event_path=pathlib.Path(os.environ['GITHUB_EVENT_PATH'])
    with os.fdopen(os.open(event_path,os.O_RDONLY|os.O_NOFOLLOW),'rb') as f:
        st=os.fstat(f.fileno());need(stat.S_ISREG(st.st_mode) and 0<st.st_size<=2*1024*1024)
        raw=f.read(2*1024*1024+1);need(len(raw)==st.st_size)
    occurrence=gate(os.environ,HERE.parents[1],json.loads(raw))
    # Only after exact source and independently approved trigger checks.
    key=os.environ.pop('DEEPSEEK_API_KEY')
    from provider import Transport
    from pair_runner import run,c,put,ledger_mod
    dest=pathlib.Path(os.environ['RUNNER_TEMP'])/'df-seq-output'
    transport=Transport(key,time.monotonic_ns()+15*60*10**9)
    del key
    result=run(dest,(HERE/'model_frames.json').read_bytes(),transport,cap_units=20*ledger_mod.U,occurrence=occurrence)
    audit=ledger_mod.audit(dest/'ledger')
    report=dict(schema='DF-P175-PAID-PAIR-REPORT/1',scope='SYNTHETIC_DECISION_PROXY_ONLY',trigger=os.environ['GITHUB_SHA'],occurrence=occurrence,
                result=result,ledger=audit,actual_billed_cny=None,quality='UNGRADED_WRITER')
    put(dest/'report.json',c(report))
    print('DF175_WRITER_TERMINAL '+result['terminal'],flush=True)
if __name__=='__main__':
    try:main()
    except BaseException:
        print('DF175_STOP_NO_RETRY',file=sys.stderr,flush=True);sys.exit(2)
