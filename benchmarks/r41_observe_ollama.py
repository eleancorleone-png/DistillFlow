import argparse
from contextlib import closing
from hashlib import sha256
from http.client import HTTPConnection
from http.server import HTTPServer, BaseHTTPRequestHandler
import json
from pathlib import Path
import sys
from time import perf_counter_ns

p = argparse.ArgumentParser()
p.add_argument("mode", choices=("relay","run"))
p.add_argument("scratch", type=Path)
p.add_argument("port", type=int)
p.add_argument("upstream", type=int)
p.add_argument("--product", type=Path)
p.add_argument("--artifact")
a = p.parse_args()

def record(name, obj):
    with (a.scratch / name).open("x", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")

if a.mode == "relay":
    class Relay(BaseHTTPRequestHandler):
        def do_GET(self):
            self.forward()

        def do_POST(self):
            self.forward()

        def forward(self):
            if self.path not in ("/api/tags","/api/show","/api/generate"):
                return self.send_error(404)
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 <= n <= 65536 or self.command != ("GET" if self.path == "/api/tags" else "POST"):
                return self.send_error(400)
            data = self.rfile.read(n)
            if len(data) != n:
                return self.send_error(400)
            live = self.path == "/api/generate"
            if live:
                pin = (a.scratch / "approved.json")
                if not pin.is_file() or json.loads(pin.read_text())["body_sha256"] != sha256(data).hexdigest():
                    return self.send_error(403)
                record("received.json", dict(scope="R41 synthetic inventory task only",
                       body_bytes=n, body_sha256=sha256(data).hexdigest(),
                       exact_utf8_body=data.decode("utf-8")))
            start = perf_counter_ns()
            with closing(HTTPConnection("127.0.0.1",a.upstream,timeout=210)) as conn:
                conn.request(self.command,self.path,body=data if self.command=="POST" else None,
                             headers={"Content-Type":"application/json"})
                response=conn.getresponse()
                raw=response.read(2097153)
                if len(raw)>2097152:
                    return self.send_error(502)
                if live:
                    record("upstream.json",dict(http_status=response.status,
                           response_sha256=sha256(raw).hexdigest(),body_bytes=len(raw),
                           raw_response=raw.decode("utf-8"),wall_ns=perf_counter_ns()-start))
                self.send_response(response.status)
                self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
    HTTPServer(("127.0.0.1",a.port),Relay).serve_forever()
else:
    sys.path.insert(0,str(a.product))
    from benchmarks.r33 import benchmark_case,grade
    from distillflow import LocalInference
    with benchmark_case(scratch=a.scratch) as (view,pin,pair):
        selected = pair["arms"]["optimized"]["selection"]
        sdk = LocalInference.initialize(a.scratch/"local-inference.sqlite3",installation=pin)
        approval = sdk.approve_new(view,task=pair["task"],selection=selected,model="qwen3:4b",
                 artifact_sha256=a.artifact,port=a.port,num_ctx=4096,num_predict=160,
                 timeout=200,fixture=False,json_output=True)
        logical=[]
        for label,offset,length,*rest in selected:
            got=view.read(label,offset=offset,length=length,previous=rest[0] if rest else False)
            logical.append(dict(label=label,offset=offset,length=length,source_sha256=got["snapshot"]["sha256"],
                                slice_sha256=got["sha256"]))
        record("approved.json",dict(attempt_id=approval.attempt_id,
               body_sha256=sha256(approval.payload).hexdigest(),
               body_bytes=len(approval.payload),selection=logical,namespace="R41-OLLAMA-SYNTHETIC-LOCAL",
               qualification=False,physical_io=None,whole_task_charge=None))
        got = sdk.generate(approval)
        record("result.json",dict(receipt=got["receipt"],quality_pass=grade(got["response"]),
             readonly_exact=sdk.reconcile(approval.attempt_id,receipt=got["receipt"])==got["receipt"]))

