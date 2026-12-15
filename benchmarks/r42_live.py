"""R42 public one-shot observation on Windows. Not qualified independence."""
import argparse
from contextlib import closing
from dataclasses import asdict
from hashlib import sha256
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from secrets import token_hex
import sys

p=argparse.ArgumentParser()
p.add_argument("mode", choices=("relay","run"))
p.add_argument("scratch", type=Path)
p.add_argument("port", type=int)
p.add_argument("upstream", type=int)
p.add_argument("--product", type=Path, required=True)
p.add_argument("--artifact", required=True)
a=p.parse_args()
sys.path.insert(0,str(a.product))
from distillflow._ollama import wire

def save(name, raw):
    with (a.scratch/name).open("xb") as f:
        f.write(raw)

def digest(raw):
    return sha256(raw).hexdigest()

MODEL="qwen3:4b"
SOURCE=b"def shipping_fee(weight):\n    if weight < 4:\n        return 7\n    return 11\n"
TASK='Evaluate the two calls shipping_fee(4) and shipping_fee(3) using the source above. Subtract the second result from the first. Output one short JSON object only with a single field named difference and an integer value. Do not quote or repeat the task, the source, or the calls.'
EXPECTED={"difference":4}

if a.mode == "relay":
    event=token_hex(16)
    class Relay(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(45)
        def do_GET(self):
            self.forward()
        def do_POST(self):
            self.forward()
        def forward(self):
            if (self.command,self.path) not in (("GET","/api/tags"),("POST","/api/show"),("POST","/api/generate")):
                return self.send_error(404)
            try:
                n=int(self.headers.get("Content-Length","0"))
            except ValueError:
                return self.send_error(400)
            if not 0<=n<=65536:
                return self.send_error(400)
            raw=self.rfile.read(n)
            if len(raw)!=n:
                return self.send_error(400)
            live=self.path=="/api/generate"
            if live:
                try:
                    pin=json.loads((a.scratch/"approved.json").read_bytes())
                    prompt=json.loads(raw)["prompt"]
                    assert pin["event"]==event and pin["request_sha256"]==digest(raw)
                    assert pin["request_bytes"]==len(raw)
                    assert json.loads(raw)["model"]==MODEL
                    assert prompt.endswith("\n\nObservation event (metadata; ignore in answer): "+event)
                    save("request.raw.json",raw) # exclusive occurrence before forwarding
                except (AssertionError,TypeError,ValueError,KeyError,OSError):
                    return self.send_error(403)
            elif self.path=="/api/show" and raw!=wire({"model":MODEL}):
                return self.send_error(403)
            try:
                with closing(HTTPConnection("127.0.0.1",a.upstream,timeout=42)) as conn:
                    conn.request(self.command,self.path,body=raw if self.command=="POST" else None,
                                 headers={"Content-Type":"application/json"})
                    response=conn.getresponse()
                    status=response.status
                    body=response.read(2097153)
            except (TimeoutError,OSError):
                return self.send_error(502)
            if len(body)>2097152:
                return self.send_error(502)
            if live:
                save("provider.raw.json",body)
                if status==200:
                    save("capture.json",wire(dict(profile="Q01-LOCAL-RECEIVER/1",event=event,
                         attempt_id=pin["attempt_id"],request_sha256=digest(raw),request_bytes=len(raw),
                         result_sha256=digest(body))))
            self.send_response(status)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    with HTTPServer(("127.0.0.1",a.port),Relay) as srv:
        save("receiver.json",wire(dict(event=event,port=a.port,upstream=a.upstream)))
        srv.serve_forever()
else:
    from distillflow import FilePersonal, LocalEntry, LocalVersion, LocalInference, manifest_sha256
    from distillflow.cross_turn import LocalTurnAuthority
    from distillflow.turn_reuse import Scope
    from distillflow.r42_local_q01 import prepare, dispatch, reconcile, campaign_identity, binding_sha256
    receiver=json.loads((a.scratch/"receiver.json").read_bytes())
    if receiver["port"]!=a.port or receiver["upstream"]!=a.upstream:
        raise ValueError("receiver endpoint")
    path=a.scratch/"shipping.py"
    save(path.name,SOURCE)
    save("oracle.json",wire(dict(task=TASK,expected=EXPECTED,source_sha256=digest(SOURCE))))
    files=FilePersonal.initialize(a.scratch/"files.p30db",principal_id="benchmark",project_id="shipping")
    pending=files.approve_new(path,sha256=digest(SOURCE),length=len(SOURCE))
    save("delivery-task.txt",pending.task.encode("ascii"))
    entries=(LocalEntry(path.name,LocalVersion.from_delivery(files.deliver(pending))),)
    manifest=manifest_sha256(files.installation,entries)
    campaign=a.scratch/"local-inference.sqlite3"
    provider=LocalInference.initialize(campaign,installation=files.installation)
    authority=LocalTurnAuthority()
    scope=Scope(files.installation.project,"r42-shipping","ollama:"+MODEL,"run-"+token_hex(8))
    authority.set_current(scope,manifest,read=(path.name,),public_send=(path.name,))
    q=prepare(provider,authority=authority,scope=scope,files=files,entries=entries,manifest=manifest,
          selection=((path.name,0,len(SOURCE)),),task=TASK,model=MODEL,artifact_sha256=a.artifact,
          port=a.port,event=receiver["event"],campaign_path=campaign,campaign_file_id_sha256=campaign_identity(campaign),num_predict=256)
    save("approved.json",wire(asdict(q.binding)))
    got=dispatch(provider,q,authority=authority,scope=scope,campaign_path=campaign,
                 expected_request_sha256=q.binding.request_sha256)
    save("dispatch.json",wire(got))
    try:
        observed=(a.scratch/"capture.json").read_bytes()
    except FileNotFoundError:
        observed=b""
    facts=reconcile(provider,q.binding,authority=authority,scope=scope,campaign_path=campaign,
                    capture=observed,observed_body=(a.scratch/"request.raw.json").read_bytes(),
                    observed_result=(a.scratch/"provider.raw.json").read_bytes(),capture_sha256=digest(observed),expected_binding_sha256=binding_sha256(q.binding))
    try:
        answer=json.loads(got["response"])
        passed=(type(answer) is dict and set(answer)=={"difference"} and
                type(answer["difference"]) is int and answer==EXPECTED)
    except (TypeError,ValueError):
        passed=False
    save("result.json",wire(dict(evidence=facts,quality_pass=passed,answer=got["response"])))
    authority.revoke()
    denied=reconcile(provider,q.binding,authority=authority,scope=scope,campaign_path=campaign,
                    capture=observed,observed_body=(a.scratch/"request.raw.json").read_bytes(),
                    observed_result=(a.scratch/"provider.raw.json").read_bytes(),capture_sha256=digest(observed),
                    expected_binding_sha256=binding_sha256(q.binding))
    save("revoked.json",wire(denied))
