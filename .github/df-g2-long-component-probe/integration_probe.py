"""Fixed no-provider long-task integration witness; ordinary dummy source only."""
import hashlib,json,os,pathlib,subprocess,sys,tempfile
R=pathlib.Path(__file__).resolve().parent
TRACE={"phase":"SETUP","tests":[]}
sys.path.insert(0,str(R))
from adapter import Adapter,Hold
from runner import Runner
from rolling_ledger import Ledger,audit,U,RESERVE
def h(b):return hashlib.sha256(b).hexdigest()
def c(x):return json.dumps(x,sort_keys=True,separators=(",",":")).encode()
def need(x):
    if not x:raise RuntimeError("INTEGRATION_HOLD")
def main():
    need(os.getuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    with tempfile.TemporaryDirectory(prefix="df-g2-components-") as raw:
        p=pathlib.Path(raw);base=p/"baseline";treat=p/"treatment"
        for q in (base,treat):q.mkdir(mode=0o700);(q/"main.py").write_bytes(b"def value():\n    return 3\n");os.chmod(q/"main.py",0o600)
        smoke=b'import sys,tempfile,pathlib\nsys.path.insert(0,"/work")\nfrom main import value\nassert value()==7\nwith tempfile.TemporaryDirectory() as d:\n p=pathlib.Path(d)/"x"; p.write_text("dummy"); assert p.read_text()=="dummy"\n'
        runner=Runner({"main.py"},{"unit":smoke,"integration":smoke})
        a=Adapter(base,{"main.py":"replace"},runner);b=Adapter(treat,{"main.py":"replace"},runner)
        def call(x,op):return json.loads(x.batch(c([op])))[0]
        def test(x,expect):
            z=call(x,{"op":"run_tests","suite":"unit"})
            diag=z.get("diagnostic",{});safe={k:v for k,v in diag.items() if k in ("stage","exception_type","cleanup_stage","cleanup_exception_type") and (v is None or (type(v)is str and len(v)<=64 and all(ch.isalnum() or ch=="_" for ch in v)))} if type(diag)is dict else {}
            TRACE["tests"].append(dict(phase=TRACE["phase"],expected=expect,status=z.get("status"),exit_code=z.get("exit_code"),cleanup_verified=z.get("cleanup_verified"),truncated=z.get("truncated"),diagnostic=safe))
            need(z["cleanup_verified"] is True and z["status"]==expect and not z["truncated"])
            return dict(status=z["status"],cleanup=z["cleanup_verified"],elapsed_ms=z["elapsed_ms"])
        try:
            TRACE["phase"]="BASELINE_BEFORE";old=call(a,{"op":"hash","name":"main.py"})["sha256"];before=test(a,"FAIL")
            TRACE["phase"]="EDIT";text="def value():\n    return 7\n";new=call(a,{"op":"replace","name":"main.py","old_sha256":old,"text":text})
            need(new["status"]=="REPLACED" and new["sha256"]==h(text.encode()))
            TRACE["phase"]="BASELINE_AFTER";after=test(a,"PASS");TRACE["phase"]="OTHER_LANE";other=test(b,"FAIL")
            need(call(b,{"op":"hash","name":"main.py"})["sha256"]==old)
            TRACE["phase"]="STALE_EDIT"
            try:call(a,{"op":"replace","name":"main.py","old_sha256":old,"text":"def value():\n    return 9\n"})
            except Hold:stale=True
            else:raise RuntimeError("STALE_EDIT_ACCEPTED")
            need(call(a,{"op":"hash","name":"main.py"})["sha256"]==new["sha256"])
        finally:
            a.close();b.close()
        TRACE["phase"]="DUMMY_LEDGER";l=Ledger.create(p/"ledger",2*RESERVE+1000,h(b"no-provider-dummy-occurrence"))
        try:
            i=l.admit("BASELINE",1,h(b"dummy1"));l.complete(i,{"model":"deepseek-flash","fingerprint":"DUMMY","response_sha":h(b"dummyresponse"),"usage":{"prompt_tokens":1,"prompt_cache_hit_tokens":0,"prompt_cache_miss_tokens":1,"completion_tokens":1,"total_tokens":2}})
            j=l.admit("TREATMENT",1,h(b"dummy2"));l.unknown(j)
            try:l.admit("BASELINE",1,h(b"dummy3"))
            except Hold:stopped=True
            else:raise RuntimeError("UNKNOWN_NOT_TERMINAL")
            journal=audit(p/"ledger");need(journal["attempts"]==2 and journal["complete"]==1 and journal["unknown_or_pending"]==1 and journal["conservative_obligation_units"]==RESERVE+1000 and journal["actual_billed_cny"] is None)
        finally:l.close()
        result=dict(status="PASS_NO_SECRET_DUMMY_COMPONENT_INTEGRATION_ONLY",baseline_before=before,baseline_after=after,other_lane=other,stale_edit_denied=stale,unknown_budget_terminal=stopped,synthetic_budget_attempts=2,synthetic_reserve_units=journal["conservative_obligation_units"],model_calls=0,provider_calls=0,real_cost_cny=0)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
if __name__=="__main__":
    try:main()
    except Exception as exc:
        print(json.dumps(dict(status='HOLD_INTEGRATION',phase=TRACE['phase'],tests=TRACE['tests'],exception_type=type(exc).__name__),sort_keys=True,separators=(',',':')))
        sys.exit(2)
