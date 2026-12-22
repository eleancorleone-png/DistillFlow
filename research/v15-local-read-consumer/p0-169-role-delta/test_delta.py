"""Use the pinned P165 entry to produce authentic synthetic read snapshots."""
import base64,json,pathlib,subprocess,sys,tempfile,zipfile,hashlib
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import v16
from role_delta import build_delta,apply_delta
PACKAGE=pathlib.Path('/workspace/shared/df-p165-kit/p165-final.zip')
PACKAGE_SHA='1865adf3dcd2a795987f62b475453816cf1effaf8ad89ae6ab7697aa07931a0d'
def need(x):
    if not x:raise AssertionError('DF169_HOLD')
def h(b):return hashlib.sha256(b).hexdigest()
def role(b):return dict(v16.ref(b),body_base64=base64.b64encode(b).decode())
def refuse(f):
    try:f()
    except (v16.Hold,ValueError,TypeError):return
    raise AssertionError('EXPECTED_DENIAL')
def main():
    with tempfile.TemporaryDirectory(prefix='df169-') as d:
        root=pathlib.Path(d);dest=root/'installed';dest.mkdir(mode=0o700)
        need(h(PACKAGE.read_bytes())==PACKAGE_SHA)
        with zipfile.ZipFile(PACKAGE) as z:
            names=z.namelist();need(len(names)==len(set(names))==7 and all('/' not in n and n not in ('.','..') for n in names))
            for n in names:
                with (dest/n).open('xb') as f:f.write(z.read(n))
        store=root/'store';entry=dest/'entry.py'
        def call(op,q):
            p=subprocess.run([sys.executable,'-I','-S','-B',str(entry),op,str(store)],input=v16.canonical(q),capture_output=True,timeout=20)
            need(p.returncode==0 and not p.stderr);return p.stdout
        cp=v16.parse(call('init',{'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','create':True}))['checkpoint'];tip=None
        project='b'*64
        first={'decision':b'first synthetic decision','evidence':b'E'*8192,'policy':b'P'*2048}
        second=dict(first,decision=b'updated synthetic decision')
        third={'decision':b'another decision','evidence':b'F'*8192,'policy':b'Q'*2048}
        for n,roles in enumerate((first,second,third),1):
            q=dict(checkpoint=cp,project=project,version=n,expected_tip=tip,operation_id=h(f'p169-{n}'.encode())[:32],roles={k:role(v) for k,v in roles.items()})
            r=v16.parse(call('commit',q));tip=r['manifest'];cp=r['checkpoint']
        before=h((store/'private.sqlite').read_bytes())
        snapshots=[call('read',{'checkpoint':cp,'project':project,'selection':{'type':'VERSION','version':n},'roles':list(v16.ROLES)}) for n in (1,2,3)]
        a,b,c=snapshots
        def measure(x,y):
            p,q=h(x),h(y)
            delta=build_delta(x,y,base_pin=p,target_pin=q)
            need(apply_delta(x,delta,base_pin=p,target_pin=q)==y)
            return {'full_bytes':len(y),'warm_delta_bytes':len(delta),'cold_base_plus_delta_bytes':len(x)+len(delta),'delta':delta}
        stable=measure(a,b);changed=measure(b,c)
        need(stable['warm_delta_bytes']<stable['full_bytes'])
        need(stable['cold_base_plus_delta_bytes']>stable['full_bytes'])
        need(changed['warm_delta_bytes']>changed['full_bytes'])
        delta=stable.pop('delta');changed.pop('delta')
        p,q=h(a),h(b)
        refuse(lambda:apply_delta(b,delta,base_pin=p,target_pin=q))
        refuse(lambda:apply_delta(a,delta,base_pin=p,target_pin='0'*64))
        obj=v16.parse(delta);obj['roles']['evidence']['ref']['sha256']='0'*64
        refuse(lambda:apply_delta(a,v16.canonical(obj),base_pin=p,target_pin=q))
        obj=v16.parse(delta);del obj['roles']['policy']
        refuse(lambda:apply_delta(a,v16.canonical(obj),base_pin=p,target_pin=q))
        obj=v16.parse(b);obj['project']='0'*64;raw=v16.canonical(obj)
        refuse(lambda:build_delta(a,raw,base_pin=p,target_pin=h(raw)))
        obj=v16.parse(b);obj['roles']['decision']['body_base64']='eA==';raw=v16.canonical(obj)
        refuse(lambda:build_delta(a,raw,base_pin=p,target_pin=h(raw)))
        need(h((store/'private.sqlite').read_bytes())==before)
        print('DF169_RESULT '+json.dumps({'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','fixed_package':PACKAGE_SHA,'one_changed':stable,'all_changed':changed,'negative_controls':6,'exact_reconstruction':True,'database_unchanged':True},sort_keys=True),flush=True)
    print('DF169_CLEANUP_PASS',flush=True)
if __name__=='__main__':main()
