"""R33 independent package check. Creates isolated Windows synthetic FILE inventories.
No inference: local loopback sends only to an in-process scripted HTTP fixture.
Run from clean checkout: python -I -B -S review.py
"""
import concurrent.futures as cf
import hashlib, json, os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import sys, subprocess, tempfile, threading
from decimal import Decimal
from dataclasses import asdict

def sha(b):
    return hashlib.sha256(b).hexdigest()

def emit(**kwargs):
    print(json.dumps(kwargs, ensure_ascii=True, sort_keys=True, allow_nan=False),flush=True)

def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf8')

model = "cold:1"
model_hash = sha(b"cold stub")
capabilities = ["completion"]
replies = []
seen = []
answered = []
class Web(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass
    def respond(self, obj, status=200):
        self.send_response(status)
        body = wire(obj)
        self.send_header("Content-Type", "application/json; charset=UTF-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        return body
    def do_GET(self):
        assert self.path=="/api/tags"
        self.respond({"models":[{"name":model,"model":model,"digest":model_hash,"details":{"format":"gguf"}}]})
    def do_POST(self):
        data=self.rfile.read(int(self.headers["Content-Length"]))
        if self.path=="/api/show":
            assert json.loads(data)["model"]==model
            return self.respond({"details":{"format":"gguf"},"model_info":{"test":"fixture"},"capabilities":capabilities})
        assert self.path=="/api/generate" and json.loads(data)["model"]==model
        seen.append(data)
        reply = replies.pop(0)
        if reply is None:
            self.close_connection = True
            return
        obj = dict(model=model, done=True, done_reason="stop", response='{"reply":"private-output"}',
                   prompt_eval_count=35, eval_count=11, prompt_eval_cached_count=19,
                   total_duration=998, load_duration=222, prompt_eval_duration=344, eval_duration=419)
        obj.update(reply)
        answered.append(self.respond(obj))

def control(root):
    global capabilities
    ref=sys.argv[1] if len(sys.argv)==2 else "UNCOMMITTED"
    product=Path.cwd()/ "distillflow"
    def git(*args):
        return subprocess.check_output(["git",*args])
    if ref=="UNCOMMITTED":
        modules = sorted(x.name for x in product.glob("*.py") if x.is_file())
    else:
        assert ref==git("rev-parse",ref+"^{commit}").decode().strip()
        modules=sorted(name[12:] for name in git("ls-tree","-r","--name-only",ref,"distillflow").decode().splitlines() if name.endswith(".py"))
        assert modules and all(name and Path(name).name == name for name in modules)
    pkg=root/"distillflow"
    pkg.mkdir()
    files={}
    for name in modules:
        data=(product/name).read_bytes() if ref=="UNCOMMITTED" else git("show",ref+":distillflow/"+name)
        files[name]=sha(data)
        (pkg/name).write_bytes(data)
    emit(commit=ref,package_sha256=sha(wire(files)), files=files, os=sys.getwindowsversion()[:3], py=sys.version.split()[0])
    sys.path.insert(0,str(root))
    import distillflow as df
    assert df.__file__ == str(pkg/"__init__.py")
    data=b'answer = "private-test-phrase"\n'
    def fixture(name):
        src=root/(name+".dat")
        src.write_bytes(data)
        ff=df.FilePersonal.initialize(root/(name+".p30db"),principal_id="operator",project_id=name)
        pin=ff.installation
        approval=ff.approve_new(src,sha256=sha(data),length=len(data))
        ticket=ff.deliver(approval)
        src.unlink()
        bindings=(df.LocalEntry("account.py", df.LocalVersion.from_delivery(ticket)),)
        view=df.LocalContext.open(ff,retained_installation=pin,entries=bindings,expected_manifest_sha256=df.manifest_sha256(pin,bindings))
        return pin,view
    pin,view=fixture("first")
    otherpin,other=fixture("second")
    db=root/"attempt.sqlite3"
    sdk=df.LocalInference.initialize(db,installation=pin)
    server=ThreadingHTTPServer(("127.0.0.1",0),Web)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    def approve(v=view, **overrides):
        kw=dict(task="Summarize once.",selection=(("account.py",0,len(data)),),model=model, artifact_sha256=model_hash,
                port=server.server_port,num_ctx=4096,num_predict=128,timeout=5,fixture=True)
        kw.update(overrides)
        return sdk.approve_new(v,**kw)
    def rejected(fn):
        try:
            fn()
        except (df.InferenceError,df.LocalContextError):
            return True
        return False
    try:
        assert rejected(lambda:approve(other))
        assert rejected(lambda:df.LocalInference.open(db,installation=otherpin))
        assert rejected(lambda:df.LocalInference.initialize(db,installation=pin))
        assert rejected(lambda:approve(selection=(("account.py",0,len(data)+1),)))
        emit(project_and_bounds_rejected=True)
        ticket=approve()
        replies.append({})
        start=threading.Barrier(3)
        def consume(_):
            start.wait(timeout=6)
            try: return sdk.generate(ticket)
            except df.InferenceError: return None
        with cf.ThreadPoolExecutor(max_workers=3) as pool:
            runs=list(pool.map(consume,range(3)))
        assert len(seen)==1 and seen[0]==ticket.payload
        reply,=[r for r in runs if r is not None and r["receipt"]["status"]=="COMPLETE"]
        row=reply["receipt"]
        assert row["generate_requests"] == 1 and row["semantics"]=="ollama.generate.native-template/v1"
        params=json.loads(seen[0])
        assert all(params.get(name) is False for name in ("raw","stream","think","truncate","shift"))
        assert params["keep_alive"] == 0
        assert row["synthetic"] is True and row["request_sha256"]==sha(seen[0]) and row["result_sha256"]==sha(answered[0])
        assert row["response_sha256"]==sha(reply["response"].encode("utf8"))
        assert row["usage"]==dict(input=35,output=11,cached_input=19,total=46,reasoning=None)
        assert b"private-test-phrase" in seen[0]
        assert b"private-test-phrase" not in db.read_bytes() and b"private-output" not in db.read_bytes()
        assert rejected(lambda:sdk.reconcile(ticket.attempt_id,receipt={**row,"status":"UNKNOWN"}))
        same = sdk.compare(ticket.attempt_id,ticket.attempt_id,evaluator="check",quality=(True,True))
        assert same["comparable"] is False and same["token_delta"] is None
        assert sdk.account(ticket.attempt_id)["actual_fee"] is None
        rate = df.UsdRate("fixture",model,model_hash,Decimal("6.00"),Decimal("2.00"))
        assert sdk.account(ticket.attempt_id,rate=rate)["computed"]["amount"]==Decimal("0.000232")
        def fee(authority,request_sha):
            return df.FeeEvidence(row["project_sha256"],ticket.attempt_id,request_sha,row["result_sha256"],sha(b"fixture"),authority,"USD",Decimal("0.50"))
        testfee=fee("fixture",row["request_sha256"])
        reconciled=sdk.account(ticket.attempt_id,rate=rate,fee=testfee)
        assert reconciled["billing_verified"] is False and reconciled["actual_fee"]["verified"] is False
        assert rejected(lambda:sdk.account(ticket.attempt_id,fee=fee("provider_statement",row["request_sha256"])))
        assert rejected(lambda:sdk.account(ticket.attempt_id,fee=fee("fixture",sha(b"unrelated"))))
        emit(rate="0.000232", fixture_fee="0.50", billing_verified=False, wrong_request_rejected=True, provider_label_rejected=True)
        emit(attempts=3, POST_generate_seen=len(seen), receipt=row["usage"], response_integrity=True, fixture=True)
        for i,invalid in enumerate([None,{"prompt_eval_cached_count":36},{"eval_count":True},{"done":False}]):
            lost=approve(task=f"Uncertain {i}")
            replies.append(invalid)
            try:sdk.generate(lost)
            except df.InferenceError: pass
            assert rejected(lambda:sdk.generate(lost))
            unknown=df.LocalInference.open(db, installation=pin).reconcile(lost.attempt_id)
            assert unknown["status"]=="UNKNOWN" and len(seen)==i+2
            assert unknown["generate_requests"] is None
            emit(failure=i, status=unknown["status"], generate_count=len(seen))
        blocked=approve(artifact_sha256=sha(b"another registry id"))
        refusal=sdk.generate(blocked)["receipt"]
        assert refusal["status"]=="REJECTED" and refusal["generate_requests"]==0
        assert len(seen)==5
        for capabilities in [None,"completion",{"completion":False},["completion",None]]:
            invalid_status=sdk.generate(approve())["receipt"]
            assert invalid_status["status"]=="REJECTED" and invalid_status["generate_requests"]==0
        assert len(seen)==5
        emit(rejected_before_generate=True,invalid_capability_shapes=4,accepted_meter_scope="fixture only")
        assert rejected(lambda:approve(json_output=1))
        capabilities=["completion"]
        second=approve(json_output=True)
        structured=json.loads(second.payload)
        assert structured.pop("format")=="json"
        assert wire(structured)==wire(params)
        replies.append({})
        row2=sdk.generate(second)["receipt"]
        assert row2["settings_sha256"]!=row["settings_sha256"]
        mixed=sdk.compare(ticket.attempt_id,second.attempt_id,evaluator="example",quality=(True,True))
        assert not mixed["comparable"] and mixed["token_delta"] is None and mixed["net_benefit"] is None
        assert len(seen)==6 and seen[5]==second.payload
        emit(json_request_no_answer_hint=True, changed_format_arms_not_comparable=True)
        view.close()
        assert rejected(lambda:approve())
        old=len(seen)
        child="""import json, sys
from pathlib import Path
d=json.load(sys.stdin)
sys.path.insert(0,d["dir"])
import distillflow as df
x=df.LocalInference.open(Path(d["db"]), installation=df.FileInstallation(**d["pin"]))
assert x.reconcile(d["id"],receipt=d["receipt"])==d["receipt"]
assert x.reconcile(d["hold"])["status"]=="UNKNOWN"
"""
        result=subprocess.run([sys.executable,"-I","-B","-S","-c",child],input=wire(dict(dir=str(root),db=str(db),pin=asdict(pin),id=ticket.attempt_id,receipt=row,hold=lost.attempt_id)),capture_output=True)
        assert result.returncode==0 and len(seen)==old, result.stderr
        emit(new_process=True,unknown_preserved=True,extra_requests=len(seen)-old)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
        view.close()
        other.close()

if __name__=="__main__":
    with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent,prefix="r33-cold-") as folder:
        control(Path(folder))
