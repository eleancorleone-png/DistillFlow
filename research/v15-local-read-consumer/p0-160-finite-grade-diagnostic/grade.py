"""Standalone one-lane synthetic grading driver (trusted no-credential job).
No generated candidate code executes on host or in oracle container. Candidate
and oracle have disjoint RO mounts and fresh bounded /tmp. No automatic retry.
Run only after independent review and explicit hosted admission.
"""
import argparse,base64,hashlib,json,os,re,stat,tempfile
from pathlib import Path
from lifetime import Lifetime
from supervisor import DockerExec,Session,capture,need,Hold,PY
from diagnostic import TraceMarker

NAMES={'storage.py','continuity.py','current_reader.py','read_history.py','test_kit.py','unit.py','integration.py','v16.py','v16_cli.py','test_v16.py','notes.md'}
ROLES=('decision','evidence','policy')
BIND_CAP=65536

def C(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()+b'\n'
def H(x):return hashlib.sha256(x).hexdigest()
def digest(x):return type(x) is str and re.fullmatch('[a-f0-9]{64}',x)
def read_bound(path,expected,cap=BIND_CAP):
    need(digest(expected));flags=os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK
    fd=os.open(path,flags)
    with os.fdopen(fd,'rb') as f:
        before=os.fstat(f.fileno());need(stat.S_ISREG(before.st_mode) and before.st_nlink==1 and 0<=before.st_size<=cap)
        b=f.read(cap+1);after=os.fstat(f.fileno());need(len(b)==before.st_size and len(b)<=cap and H(b)==expected)
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns,before.st_ctime_ns)==(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns));return b

def frozen(source,hashes):
    need(type(hashes) is dict and {'storage.py','v16_cli.py','v16.py'}<=set(hashes)<=NAMES and len(hashes)<=16)
    source=Path(source);need(source.is_dir() and not source.is_symlink() and set(os.listdir(source))==set(hashes))
    files={name:read_bound(source/name,sha) for name,sha in hashes.items()};need(sum(map(len,files.values()))<=524288)
    return files,H(C(hashes))

def stage(target,files):
    for name,b in files.items():
        need('/' not in name and '\\' not in name and name not in ('','.','..'))
        p=target/name
        with p.open('xb') as f:f.write(b)
        p.chmod(0o400)

def ref(raw):return {'sha256':H(raw),'size':len(raw)}
def role(raw):return dict(ref(raw),body_base64=base64.b64encode(raw).decode('ascii'))
def manifest(q):return ref(C(dict(schema='DF-V15-V16-VERSION/1',scope='LOCAL_SYNTHETIC_CONTINUATION_ONLY',project=q['project'],version=q['version'],roles={k:{'sha256':q['roles'][k]['sha256'],'size':q['roles'][k]['size']} for k in ROLES},previous=q['expected_tip'])))

class Oracle:
    def __init__(self,life,observe=lambda stage:None):self.life=life;self.observe=observe
    def __call__(self,payload):
        self.observe("ORACLE_PAYLOAD_VALIDATION")
        need(type(payload) is bytes and len(payload)<=12*1024*1024)
        self.observe("ORACLE_INSPECT")
        self.life.inspect()
        argv=self.life.base+['exec','--interactive','--user',f'{self.life.uid}:{self.life.gid}','--workdir','/work',self.life.cid,'/usr/bin/env','-i','PATH=/usr/local/bin:/usr/bin:/bin','HOME=/tmp','TMPDIR=/tmp','LC_ALL=C']+PY+['/harness/oracle_worker.py']
        self.observe("ORACLE_TRANSPORT")
        rc,out,err=capture(argv,payload,self.life.env,15,4096,8192)
        self.observe("ORACLE_RESPONSE")
        need(err==b'')
        if rc==0 and out==b'{"status":"PASS"}\n':return True
        if rc==2 and out==b'{"status":"FAIL"}\n':return False
        raise Hold('ORACLE_TRANSPORT')

class Negative(Exception):pass

def run_cases(session,oracle,record,before_step=lambda:None,trace=None):
    """Fixed synthetic trace. Stop at first independent FAIL; no replay. Following
    fault-after, obtain independent checkpoint from trusted legacy worker, not from
    candidate stdout or guessed completion. Oracle evaluates actual before/after DB.
    """
    trace=TraceMarker() if trace is None else trace
    trace.mark('TRACE_INIT');cp=session.init();proj=H(b'df-p143-independent-synthetic')
    def request(n,tip,tag):
        return dict(checkpoint=dict(cp),project=proj,version=n,expected_tip=tip,operation_id=H(f'p143:{n}:{tag}'.encode())[:32],roles={k:role(f'p143:{k}:{n}:{tag}'.encode()) for k in ROLES})
    def step(label,kind,op,qs,commit_request=None):
        trace.begin_case(len(record)+1)
        before_step()
        trace.mark('STEP_BEGIN');payload=session.step(kind,op,qs,commit_request)
        trace.mark('ORACLE_BEGIN');verdict=oracle(payload)
        record.append({'case':label,'status':'PASS' if verdict else 'FAIL'})
        trace.record_case()
        if not verdict:raise Negative()
        # Only read response metadata after separate oracle verified it.
        trace.mark('CASE_RESPONSE_METADATA');response=json.loads(payload)['response'];trace.end_case()
        return response
    def verify(q):
        step('verify_tip','verify','verify',[dict(checkpoint=cp,project=proj,operation_id=q['operation_id'],candidate_sha256=H(C(q)),version=q['version'],manifest=manifest(q))])
    def read(q,selector):
        step('read_selected','read','read',[dict(checkpoint=cp,project=proj,selection=selector,roles=['decision','policy'])],q)
    a=request(1,None,'initial');step('initial_commit','commit','commit',[a]);cp=session.checkpoint();tip=manifest(a);verify(a);read(a,{'type':'CURRENT'})
    bad=request(2,tip,'before');step('fault_before','before','commit-before',[bad]);need(session.checkpoint()==cp)
    b=request(2,tip,'after');step('fault_after','after','commit-after',[b]);cp=session.checkpoint();tip=manifest(b);verify(b);read(a,{'type':'VERSION','version':1})
    step('stale_duplicate','denied','commit',[b]);need(session.checkpoint()==cp)
    q=request(3,tip,'race-a');r=request(3,tip,'race-b');responses=step('same_base_race','race','commit',[q,r]);winners=[x for x,y in zip((q,r),responses) if y['rc']==0];need(len(winners)==1);cp=session.checkpoint();verify(winners[0]);read(winners[0],{'type':'CURRENT'})
    tip=manifest(winners[0]);history={1:a,2:b,3:winners[0]}
    for n in range(4,17):
        q=request(n,tip,'chain');step('chain_commit','commit','commit',[q]);cp=session.checkpoint();tip=manifest(q);history[n]=q
    verify(history[16]);read(history[16],{'type':'CURRENT'});read(history[1],{'type':'VERSION','version':1});read(history[15],{'type':'VERSION','version':15});read(history[16],{'type':'VERSION','version':16})
    malformed=request(17,tip,'bad-version');step('invalid_version','denied','commit',[malformed]);need(session.checkpoint()==cp)
    step('wrong_project','denied','read',[dict(checkpoint=cp,project=H(b'nonexistent-other-project'),selection={'type':'CURRENT'},roles=['decision'])]);need(session.checkpoint()==cp)
    q=history[16];wrong=dict(manifest(q),sha256='0'*64)
    step('wrong_manifest','denied','verify',[dict(checkpoint=cp,project=proj,operation_id=q['operation_id'],candidate_sha256=H(C(q)),version=q['version'],manifest=wrong)]);need(session.checkpoint()==cp)


def grade(source,hashes,legacy,legacy_sha,worker,worker_sha,oracle_dir,oracle_hashes):
    result={'status':'HOLD','candidate_sha256':None,'cases':[],'cleanup_verified':False,'exception_type':None,'phase':'BIND'};cand=judge=None;trace=TraceMarker()
    try:
        files,binding=frozen(source,hashes);result['candidate_sha256']=binding
        legacy_bytes=read_bound(legacy,legacy_sha);need(files['storage.py']==legacy_bytes)
        worker_bytes=read_bound(worker,worker_sha);need(bool(legacy_bytes) and bool(worker_bytes))
        need(type(oracle_hashes) is dict and set(oracle_hashes)=={'oracle.py','oracle_worker.py'})
        oracle_files={n:read_bound(Path(oracle_dir)/n,h) for n,h in oracle_hashes.items()};need(all(oracle_files.values()))
        with tempfile.TemporaryDirectory(prefix='df-graders-') as raw:
            root=Path(raw);(root/'candidate').mkdir(mode=0o700);(root/'oracle').mkdir(mode=0o700)
            try:
                result['phase']='STAGE';cand=Lifetime(root/'candidate');judge=Lifetime(root/'oracle')
                stage(cand.work,files);stage(cand.harness,{'storage.py':legacy_bytes,'case_worker.py':worker_bytes});stage(judge.harness,oracle_files)
                # Oracle /work is empty. Candidate /harness has only public generic worker and legacy code.
                result['phase']='START_CANDIDATE';cand.start();result['phase']='START_ORACLE';judge.start();session=Session(DockerExec(cand.cid,cand.uid,cand.gid,cand.private),trace.mark)
                result['phase']='TRACE';run_cases(session,Oracle(judge,trace.mark),result['cases'],cand.inspect,trace);result['status']='PASS';result['phase']='COMPLETE'
            except Negative:result['status']='FAIL'
            except Exception as exc:result['status']='HOLD';result['exception_type']=type(exc).__name__
            finally:
                c=cand.close() if cand is not None else True;j=judge.close() if judge is not None else True
                result['cleanup_verified']=c and j
                if not result['cleanup_verified']:result['status']='HOLD';result['phase']='CLEANUP'
    except Exception as exc:result['status']='HOLD';result['exception_type']=type(exc).__name__
    result['diagnostic']=trace.snapshot()
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--source',required=True);ap.add_argument('--hashes-json',required=True);ap.add_argument('--legacy',required=True);ap.add_argument('--legacy-sha',required=True);ap.add_argument('--worker',required=True);ap.add_argument('--worker-sha',required=True);ap.add_argument('--oracle-dir',required=True);ap.add_argument('--oracle-hashes-json',required=True);args=ap.parse_args()
    result=grade(args.source,json.loads(args.hashes_json),args.legacy,args.legacy_sha,args.worker,args.worker_sha,args.oracle_dir,json.loads(args.oracle_hashes_json));print(json.dumps(result,sort_keys=True,separators=(',',':')));return 0 if result['status']=='PASS' else (2 if result['status']=='FAIL' else 3)
if __name__=='__main__':
    try:raise SystemExit(main())
    except Exception:print('{"status":"HOLD"}');raise SystemExit(3)
