"""Fresh subprocess measured frames, no new model or provider."""
import base64,hashlib,json,os,pathlib,subprocess,sys,tempfile,zipfile
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import v16
from role_delta import build_delta
PACKAGE=pathlib.Path('/workspace/shared/df-p165-kit/p165-final.zip')
PACKAGE_SHA='1865adf3dcd2a795987f62b475453816cf1effaf8ad89ae6ab7697aa07931a0d'
def need(x):
    if not x:raise AssertionError('DF170_HOLD')
def h(b):return hashlib.sha256(b).hexdigest()
def frame_full(target):return v16.canonical(dict(mode='FULL',target_sha256=h(target),payload=v16.parse(target)))
def frame_delta(base,target):
    return v16.canonical(dict(mode='DELTA',base_sha256=h(base),target_sha256=h(target),payload=v16.parse(build_delta(base,target,base_pin=h(base),target_pin=h(target)))))
def role(b):return dict(v16.ref(b),body_base64=base64.b64encode(b).decode())
def main():
    with tempfile.TemporaryDirectory(prefix='df170-') as d:
        root=pathlib.Path(d);sender=root/'sender';sender.mkdir(mode=0o700);receiver=root/'receiver';receiver.mkdir(mode=0o700)
        need(h(PACKAGE.read_bytes())==PACKAGE_SHA)
        with zipfile.ZipFile(PACKAGE) as z:
            names=z.namelist();need(len(names)==len(set(names))==7 and all('/' not in n and n not in ('.','..') for n in names))
            for name in names:
                with (sender/name).open('xb') as f:f.write(z.read(name))
        store=root/'store'
        def send(op,q):
            p=subprocess.run([sys.executable,'-I','-S','-B',str(sender/'entry.py'),op,str(store)],input=v16.canonical(q),capture_output=True,timeout=20,cwd=root)
            need(p.returncode==0 and not p.stderr);return p.stdout
        cp=v16.parse(send('init',{'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','create':True}))['checkpoint'];tip=None;project='c'*64
        first={'decision':b'first decision','evidence':b'E'*8192,'policy':b'P'*2048};second=dict(first,decision=b'updated decision')
        for n,roles in enumerate((first,second),1):
            q=dict(checkpoint=cp,project=project,version=n,expected_tip=tip,operation_id=h(f'p170-{n}'.encode())[:32],roles={k:role(v) for k,v in roles.items()})
            r=v16.parse(send('commit',q));tip=r['manifest'];cp=r['checkpoint']
        old=send('read',dict(checkpoint=cp,project=project,selection={'type':'VERSION','version':1},roles=list(v16.ROLES)))
        new=send('read',dict(checkpoint=cp,project=project,selection={'type':'CURRENT'},roles=list(v16.ROLES)))
        before=h((store/'private.sqlite').read_bytes())
        def receive(frame,rc=0):
            p=subprocess.run([sys.executable,'-I','-S','-B',str(HERE/'receiver.py')],input=frame,capture_output=True,timeout=20,cwd=receiver)
            need(p.returncode==rc and not p.stderr)
            if rc==2:need(v16.parse(p.stdout)=={'status':'DENIED'})
            return p.stdout
        cold=frame_full(old);full=frame_full(new);delta=frame_delta(old,new)
        # Explicitly cold, no base; denial does not initiate a full-body retry.
        receive(delta,2);need(not list(receiver.iterdir()))
        saved=receive(cold);need(saved==old)
        base_file=receiver/'base.json'
        with os.fdopen(os.open(base_file,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as f:need(f.write(saved)==len(saved))
        base_hash=h(base_file.read_bytes())
        # A fresh receiver process reads only the already retained selected base
        # and the explicit delta frame. Its returned bytes are validated externally.
        got=receive(delta);need(got==new)
        baseline=receive(full);need(baseline==new)
        malformed=v16.parse(delta);malformed['target_sha256']='0'*64;receive(v16.canonical(malformed),2)
        malformed=v16.parse(delta);malformed['base_sha256']='0'*64;receive(v16.canonical(malformed),2)
        need(h(base_file.read_bytes())==base_hash and h((store/'private.sqlite').read_bytes())==before)
        result={'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','warm_frame_bytes':len(delta),'full_frame_bytes':len(full),
                'cold_base_frame_bytes':len(cold),'cold_two_frames_bytes':len(delta)+len(cold),'receiver_stdout_bytes_each':len(new),
                'warm_roundtrip_bytes':len(delta)+len(new),'full_roundtrip_bytes':len(full)+len(new),
                'exact_receiver_stdout':got==baseline,'output_sha256':h(new),'negative_controls':3,
                'retained_base_unchanged':True,'sender_db_unchanged':True,'same_uid_not_independent_custody':True}
        print('DF170_RESULT '+json.dumps(result,sort_keys=True),flush=True)
    print('DF170_CLEANUP_PASS',flush=True)
if __name__=='__main__':main()
