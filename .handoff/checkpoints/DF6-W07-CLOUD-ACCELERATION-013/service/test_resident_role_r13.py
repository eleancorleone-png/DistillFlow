"""R13 authored local harness. No service, capture, trust, authorization or production inputs."""
from hashlib import sha256
from pathlib import Path
import sys, json, os, time, subprocess as sp, tempfile
if sys.platform != "linux":
    raise SystemExit("Linux supplemental harness only")
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import business_role_r13 as role

NONCE = 'f'*32
started = time.monotonic()
def need(check,*details):
    if not check:
        raise RuntimeError(*details)

worker = r"""
import os,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
import business_role_r13 as b
if sys.argv[2]=='rt':
    # No Windows process emulation. Return exactly one fake row only to
    # exercise the Linux dispatch fault after rt.2.intent, not RT behavior.
    def simulated(*args):
        assert not (Path(sys.argv[4])/'rt.2.intent').exists()
        return {'accepted':False,'kind':'control_test_only'}
    b.old.run=simulated
try:
    b.serve(sys.argv[2],'f'*32,sys.argv[3],'a'*64,'foreground',Path(sys.argv[4]))
except ValueError:
    raise SystemExit(31)
except FileNotFoundError as e:
    if Path(e.filename)==Path(sys.argv[4])/'both.1.healthy':
        raise SystemExit(32)
    raise
"""
def launch(d,r,m):
    return sp.Popen([sys.executable,'-B','-I','-S','-c',worker,str(HERE),r,m,str(d)],cwd=d)

def wait(p,path,wire):
    until=time.monotonic()+30
    while not path.exists() and p.poll() is None and time.monotonic() < until:
        time.sleep(.02)
    need(path.exists() and path.read_bytes()==wire,path,p.poll())

def mark(path,data):
    role.publish(path,data)

def test(d,r,m,condition):
    p=launch(d,r,m)
    try:
        wait(p,d/f'{r}.ready',role.old.wire('READY',r,NONCE))
        if condition=='restart':
            duplicate=launch(d,r,m)
            need(duplicate.wait(10)==31,'duplicate same-nonce restart accepted')
        receipts=[]
        for n in (1,2,3):
            leaf=r if n==1 else f'{r}.{n}'
            if n>1:
                if condition=='drift' and n==2:
                    (d/(r+'.result')).write_text('{}')
                if condition!='barrier':
                    mark(d/f'both.{n-1}.healthy',role.message('HEALTH','both',NONCE,n-1))
                mark(d/f'{leaf}.go',role.message('GO',r,'0'*32 if condition=='disconnect' else NONCE,n))
                if condition in ('drift','barrier','disconnect'):
                    need(p.wait(10)==(32 if condition=='barrier' else 31) and not (d/f'{leaf}.intent').exists(),condition)
                    return
                wait(p,d/f'{leaf}.intent',role.message('INTENT',r,NONCE,n))
                if condition=='timeout':
                    need(not (d/f'{leaf}.result').exists() and not (d/f'{leaf}.done').exists(),'fabricated')
                    break
                wait(p,d/f'{leaf}.done',role.message('DONE',r,NONCE,n))
            row=json.loads((d/f'{leaf}.result').read_bytes())
            need(row.get('cycle')==n and row.get('worker_pid')==p.pid and row.get('nonce')==NONCE and row.get('role')==r,'scope')
            need(row['scratch_released'] and row['work_ns']>0 and not (d/f'{r}.{n}.work').exists(),'scratch')
            pure={k:v for k,v in row.items() if k not in {'worker_pid','cycle','nonce','role','work_ns','scratch_released','proof_sha256'}}
            need(sha256(role.encoded(pure)).hexdigest()==row['proof_sha256'],'proof')
            if r=='file':need(pure['verified_signatures']==12 and pure['accepted'] is False and pure['reaped'] and pure['retry'] is False,'scope')
            receipts.append(row['work_ns'])
        if condition=='trip':
            mark(d/f'{r}.trip',role.old.wire('TRIP',r,NONCE))
            need(p.wait(10)==26 and not (d/f'{r}.closed').exists(),'trip')
        else:
            mark(d/f'{r}.stop',role.old.wire('STOP',r,NONCE))
            wait(p,d/f'{r}.closed',role.old.wire('CLOSED',r,NONCE))
            need(p.wait(10)==0 and not list(d.glob('*.work')),'shutdown')
        if condition=='timeout':
            need(not (d/'rt.2.done').exists() and not (d/'rt.2.result').exists() and (d/'rt.2.intent').is_file(), 'timeout')
        print(json.dumps(dict(role=r,condition=condition,work_ns=receipts,process_exit=p.returncode)))
    finally:
        if p.poll() is None:
            p.kill()
            p.wait(10)

for cond in ('restart','trip','drift','barrier','disconnect','timeout'):
    with tempfile.TemporaryDirectory(prefix='r13check-',dir=HERE) as t:
        test(Path(t), 'rt' if cond in ('timeout','disconnect') else 'file',
             {'trip':'early-exit','timeout':'timeout','disconnect':'disconnect'}.get(cond,'healthy'),cond)
    print('PASS',cond)
print(json.dumps(dict(scope='linux_synthetic',accepted=False,real_file_fixture=True,rt_control_double_only=True,result='passed',elapsed=time.monotonic()-started)))
