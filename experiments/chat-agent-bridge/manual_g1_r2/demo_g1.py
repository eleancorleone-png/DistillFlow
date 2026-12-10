"""Emit a synthetic, scripted CLI transcript. This is NOT a Chat transcript."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import os
import platform
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from test_bridge import GUARD, BRIDGE

def demo():
    with TemporaryDirectory() as work:
        calls=[]
        def call(*args, body=None):
            p=subprocess.run([sys.executable,"-I","-B","-c",GUARD,BRIDGE,*args],cwd=work,
                             capture_output=True,input=body,timeout=8)
            assert p.returncode==0 and p.stderr.decode().strip()=="MONITOR []",(p.stdout,p.stderr)
            r=json.loads(p.stdout)
            calls.append({"cli_args":list(args),"stdin_proposal":None if body is None else json.loads(body),
                          "exit":p.returncode,"output":r,"python_audit_observed_events":json.loads(p.stderr.decode()[8:])})
            return r
        s=call("init")
        q=dict(schema_version=1,request_id="q1",run_id=s["run_id"],task_id=s["task_id"],
               actor_id=s["session_actor"],action="test.run",arguments={"fixture":"broken.json"},
               expected_state_version=s["state_version"],idempotency_key="k1")
        entry=call("relay",body=json.dumps(q).encode())
        assert entry["relay_status"]=="executed_new"
        r=entry["receipt"]
        assert r["outcome"]=="failed" and r["error"]=="sum_mismatch"
        q.update(request_id="q2",idempotency_key="k2",expected_state_version=r["state_version"],
                 arguments={"fixture":"sample.json"})
        entry=call("relay",body=json.dumps(q).encode())
        assert entry["relay_status"]=="executed_new"
        r=entry["receipt"]
        assert r["outcome"]=="succeeded"
        return {"adapter":"manual_g1","witness":"author_scripted_relay","ordinary_chat_used":False,
                "operator_copy_paste_count":0,"model_started":False,"python":platform.python_version(),
                "platform":platform.system()+" "+platform.machine(),"source_sha256":hashlib.sha256(Path(BRIDGE).read_bytes()).hexdigest(),
                "calls":calls}
if __name__=="__main__":
    print(json.dumps(demo(),sort_keys=True,indent=2))
