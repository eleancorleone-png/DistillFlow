"""Synthetic host stage fault injections. Never execute candidate code or Docker."""
import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import grade as G
from diagnostic import TraceMarker
from supervisor import Session,Hold
CP={"store":"s","generation":0,"head":"h"}
class T:
    def __init__(self,fail=None):self.fail=fail;self.snap=0;self.executions=0
    def worker(self,op):
        if op=="init":
            if self.fail=="TRACE_INIT":return 1,b"",b""
            return 0,json.dumps(CP).encode(),b""
        if op=="snapshot":
            self.snap+=1
            if self.fail=="BEFORE_SNAPSHOT" and self.snap==1 or self.fail=="AFTER_SNAPSHOT" and self.snap==2:return 1,b"",b""
            return 0,b"snapshot",b""
        return 0,json.dumps(CP).encode(),b""
    def candidate(self,op,raw):
        self.executions+=1
        if self.fail=="CANDIDATE_TRANSPORT":return 125,b"",b""
        return 0,b"{}",b""
class Life:
    base=[];uid=1;gid=1;cid="synthetic";env={}
    def __init__(self,fail=None):self.fail=fail
    def inspect(self):
        if self.fail=="ORACLE_INSPECT":raise Hold("SYNTHETIC_PRIVATE_SENTINEL")
class Cases(unittest.TestCase):
    def test_session_fault_stages(self):
        for stage,execs in (("TRACE_INIT",0),("BEFORE_SNAPSHOT",0),("CANDIDATE_TRANSPORT",1),("AFTER_SNAPSHOT",1)):
            with self.subTest(stage=stage):
                marker=TraceMarker();t=T(stage);s=Session(t,marker.mark);record=[]
                with self.assertRaises(Hold):G.run_cases(s,lambda _:True,record,trace=marker)
                self.assertEqual(marker.snapshot()["last_attempted_stage"],stage)
                self.assertEqual(marker.recorded,0);self.assertEqual(record,[]);self.assertEqual(t.executions,execs);self.assertTrue(s.poisoned)
    def test_pre_inspect(self):
        m=TraceMarker();t=T();s=Session(t,m.mark);record=[]
        def fail():raise Hold("SECRET_SENTINEL")
        with self.assertRaises(Hold):G.run_cases(s,lambda _:True,record,before_step=fail,trace=m)
        self.assertEqual(m.snapshot()["last_attempted_stage"],"PRE_INSPECT");self.assertEqual(m.active,1);self.assertEqual(t.executions,0)
        self.assertNotIn("SECRET",str(m.snapshot()))
    def test_oracle_boundaries(self):
        for stage in ("ORACLE_INSPECT","ORACLE_TRANSPORT","ORACLE_RESPONSE"):
            with self.subTest(stage=stage):
                m=TraceMarker();t=T();s=Session(t,m.mark);record=[]
                def fake(*args):
                    if stage=="ORACLE_TRANSPORT":raise Hold("SENSITIVE_MESSAGE")
                    return 0,b"invalid reply",b""
                with patch("grade.capture",fake):
                    with self.assertRaises(Hold):G.run_cases(s,G.Oracle(Life(stage),m.mark),record,trace=m)
                self.assertEqual(m.snapshot()["last_attempted_stage"],stage);self.assertEqual(m.recorded,0);self.assertEqual(record,[]);self.assertEqual(t.executions,1)
                self.assertNotIn("SENSITIVE",str(m.snapshot()))
    def test_explicit_oracle_fail_preserved(self):
        m=TraceMarker();t=T();s=Session(t,m.mark);record=[]
        with patch("grade.capture",lambda *a:(2,b'{"status":"FAIL"}\n',b"")):
            with self.assertRaises(G.Negative):G.run_cases(s,G.Oracle(Life(),m.mark),record,trace=m)
        self.assertEqual(record,[{"case":"initial_commit","status":"FAIL"}]);self.assertEqual(m.recorded,1);self.assertEqual(t.executions,1);self.assertEqual(m.last,"CASE_RECORDED")
    def test_unknown_stage_not_emitted(self):
        m=TraceMarker()
        with self.assertRaises(ValueError):m.mark("SENSITIVE_RAW")
        self.assertIsNone(m.snapshot()["last_attempted_stage"])
    def test_cleanup_independent_from_trace_reason(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t);p.joinpath("src").mkdir();p.joinpath("oracle").mkdir()
            for n in ("storage.py","v16.py","v16_cli.py"):(p/"src"/n).write_bytes(n.encode())
            for n in ("oracle.py","oracle_worker.py"):(p/"oracle"/n).write_bytes(n.encode())
            worker=p/"case_worker.py";worker.write_bytes(b"worker")
            hashes={n:G.H((p/"src"/n).read_bytes()) for n in ("storage.py","v16.py","v16_cli.py")}
            oracle_hashes={n:G.H((p/"oracle"/n).read_bytes()) for n in ("oracle.py","oracle_worker.py")}
            class FakeLifetime:
                def __init__(self,root):
                    self.work=root/"work";self.harness=root/"harness";self.private=root/"private"
                    for a in (self.work,self.harness,self.private):a.mkdir()
                    self.cid="fake";self.uid=1;self.gid=1;self.is_candidate=root.name=="candidate"
                def start(self):pass
                def inspect(self):pass
                def close(self):return not self.is_candidate
            def fail_trace(session,oracle,record,before,trace):
                trace.mark("TRACE_INIT");raise Hold("UNTRUSTED_ERROR_TEXT")
            with patch("grade.Lifetime",FakeLifetime),patch("grade.DockerExec",lambda *_:T()),patch("grade.run_cases",fail_trace):
                r=G.grade(p/"src",hashes,p/"src"/"storage.py",hashes["storage.py"],worker,G.H(worker.read_bytes()),p/"oracle",oracle_hashes)
            self.assertEqual(r["status"],"HOLD");self.assertEqual(r["phase"],"CLEANUP");self.assertFalse(r["cleanup_verified"]);self.assertEqual(r["diagnostic"]["last_attempted_stage"],"TRACE_INIT");self.assertNotIn("UNTRUSTED_ERROR_TEXT",str(r))
if __name__=="__main__":unittest.main(verbosity=2)
