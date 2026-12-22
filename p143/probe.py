"""No-secret hosted structural proof, not actual hidden grading."""
import hashlib,json,os,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from lifetime import Lifetime
from supervisor import DockerExec,Session,capture,need,PY
ROOT=Path(__file__).resolve().parent
H=lambda b:hashlib.sha256(b).hexdigest()
oracle=b"""import json,sys,base64,sqlite3
x=json.load(sys.stdin);a=base64.b64decode(x['before'],validate=True);b=base64.b64decode(x['after'],validate=True)
def rows(raw):
    d=sqlite3.connect(':memory:');d.deserialize(raw)
    return [*d.iterdump()]
ok=x['kind']=='denied' and x['response']=={'rc':2,'stdout':base64.b64encode(b'{\"status\":\"DENIED\"}\\n').decode(),'stderr':''} and rows(a)==rows(b)
print('PASS' if ok else 'FAIL')
sys.exit(0 if ok else 2)
"""
def stage(d,n,b):
    p=d/n;p.write_bytes(b);p.chmod(0o400)
def main():
    with tempfile.TemporaryDirectory(prefix='df-probe-grade') as raw:
        root=Path(raw)
        for n in ('candidate','oracle'):(root/n).mkdir(mode=0o700)
        cand=Lifetime(root/'candidate');judge=Lifetime(root/'oracle')
        try:
            old=(ROOT/'storage.py').read_bytes();stage(cand.harness,'storage.py',old)
            stage(cand.harness,'case_worker.py',(ROOT/'case_worker.py').read_bytes())
            stage(cand.work,'v16_cli.py',b'import sys\nsys.stdin.buffer.read()\nprint(\'{"status":"DENIED"}\')\nsys.exit(2)\n')
            stage(judge.harness,'oracle_worker.py',oracle)
            cand.start();judge.start()
            session=Session(DockerExec(cand.cid,cand.uid,cand.gid,cand.private));cp=session.init()
            blob=session.step('denied','commit',[{'checkpoint':cp,'version':17}])
            need(session.checkpoint()==cp)
            def grade(data):
                judge.inspect()
                argv=judge.base+['exec','--interactive','--user',f'{judge.uid}:{judge.gid}','--workdir','/work',judge.cid,'/usr/bin/env','-i','PATH=/usr/local/bin:/usr/bin:/bin','HOME=/tmp','TMPDIR=/tmp','LC_ALL=C']+PY+['/harness/oracle_worker.py']
                return capture(argv,data,judge.env,15,4096,8192)
            need(grade(blob)==(0,b'PASS\n',b''))
            wrong=json.loads(blob);wrong['response']['rc']=0
            need(grade(json.dumps(wrong).encode())==(2,b'FAIL\n',b''))
            print('DF_GRADE_PROBE_PASS_AND_FAIL_VALIDATED')
        finally:
            c=cand.close();j=judge.close();need(c and j)
        print('DF_GRADE_PROBE_BOTH_CONTAINERS_CLEANED')
if __name__=='__main__':
    try:main()
    except Exception as exc:print('DF_GRADE_PROBE_HOLD '+type(exc).__name__,file=sys.stderr);sys.exit(3)
