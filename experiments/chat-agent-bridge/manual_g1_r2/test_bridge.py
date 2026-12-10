"""Integration tests against the public CLI. Fixture payloads are synthetic."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
BRIDGE = str(HERE / "bridge.py")
# Test harness only: auditable sandbox for this particular run, not an OS firewall.
GUARD = """import json,runpy,sys
events=[]
def hook(name,args):
    if name.startswith(('socket.','subprocess.','os.spawn','os.exec','urllib.')) or name in ('os.system','os.fork'):
        events.append(name)
        raise RuntimeError('forbidden event')
sys.addaudithook(hook)
sys.argv=sys.argv[1:]
try:
    runpy.run_path(sys.argv[0],run_name='__main__')
finally:
    print('MONITOR '+json.dumps(events),file=sys.stderr)
"""
CRASH = """import os,runpy,sys
m=runpy.run_path(sys.argv[1])
original=m['execute_action']
def powercut_after_tool(*a):
    result=original(*a)
    assert result[0]['actual']==10
    os._exit(73)
m['operate'].__globals__['execute_action']=powercut_after_tool
m['cli'](['run','q1'])
"""

class TestManual(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.cwd=self.tmp.name
        self.s=self.call("init")
        self.p={"schema_version":1,"request_id":"q1","run_id":self.s["run_id"],
                "task_id":self.s["task_id"],"actor_id":self.s["session_actor"],"action":"test.run",
                "arguments":{"fixture":"sample.json"},"expected_state_version":0,"idempotency_key":"k1"}

    def command(self,*args,body=None):
        return subprocess.run([sys.executable,"-I","-B","-c",GUARD,BRIDGE,*args],
                              cwd=self.cwd,input=body,capture_output=True,timeout=8)

    def call(self,*args,body=None,code=0):
        cp=self.command(*args,body=body)
        self.assertEqual(cp.returncode,code,(cp.stdout,cp.stderr))
        self.assertEqual(cp.stderr.decode().strip(),"MONITOR []")
        return json.loads(cp.stdout)

    def submit(self,proposal=None,code=0):
        return self.call("submit",body=json.dumps(self.p if proposal is None else proposal).encode(),code=code)

    def phases(self):
        r=self.command("audit")
        self.assertEqual((r.returncode,r.stderr.decode().strip()),(0,"MONITOR []"))
        return [json.loads(x)["phase"] for x in r.stdout.splitlines()]

    def test_success_receipt_and_second_action(self):
        self.assertEqual(self.submit()["execution_status"],"queued")
        r=self.call("run","q1")
        self.assertEqual(r["result"],{"actual":10,"expected":10})
        self.assertEqual(r["outcome"],"succeeded")
        self.assertFalse(r["model_started"])
        self.assertEqual(r["cost_status"]["external_model_api_calls"],0)
        q=dict(self.p,action="fixture.sha256",request_id="q2",idempotency_key="k2",expected_state_version=r["state_version"])
        self.submit(q)
        r2=self.call("run","q2")
        raw=b'{"checks":[2,3,5],"total":10}\n'
        self.assertEqual(r2["result"],{"sha256":hashlib.sha256(raw).hexdigest(),"size":len(raw)})
        self.assertEqual(r2["evidence_refs"],["sha256:"+hashlib.sha256(raw).hexdigest()])

    def test_real_tool_failure(self):
        self.p["arguments"]={"fixture":"broken.json"}
        self.submit()
        r=self.call("run","q1")
        self.assertEqual((r["outcome"],r["error"],r["result"]),("failed","sum_mismatch",{"actual":10,"expected":9}))

    def test_reject_malformed_duplicate_keys_bool_oversized_trailing(self):
        for raw in [b'{',b'{"x":1,"x":2}',b'[]',b' '*4097,
                    json.dumps(dict(self.p,schema_version=True)).encode(),
                    json.dumps(dict(self.p,expected_state_version=False)).encode(),
                    json.dumps(self.p).encode()+b'\n{}',json.dumps(dict(self.p,approval_ref="yes")).encode()]:
            with self.subTest(raw=raw[:12]):
                self.assertEqual(self.call("submit",body=raw,code=2)["outcome"],"rejected")
        self.assertEqual(self.phases(),[])

    def test_deny_identity_commands_and_paths(self):
        for delta in [dict(action="terminal.run"),dict(action="fs.write"),dict(actor_id="admin"),
                      dict(run_id="other"),dict(task_id="other"),dict(arguments={"fixture":"../sample.json"}),
                      dict(arguments={"fixture":"C:\\Windows\\win.ini"}),dict(arguments={"fixture":"sample.json","cmd":"anything"})]:
            self.assertEqual(self.submit(dict(self.p,**delta),2)["outcome"],"rejected")
        self.assertEqual(self.phases(),[])

    def test_duplicate_receipt_conflict_and_stale(self):
        self.assertEqual(self.submit(),self.submit())
        r=self.call("run","q1")
        self.assertEqual(r,self.submit())
        self.assertEqual(r,self.call("run","q1"))
        for changed in [dict(request_id="q2"),dict(idempotency_key="k2"),dict(action="fixture.sha256")]:
            self.assertEqual(self.submit(dict(self.p,**changed),2)["error"],"idempotency_conflict")
        self.assertEqual(self.submit(dict(self.p,request_id="q2",idempotency_key="k2"),2)["error"],"stale_state")
        self.assertEqual(self.phases(),["queued","dispatched","succeeded"])

    def test_cancel_before_dispatch(self):
        self.submit()
        r=self.call("cancel","q1")
        self.assertEqual(r["execution_status"],"cancelled_before_dispatch")
        self.assertEqual(self.call("run","q1"),r)
        self.assertEqual(self.submit(dict(self.p,request_id="q2",idempotency_key="k2",expected_state_version=r["state_version"]),2)["error"],"task_not_ready")
        self.assertEqual(self.phases(),["queued","cancelled"])

    def test_real_process_exit_after_action_and_restart(self):
        self.submit()
        cp=subprocess.run([sys.executable,"-I","-B","-c",CRASH,BRIDGE],cwd=self.cwd,capture_output=True,timeout=8)
        self.assertEqual(cp.returncode,73,cp.stderr)
        self.assertEqual(self.call("status")["state"],"dispatched")
        self.assertEqual(self.call("run","q1",code=2)["error"],"never_redispatch")
        self.assertEqual(self.call("cancel","q1",code=2)["error"],"too_late_to_cancel")
        r=self.call("recover","q1")
        self.assertEqual(r["execution_status"],"execution_unknown")
        self.assertEqual(self.call("status")["state"],"blocked_uncertain")
        self.assertEqual(self.submit(),r)
        self.assertEqual(self.call("run","q1"),r)
        self.assertEqual(self.phases(),["queued","dispatched","uncertain"])

    def test_cannot_reset_existing_state(self):
        self.submit()
        self.assertEqual(self.call("init",code=2)["error"],"already_exists")
        self.assertEqual(self.call("status")["state"],"queued")

    def test_single_outstanding_request(self):
        self.submit()
        q=dict(self.p,request_id="q2",idempotency_key="k2",expected_state_version=1)
        self.assertEqual(self.submit(q,2)["error"],"task_not_ready")

    def relay(self,p,code=0):
        return self.call("relay",body=json.dumps(p).encode(),code=code)

    def test_operator_relay_rejected_conflict_never_executes_old_queue(self):
        old=dict(self.p,arguments={"fixture":"broken.json"})
        self.submit(old)
        self.assertEqual(self.relay(self.p,2)["error"],"idempotency_conflict")
        self.assertEqual(self.call("show","q1")["execution_status"],"queued")
        self.assertEqual(self.phases(),["queued"])
        same=self.relay(old,3)
        self.assertEqual((same["relay_status"],same["stored"]["execution_status"]),("replay_not_executed","queued"))
        self.assertEqual(self.phases(),["queued"])

    def test_operator_relay_canonical_binding_and_terminal_replay(self):
        r=self.relay(self.p)
        canonical=json.dumps(self.p,sort_keys=True,separators=(",",":")).encode()
        self.assertEqual(r["request_id"],r["receipt"]["request_id"])
        self.assertEqual(r["receipt"]["proposal_sha256"],hashlib.sha256(canonical).hexdigest())
        self.assertEqual(r["relay_status"],"executed_new")
        v=self.relay(dict(reversed(list(self.p.items()))),3)
        self.assertEqual(v,{"request_id":"q1","relay_status":"replay_not_executed","stored":r["receipt"]})
        self.assertEqual(self.phases(),["queued","dispatched","succeeded"])

    def test_operator_relay_stale_and_malformed_no_fallthrough(self):
        self.assertEqual(self.relay(dict(self.p,expected_state_version=1),2)["error"],"stale_state")
        for raw in [b'{',b'{}',b'[]']:
            self.assertEqual(self.call("relay",body=raw,code=2)["outcome"],"rejected")
        self.assertEqual(self.phases(),[])

    def test_operator_relay_concurrent_identical_one_execution(self):
        from concurrent.futures import ThreadPoolExecutor
        raw=json.dumps(self.p).encode()
        with ThreadPoolExecutor(4) as ex:
            cps=list(ex.map(lambda _: self.command("relay",body=raw),range(4)))
        self.assertEqual(sorted(cp.returncode for cp in cps),[0,3,3,3])
        self.assertTrue(all(cp.stderr.strip()==b"MONITOR []" for cp in cps))
        self.assertEqual(self.phases(),["queued","dispatched","succeeded"])

    def test_operator_relay_crash_after_tool_does_not_retry(self):
        crash=CRASH.replace("m['cli'](['run','q1'])","m['cli'](['relay'])")
        cp=subprocess.run([sys.executable,"-I","-B","-c",crash,BRIDGE],cwd=self.cwd,input=json.dumps(self.p).encode(),
                          capture_output=True,timeout=8)
        self.assertEqual(cp.returncode,73,cp.stderr)
        r=self.relay(self.p,3)
        self.assertEqual(r["stored"]["execution_status"],"dispatched")
        self.assertEqual(self.call("recover","q1")["execution_status"],"execution_unknown")
        self.assertEqual(self.phases(),["queued","dispatched","uncertain"])

    def test_network_guard_positive_control(self):
        # Synthetic guard event tests detection; does not create a socket.
        cp=subprocess.run([sys.executable,"-I","-B","-c",GUARD.split("sys.argv=sys.argv")[0] +
                          "\ntry: sys.audit('socket.connect',None,None)\nexcept RuntimeError: pass\nprint(events)"],
                          cwd=self.cwd,capture_output=True,timeout=8)
        self.assertEqual((cp.returncode,cp.stdout.strip()),(0,b"['socket.connect']"))

if __name__=="__main__":
    unittest.main(verbosity=2)
