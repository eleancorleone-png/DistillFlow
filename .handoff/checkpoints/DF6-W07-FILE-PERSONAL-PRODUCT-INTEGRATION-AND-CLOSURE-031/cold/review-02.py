"""R31 independent original-Windows cold review; run with -I -S -B and a package parent argument."""
import concurrent.futures
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import uuid

def sha(b):
    return hashlib.sha256(b).hexdigest()

def item(case, **data):
    print(json.dumps(dict(case=case, **data), sort_keys=True), flush=True)

def check(case, predicate, **data):
    item(case, ok=bool(predicate), **data)
    if not predicate:
        raise AssertionError(case)

def texts(root):
    return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in sorted((root/'distillflow').rglob("*.py"))}

def identity():
    return "p30:"+str(uuid.uuid4())

def read_sql(db, task):
    with sqlite3.connect(db.as_uri()+'?mode=ro',uri=True,timeout=0) as c:
        row = c.execute("""SELECT q.task, q.sha, q.size, r.nonce, p.data, x.body, x.checksum
           FROM requests q LEFT JOIN reservations r USING(task)
           LEFT JOIN payloads p USING(task) LEFT JOIN receipts x USING(task)
           WHERE q.task=?""",(task,)).fetchone()
    c.close()
    return row

def verify_sql(db, project, store, task, data):
    row = read_sql(db,task)
    t, h, n, nonce, b, raw, cs = row
    r=json.loads(raw)
    want=dict(version="DistillFlow.Personal/30.1",project=project,store=store,task=task,
              reservation=nonce,expected_sha256=sha(data),expected_bytes=len(data),
              actual_sha256=sha(data),actual_bytes=len(data),state="DELIVERED")
    check('independent_sql', t==task and h==sha(data) and n==len(data)
          and b==data and sha(raw.encode())==cs and r==want and len(nonce)==64,
          length=n,content_sha256=sha(data),receipt_sha256=cs)
    return cs

def stage(tmp):
    product=Path(sys.argv[1]).resolve(strict=True)
    src=texts(product)
    for name in src:
        p=tmp/name
        p.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(product/name,p)
    check('product_only',texts(tmp)==src and not (tmp/'.handoff').exists()
          and 'df5c19bee38690cb444c5b65d46e9a7bc4d46d777b2608b4f622713b217e6121' in src.values(),
          sources=src, package_manifest_sha=sha(json.dumps(src,sort_keys=True,separators=(',',':')).encode()))
    vol=C.WinDLL('kernel32',use_last_error=True).GetVolumeInformationW
    vol.restype=W.BOOL
    vol.argtypes=[W.LPCWSTR,W.LPWSTR,W.DWORD,W.LPVOID,W.LPVOID,W.LPVOID,W.LPWSTR,W.DWORD]
    name=C.create_unicode_buffer(20)
    check('ntfs_controlled_test_root',vol(tmp.anchor,None,0,None,None,None,name,len(name)) and name.value=='NTFS',
          filesystem=name.value)
    return product,src

def held_exclusive(src):
    k=C.WinDLL("kernel32",use_last_error=True)
    op=k.CreateFileW
    op.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,W.LPVOID,W.DWORD,W.DWORD,W.HANDLE]
    op.restype=W.HANDLE
    close=k.CloseHandle
    close.argtypes=[W.HANDLE]
    close.restype=W.BOOL
    h=op(str(src),0x80000000,0,None,3,0x80,None)
    if h==W.HANDLE(-1).value:
        raise C.WinError(C.get_last_error())
    return lambda: close(h)

item('platform',build=sys.getwindowsversion().build,python=sys.version.split()[0],sqlite=sqlite3.sqlite_version)

worker=r'''
from pathlib import Path
import copy
from dataclasses import asdict, replace
import concurrent.futures
import hashlib
import json,os,sys
from threading import Barrier
sys.path.insert(0,str(Path.cwd()))
from distillflow import FileInstallation, FilePersonal as S, FileMode as M, FilePersonalError as Err
a=json.loads(sys.stdin.read())
action=a["action"]
scope=dict(principal_id=a["principal_id"],project_id=a["project_id"])
def digest(b): return hashlib.sha256(b).hexdigest()
def invoke():
    if action=="init":
        q=S.initialize(a["db"],**scope)
        i=q.installation
        return dict(inst=asdict(i),project=i.project)
    i=FileInstallation(**a["installation"])
    if action=="unicode":
        alt=replace(i,project_id=chr(0x1f332))
        assert alt.project.startswith("p30:")
        refused=[]
        for field in ('principal_id','project_id','salt'):
            for bad in (chr(0xd83c)+chr(0xdf32),chr(0xd83c)):
                try: replace(i,**{field:bad}).project
                except Err as e:
                    if e.reason=='INVALID_SCOPE':
                        refused.append(field)
        return dict(refusals=refused)
    handle=S(i,mode=M.CURRENT if a.get("write") else M.RECOVERY,**scope)

    if action=='check_access':
        from distillflow.state import State,Session,FixtureAuthority
        s=Session(**scope)
        f=FixtureAuthority()
        f.set_grant(s,read=True,write=True)
        db=State(Path('acl.db'),f,create=True)
        try:
            db.create_project(s)
            cases=[]
            recover=S(i,mode=M.RECOVERY,**scope)
            for method,grant in [('copy_personal_file',{}),('copy_personal_file',dict(read=True)),('reconcile_personal_file',{}),('copy_personal_file',dict(read=True,write=True))]:
                f.set_grant(s,**grant)
                reads=[]
                source_reads=[]
                def profile(frame,evt,value):
                    if evt=='call' and frame.f_code.co_name=='read_source':
                        source_reads.append('unexpected')
                    if evt=='return' and frame.f_code is S.read.__code__:
                        reads.append(len(value) if isinstance(value,bytes) else -1)
                sys.setprofile(profile)
                ex=None
                try:
                    getattr(db,method)(s,recover if grant.get('write') else handle,a['receipt'],expected_revision=0)
                except Exception as err:
                    ex=type(err).__name__+':'+str(err)
                finally:
                    sys.setprofile(None)
                cases.append(dict(method=method,grants=grant,reads=reads,source_reads=source_reads,refusal=ex))
            return cases
        finally:
            db.close()


    if action=='bridge':
        from distillflow.state import State, Session, StateError, FixtureAuthority
        s=Session(**scope)
        f=FixtureAuthority()
        f.set_grant(s,read=True,write=True,backup=True,export=True)
        db=State(Path('bridge.db'),f,create=True)
        record={}
        try:
            db.create_project(s)
            receipt=a['receipt']
            # Wrong projection revision is local-only; the custody operation is not retried.
            try:
                db.copy_personal_file(s,handle,receipt,expected_revision=1)
            except StateError as e:
                record['stale_rev']=str(e)
            result=db.copy_personal_file(s,handle,receipt,expected_revision=0)
            record['copy_auth']=result["authorization"]
            aid=result['artifact_id']
            record['artifact_bound']=aid=='file-personal:'+receipt['receipt_sha256']
            record['artifact_sha']=digest(db.read_artifact(s,aid))
            record['replay_exact']=db.copy_personal_file(s,handle,receipt,expected_revision=0)==result
            record['export_empty']=not db.export_project(s)['categories']['user_data']
            record['backup_contains_artifact']=db.backup_project(s)['categories']['user_data'][0]['id']==aid
            record['history_execution_eligible']=db.read_command_history(s)[0]['execution_eligible']
            alt=S(i,mode=M.RECOVERY,**scope)
            try:
                db.copy_personal_file(s,alt,receipt,expected_revision=0)
            except (Err,StateError) as e:
                record['recovery_copy_denied']=str(e)
            f.set_grant(s,read=True)
            record['reconcile_exact']=db.reconcile_personal_file(s,alt,receipt,expected_revision=0)==result
            try:
                db.reconcile_personal_file(s,alt,receipt,expected_revision=1)
            except StateError as e:
                record['wrong_rev']=str(e)
            record['state_revision']=db.revision(s)
            record['state_rows']=len(db.read_command_history(s))
            return record
        finally:
            db.close()

    if action=="inspect":
        return handle.reconcile(a["task"])
    if action=="read":
        data=handle.read(a["receipt"])
        return dict(sha=digest(data),size=len(data))
    token=handle.approve_new(a["source"],sha256=a["sha"],length=a["size"])
    out={"task":token.task}
    if action=="race":
        start=Barrier(3)
        def run(_):
            start.wait(timeout=10)
            try:
                return handle.deliver(token)
            except Err as e:
                return dict(status=e.status,reason=e.reason)
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:
            out.update(results=list(ex.map(run,range(3))))
    elif action=="other_handle":
        other=S(i,mode=M.CURRENT,**scope)
        other.deliver(token)
        raise RuntimeError("shared live authority")
    elif action=="retained":
        handle.deliver(replace(token))
        raise RuntimeError("accepted constructed token")
    elif action=="unreported":
        Path(a["marker"]).write_text(token.task, encoding="ascii")
        handle.deliver(token)
        os._exit(0)
    elif action=="blocked":
        try:
            handle.deliver(token)
            raise RuntimeError("unexpected success")
        except Err as e:
            out.update(status=e.status,reason=e.reason)
        try:
            handle.deliver(token)
            raise RuntimeError("spent token replay")
        except Err as e:
            out.update(replay=e.reason)
    elif action=="approve":
        return dict(status="live")
    else:
        raise RuntimeError("action")
    return out
try:
    result=invoke()
except Err as e:
    assert e.measurement_qualified is False and e.coverage=="UNKNOWN" and e.LogBuffersLost is None
    result=dict(status=e.status,reason=e.reason)
print(json.dumps(result))
'''

with tempfile.TemporaryDirectory(prefix='df31-ir-',dir=Path(__file__).resolve().parent) as x:
    d=Path(x)
    product,src=stage(d)
    db=d/'isolated.p30db'
    original=d/'source-\u6d4b\u8bd5.bin'
    data=bytes(range(256))*4103+b'\x00\r\n\x1a\xff'
    original.write_bytes(data)
    mtime=original.stat().st_mtime_ns
    principal="trusted-operator"
    project="project-\u7532"
    task=identity()
    def call(action,task=task,**overrides):
        args=dict(db=str(db),principal_id=principal,project_id=project,task=task,source=str(original),
                  sha=sha(data),size=len(data),action=action)
        if action!='init':
            args['installation']=inst
        args.update(overrides)
        r=subprocess.run([sys.executable,'-I','-S','-B','-c',worker],
                         cwd=d,input=json.dumps(args).encode('ascii'),
                         capture_output=True,timeout=45)
        if r.returncode or r.stderr:
            raise RuntimeError((action,r.returncode,r.stderr[-1250:]))
        return json.loads(r.stdout) if r.stdout else None

    init=call('init')
    inst=init["inst"]
    scope=init["project"]
    store=inst["store"]
    check('independent_open',db.exists() and call('inspect')['status']=='UNKNOWN')
    h=sha(db.read_bytes())
    check('invalid_unicode_scope_refused',len(call('unicode')['refusals'])==6)
    check('scope_correspondence',
          call('inspect',principal_id="other")['status']=='REJECTED' and
          call('inspect',project_id="other")['status']=='REJECTED' and
          call('inspect',installation=dict(inst,project_id='other'),project_id='other')['status']=='HOLD')
    check('recovery_no_admission',call('approve')['reason']=='RECOVERY_READ_ONLY')
    check('legacy_not_new',call('inspect',task='R27:UNKNOWN')['status']=='REJECTED')
    check('different_handle_denied',call('other_handle',write=True)['reason']=='NO_LIVE_APPROVAL')
    check('reconstructed_decision_denied',call('retained',write=True)['reason']=='NO_LIVE_APPROVAL')
    check('non_effects_preserve_state',h==sha(db.read_bytes()) and read_sql(db,task) is None)
    race=call('race',write=True)
    outcomes=[r['status'] for r in race['results']]
    check('one_live_decision_one_effect',sorted(outcomes)==['DELIVERED','REJECTED','REJECTED'],outcomes=outcomes)
    done=race['task']
    r=call('inspect',done)
    check('same_result_on_reopen',r in race['results'] and r['status']=='DELIVERED')
    check('meter_not_inferred',r['coverage']=='UNKNOWN' and r['measurement_qualified'] is False and r['LogBuffersLost'] is None)
    cs=verify_sql(db, scope, store, done, data)
    check('receipt_bound',cs==r['receipt_sha256'])
    acl=call('check_access',write=True,receipt=r)
    check('current_access_enforced_before_read',all(not c['reads'] and not c['source_reads'] and c['refusal'] for c in acl),details=acl)
    check('input_preserved',original.read_bytes()==data and original.stat().st_mtime_ns==mtime)
    unlock=held_exclusive(original)
    try:
        locked=call('blocked',write=True)
    finally:
        assert unlock()
    check('failed_source_no_reissue',locked['status']=='HOLD' and locked['replay']=='NO_LIVE_APPROVAL',reason=locked["reason"])
    row=read_sql(db,locked['task'])
    check('reopen_is_not_retry',call('inspect',locked['task'])['state']=='RESERVED' and row[3] and row[4:]==(None,None,None))
    marker=d/'preapproved.txt'
    check('reply_lost',call('unreported',write=True,marker=str(marker)) is None)
    lost=marker.read_text(encoding='ascii')
    check('fresh_distinct_task',len({done,lost,locked['task']})==3)
    small=b'\x03\x00\xff'+data[:126089]
    selected=d/'small.bin'
    selected.write_bytes(small)
    check('second_unreported',call('unreported',write=True,marker=str(d/'second.txt'),source=str(selected),sha=sha(small),size=len(small)) is None)
    task2=(d/'second.txt').read_text(encoding='ascii')
    selected.rename(d/'not-source.bin')
    r2=call('inspect',task2)
    verify_sql(db,scope,store,task2,small)
    before=sha(db.read_bytes())
    projection=call('bridge',receipt=r2,write=True)
    check('state_projects_after_source_unavailable',projection.get('stale_rev')=='cas_conflict'
          and projection.get('copy_auth')=='synthetic_fixture_only'
          and projection.get('artifact_bound') and projection.get('artifact_sha')==sha(small)
          and projection.get('replay_exact') and projection.get('export_empty')
          and projection.get('backup_contains_artifact') and projection.get('history_execution_eligible') is False
          and projection.get('recovery_copy_denied') and projection.get('reconcile_exact')
          and projection.get('wrong_rev') and projection.get('state_revision')==1 and projection.get('state_rows')==1,
          details=projection)
    check('projection_did_not_touch_master',before==sha(db.read_bytes()))
    parked=d/'parked.bin'
    original.rename(parked)
    h=sha(db.read_bytes())
    after=call('inspect',lost)
    check('lost_reply_only_reconciled',after['status']=='DELIVERED' and after['receipt_sha256']!=cs)
    verify_sql(db,scope,store,lost,data)
    for reply in (r,after):
        check('reopened_exact_without_source',call('read',receipt=reply)==dict(sha=sha(data),size=len(data)))
    check('mixed_receipts_refused',call('read',receipt=dict(r,task=lost))['status']=='HOLD')
    check('meter_overstatement_refused',call('read',receipt=dict(r,LogBuffersLost=0))['status']=='HOLD')
    check('read_only_ledger_unchanged',h==sha(db.read_bytes()))
    db.rename(d/'parked.p30db')
    check('absent_db_never_regenerated',call('inspect',done)['status']=='HOLD' and not db.exists())
    check('subject_unchanged',texts(product)==texts(d)==src)
