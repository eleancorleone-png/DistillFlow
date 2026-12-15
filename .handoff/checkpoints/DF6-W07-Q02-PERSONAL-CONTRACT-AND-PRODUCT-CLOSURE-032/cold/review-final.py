"""R32 independent Windows acceptance evidence; work only on private generated fixtures.
Run python -I -S -B review.py path/to/product with only stdlib and the product sources.
"""
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict, replace
import ctypes as C
from ctypes import wintypes as W
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import uuid

def sha(b):
    return hashlib.sha256(b).hexdigest()

def check(case, condition, **fields):
    print(json.dumps(dict(case=case, passed=bool(condition), **fields), sort_keys=True), flush=True)
    if not condition:
        raise AssertionError(case)

def manifest(src):
    return {p.relative_to(src).as_posix(): sha(p.read_bytes()) for p in sorted((src / 'distillflow').rglob('*.py'))}

def stage(target):
    source=Path(sys.argv[1]).resolve(strict=True)
    expected=manifest(source)
    assert expected['distillflow/context.py']=='a2f71c0f9957d6d2e36e174e56130c9186421cf0dd4dd73d30ddf4326cd285cc'
    assert expected['distillflow/local_context.py']=='d88c26919ea57676635654036391a01e403399547b521334b17fe51740ad0a56'
    assert expected['distillflow/__init__.py']=='e7d81231ca17560bb4b510d66379cfc7da69983a69f08ba388d1f4f8c2257c41'
    for name in expected:
        f=target/name
        f.parent.mkdir(exist_ok=True,parents=True)
        shutil.copyfile(source/name,f)
    check("product_package_only", expected==manifest(target) and 'df5c19bee38690cb444c5b65d46e9a7bc4d46d777b2608b4f622713b217e6121' in expected.values()
          and not (target/'.handoff').exists() and not (target/'tests').exists(),
          sha256=sha(json.dumps(expected,sort_keys=True,separators=(',',':')).encode()),sources=expected)
    vol=C.WinDLL('kernel32',use_last_error=True).GetVolumeInformationW
    vol.restype=W.BOOL
    vol.argtypes=[W.LPCWSTR,W.LPWSTR,W.DWORD,W.LPVOID,W.LPVOID,W.LPVOID,W.LPWSTR,W.DWORD]
    fs=C.create_unicode_buffer(64)
    check('windows',vol(target.anchor,None,0,None,None,None,fs,64) and fs.value=='NTFS',
          fs=fs.value,build=sys.getwindowsversion().build,python=sys.version,sqlite=sqlite3.sqlite_version)
    sys.path.insert(0,str(target))
    import distillflow
    check('import',Path(distillflow.__file__).resolve().parent==target/'distillflow')

events=Counter()
def trace(sql):
    query=' '.join(sql.lower().split())
    if 'join artifact a' in query: events['state_blob']+=1
    if query.startswith('select data from payloads'): events['blob_fetch']+=1
    if query.startswith(('insert ','update ','delete ','create ','drop ','alter ','replace ')): events['write']+=1
    if query.startswith('pragma integrity_check'): events['integrity_check']+=1

def hook(event,args):
    if event=='sqlite3.connect/handle':
        events['connections']+=1
sys.addaudithook(hook)

def profile(frame,event,arg):
    if event=='call' and frame.f_globals.get('__name__')=='distillflow._file_personal_r30':
        name=frame.f_code.co_name
        if name in ('read_source','audit','append_delivery'):
            events[name]+=1
        if name=='audit':
            frame.f_locals['db'].set_trace_callback(trace)
        if name=='execute':
            events[frame.f_locals['args'].command]+=1

@contextmanager
def observe():
    events.clear()
    sys.setprofile(profile)
    try:
        yield
    finally:
        sys.setprofile(None)

def clean():
    return not any(events[name] for name in ('write','deliver','admit','read_source','append_delivery'))

def deliver(files,base,b):
    source=base/(uuid.uuid4().hex+'.py')
    source.write_bytes(b)
    grant=files.approve_new(source,sha256=sha(b),length=len(b))
    proof=files.deliver(grant)
    source.unlink()
    return proof

def verify_sql(pin,proof,b):
    cn=sqlite3.connect(Path(pin.database).as_uri()+'?mode=ro',uri=True)
    try:
        row=cn.execute("SELECT p.data,c.body,c.checksum FROM payloads p JOIN receipts c USING(task) WHERE p.task=?",(proof['task'],)).fetchone()
        assert row and row[0]==b and sha(row[0])==proof['expected_sha256']
        assert json.loads(row[1])==proof['receipt'] and sha(row[1].encode())==row[2]==proof['receipt_sha256']
    finally:
        cn.close()

def held(files,base):
    from distillflow import FilePersonalError
    path=base/'wrong.py'
    path.write_bytes(b'xx')
    grant=files.approve_new(path,sha256=sha(b'yy'),length=2)
    try:
        files.deliver(grant)
    except FilePersonalError as e:
        assert e.status=='HOLD'
    else:
        raise AssertionError('invalid_hash')
    path.unlink()
    return files.reconcile(grant.task)

def prep(base):
    from distillflow import FilePersonal, FileMode, FileInstallation
    scope=dict(principal_id='ir', project_id='r32')
    primary=FilePersonal.initialize(base/'r32.p30db',**scope)
    foreign=FilePersonal.initialize(base/'foreign.p30db',principal_id='ir',project_id='elsewhere')
    before=b'import pkg.helper\r\nfrom .helper import X\r\nclass Core:\r\n    pass\r\n'
    after=before.replace(b'pass',b'x = 42')+b'# \xe4\xb8\xad\n'
    broken=b'class Broken(:\n'
    other=b'# '+b'x'*9000+b'\n'
    b0,b1,b2,b3=[deliver(primary,base,b) for b in (before, after, broken, other)]
    helper=b'X = 1\nraise RuntimeError("lookup must never execute this")\n'
    b4=deliver(primary,base,helper)
    elsewhere=deliver(foreign,base,after)
    hold=held(primary,base)
    unknown=primary.reconcile('p30:'+str(uuid.uuid4()))
    assert unknown['status']=='UNKNOWN' and hold['status']=='HOLD'
    pin=FileInstallation(**json.loads(json.dumps(asdict(primary.installation))))
    recovery=FilePersonal(pin,mode=FileMode.RECOVERY,**scope)
    for d,b in zip((b0,b1,b2,b3),(before,after,broken,other)):
        verify_sql(pin,d,b)
    db=Path(pin.database)
    initial=sha(db.read_bytes())
    with observe():
        raw=recovery.read(b1)
    check('audit_calibration',raw==after and clean() and events['blob_fetch']==5 and events['audit']==1,
          events=dict(events),selected_bytes=len(after),all_record_bytes=sum(map(len,(before,after,broken,other,helper))))
    local(base,scope,primary,recovery,before,after,broken,b0,b1,b2,b3,elsewhere,hold,unknown,helper,b4)
    run(base,scope,primary,recovery,before,after,broken,b0,b1,b2,b3,elsewhere,hold,unknown)
    check('no_custody_changes',sha(db.read_bytes())==initial and primary.reconcile(unknown['task'])==unknown
          and primary.reconcile(hold['task'])==hold and not list(base.glob('*.py')))

def run(base, scope, primary, recovery, before, after, broken, b0, b1, b2, b3, elsewhere, hold, unknown):
    from distillflow import PersonalContext, FilePersonalError
    from distillflow.state import State, StateError, Session, FixtureAuthority
    fs=FixtureAuthority()
    session=Session(**scope)
    other=Session('ir','elsewhere')
    fs.set_grant(session,read=True,write=True)
    fs.set_grant(other,read=True,write=True)
    path=base/'state.db'
    state=State(path,fs,create=True)
    label='src/core.py'
    bad='src/broken.py'
    entries={label:dict(current=b1,previous=b0),bad:dict(current=b2)}
    logical=sum(map(len,(before,after,broken)))
    def select(e=entries,files=primary,s=session,id='w06-1',rev=0):
        return PersonalContext.select(state,s,files,request_id=id,expected_revision=rev,entries=e)
    def denied(case,call):
        with observe():
            try:
                result=call()
            except (ValueError,StateError,FilePersonalError) as exc:
                reason=type(exc).__name__
            else:
                reason=result.get('status') if type(result) is dict else 'ALLOWED'
        check(case,reason not in ('ALLOWED','MATCH','COMMITTED') and clean()
              and not events['audit'] and not events['state_blob'],reason=reason,events=dict(events))
    def limits(reply,expected):
        return (reply['status']==expected and reply['authorization']=='synthetic_fixture_only'
                and reply['retry'] is False and reply['measurement_qualified'] is False
                and reply['coverage_elsewhere']=='UNKNOWN' and reply['LogBuffersLost'] is None
                and reply['physical_io_bytes'] is None and reply['provider_tokens'] is None and
                reply['cost'] is None and reply['model_called'] is False)
    try:
        state.create_project(session)
        state.create_project(other)
        state._db.set_trace_callback(trace)
        denied('scope_other',lambda:select(s=other))
        denied('scope_later_foreign',lambda:select(dict(entries,z=dict(current=elsewhere))))
        denied('scope_file_recovery',lambda:select(files=recovery))
        denied('history_hold',lambda:select({label:dict(current=hold)}))
        denied('history_unknown',lambda:select({label:dict(current=unknown)}))
        denied('scope_too_large',lambda:select({label:dict(current=b3)}))
        denied('scope_label_collision',lambda:select({label:dict(current=b2),label.upper():dict(current=b1)}))
        denied('scope_too_many',lambda:select({str(n):dict(current=b1) for n in range(9)}))
        ctx=select()
        denied('attach_lacks_scope',lambda:ctx.attach(state,other,primary))
        denied('attach_recovery',lambda:ctx.attach(state,session,recovery))
        fs.set_grant(session,read=True,write=False)
        denied('attach_revoked',lambda:ctx.attach(state,session,primary))
        denied('select_no_write',select)
        fs.set_grant(session,read=False,write=True)
        denied('select_no_read',select)
        fs.set_grant(session,read=True,write=True)
        with observe():
            ctx=select()
        check('select_metadata',not events['audit'] and clean(),events=dict(events))
        saved=ctx.manifest
        with observe():
            first=ctx.attach(state,session,primary)
        check('attach_bounded',limits(first,'COMMITTED') and first['manifest_sha256']==sha(saved)
              and first['selected_logical_bytes']==logical and not events['read_source']
              and not events['admit'] and not events['deliver'],events=dict(events),logical=logical)
        key=first['artifact_id']
        dbrow=state._db.execute('SELECT digest,bytes,retention_class FROM artifact WHERE project=? AND id=?',
                               (session.project_id,key)).fetchone()
        raw=saved+b'\n'+broken+after+before
        check('state_independent_sql',dbrow==(sha(raw),raw,'synthetic_local_only'),artifact_length=len(raw))
        state.close()
        state=State(path,fs)
        state._db.set_trace_callback(trace)
        ctx=PersonalContext(saved)
        denied('duplicate_after_restart',lambda:ctx.attach(state,session,primary))
        denied('cross_project_read',lambda:ctx.read(state,other,label))
        with observe():
            reply=ctx.reconcile(state,session)
        check('lost_response_readonly',reply==first and clean() and not events['audit'] and events['state_blob']==1,
              events=dict(events))
        with observe():
            filehit=ctx.find(state,session,label=label)
            sym=ctx.find(state,session,symbol='Core')
            dep=ctx.find(state,session,imported='.helper')
            change=ctx.diff(state,session,label)
            old=ctx.read(state,session,label,version='previous')
            new=ctx.read(state,session,label)
            unseen=ctx.find(state,session,symbol='Missing')
            unselected=ctx.read(state,session,'else.py')
            unsup=ctx.find(state,session,label=bad,symbol='Broken')
            nodiff=ctx.diff(state,session,bad)
        check('four_locators',all(limits(r,'MATCH') and len(r['rows'])==1 and r['rows'][0]['label']==label
              for r in (filehit,sym,dep)) and limits(change,'MATCH') and clean() and not events['audit'],
              events=dict(events))
        check('declarations',sym['rows'][0]['declarations']==dict(symbols=[('Core',3,4)],imports=[('pkg.helper',1),('.helper',2)]))
        ch=change['change']
        p,q=ch['previous']
        u,v=ch['current']
        check('original_byte_diff',before[:p]+after[u:v]+before[q:]==after and ch['changed'] and
              p==u==before.index(b'pass') and before[p:q]!=after[u:v],difference=ch)
        check('verified_original',limits(new,'MATCH') and limits(old,'MATCH') and new['data']==after and old['data']==before
              and new['logical_bytes']==len(after) and new['selected_logical_bytes']==logical and new['sha256']==sha(after))
        check('outside_scope_unknown',all(limits(r,'UNKNOWN') for r in (unselected,unseen,unsup,nodiff))
              and unsup['unknown']==[dict(label=bad,status='UNKNOWN',reason='UNPARSED')] and not unseen['rows'])
        fs.set_grant(session,read=False,write=False)
        denied('read_revoked',lambda:ctx.read(state,session,label))
        denied('reconcile_revoked',lambda:ctx.reconcile(state,session))
    finally:
        state.close()
def local(base, scope, primary, recovery, before, after, broken, b0, b1, b2, b3, elsewhere, hold, unknown, helper, b4):
    from distillflow import FileInstallation,FilePersonal,FileMode,FilePersonalError
    from distillflow.local_context import LocalContext as L,LocalEntry as E,LocalVersion as V,LocalContextError,manifest_sha256
    version=V.from_delivery
    a,b,c='src/core.py','src/broken.py','pkg/helper.py'
    pin=primary.installation
    entries=(E(a,version(b1),version(b0)),E(b,version(b2)),E(c,version(b4)))
    digest=manifest_sha256(pin,entries)
    profile='DF.W07.Q02.PERSONAL.LOCAL-CONTEXT/1.0'
    artifact=[profile,[pin.database,pin.principal_id,pin.project_id,pin.salt,pin.store],
              [[a,b1,b0],[b,b2,None],[c,b4,None]]]
    check('pinned_catalog',digest==sha(json.dumps(artifact,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')))
    def acquire(rows=entries,files=primary,retained=pin,expected=digest):
        return L.open(files,retained_installation=retained,entries=rows,expected_manifest_sha256=expected)
    def denied(case,op):
        with observe():
            try:
                op()
            except (LocalContextError,FilePersonalError) as exc:
                why=str(exc)
            else:
                why=None
        check(case,why is not None and not events['connections'] and clean(),reason=why,events=dict(events))
    denied('local_mixed',lambda:acquire(entries+(E('z.py',version(elsewhere)),)))
    denied('local_identity',lambda:acquire(retained=replace(pin,project_id='elsewhere')))
    denied('local_reverse_versions',lambda:acquire((E(a,version(b0),version(b1)),)+entries[1:]))
    denied('local_historical_hold',lambda:acquire(entries+(E('z.py',version(hold)),)))
    denied('local_historical_unknown',lambda:acquire(entries+(E('z.py',version(unknown)),)))
    denied('local_case_collision',lambda:acquire(entries+(E('src/CORE.py',version(b0)),)))
    denied('local_multiple_labels_same_task',lambda:manifest_sha256(pin,entries+(E('alt.py',version(b1)),)))
    denied('local_duplicate_pair',lambda:acquire((E(a,version(b0),version(b0)),)))
    denied('local_oversize',lambda:acquire((E(a,version(b3)),)))
    denied('local_unbounded',lambda:acquire(entries*3))
    denied('local_bad_pin',lambda:acquire(expected='f'*64))
    denied('local_nested_receipt',lambda:acquire(entries+(E('other.py',version(dict(b1,receipt=b2['receipt']))),)))
    with observe():
        ctx=acquire()
    check('local_authorized_open',clean() and events['audit'] and not events['state_blob'],
          events=dict(events),catalog_bytes=sum(map(len,(before,after,broken,helper))),
          ledger_bytes=sum(map(len,(before,after,broken,helper)))+b3['expected_bytes'])
    with observe():
        one=ctx.find(label=a)
        hits=ctx.find(symbol='Core')
        imported=ctx.find(imported='pkg.helper')
        missing=ctx.find(symbol='Missing')
        bad=ctx.find(label=b)
        no_diff=ctx.diff(c)
        delta=ctx.diff(a)
        chunk=ctx.read(a,offset=after.index(b'x = 42'),length=6)
        prev=ctx.read(a,offset=0,length=len(before),previous=True)
        normal=ctx.prefetch(a,max_bytes=len(helper))
        little=ctx.prefetch(a,max_bytes=len(helper)-1)
        invalid=ctx.prefetch(b,max_bytes=len(helper))
    check('local_four_and_ranges_memory_only',not events and all(len(r['rows'])==1 and r['rows'][0]['label']==a for r in (one,hits,imported))
          and hits['rows'][0]['symbols']==(('Core',3,4),) and imported['rows'][0]['imports']==(('pkg.helper',1),('.helper',2)),events=dict(events))
    check('local_unknowns',missing['rows']==() and missing['unparsed']==(b,)
          and bad['rows'][0]['syntax']=='UNKNOWN' and invalid['status']=='UNKNOWN_SYNTAX'
          and no_diff['status']=='UNKNOWN_NO_PREVIOUS' and missing['coverage_elsewhere']=='UNKNOWN')
    check('local_prefetch',len(normal['items'])==1 and normal['items'][0]['data']==helper
          and normal['unknown']==('.helper',) and normal['returned_context_bytes']==len(helper)
          and little['items']==() and little['omitted']==(c,) and little['returned_context_bytes']==0)
    change=delta['change']
    p,q=change['previous']
    u,v=change['current']
    check('local_byte_diff',before[:p]+after[u:v]+before[q:]==after and p==u==before.index(b'pass')
          and delta['order']=='OPERATOR_SELECTED' and delta['previous']['task']==b0['task']
          and delta['current']['task']==b1['task'],difference=change)
    check('local_exact_read',chunk['data']==b'x = 42' and chunk['returned_context_bytes']==6 and prev['data']==before
          and chunk['sha256']==sha(chunk['data']) and chunk['snapshot']['sha256']==sha(after)
          and chunk['snapshot']['receipt_sha256']==b1['receipt_sha256'] and chunk['snapshot']['snapshot_bytes']==len(after))
    check('local_measurement_limits',all(r['profile']==profile and r['manifest_sha256']==digest and
          r['coverage_elsewhere']==r['physical_io']==r['live_source_state']=='UNKNOWN'
          and r['tokens']==r['costs']=='NOT_OBSERVED' for r in (one,hits,missing,normal,chunk,delta)))
    denied('local_out_of_scope',lambda:ctx.read('else.py',offset=0,length=1))
    denied('local_bad_length',lambda:ctx.read(a,offset=len(after),length=1))
    denied('local_bool_budget',lambda:ctx.prefetch(a,max_bytes=True))
    ctx.close()
    denied('local_closed',lambda:ctx.read(a,offset=0,length=1))
    cold_pin=FileInstallation(**json.loads(json.dumps(asdict(pin))))
    cold_rows=tuple(E(row['label'],V(**row['current']),V(**row['previous']) if row['previous'] else None)
                    for row in json.loads(json.dumps([asdict(e) for e in entries])))
    with observe():
        with acquire(cold_rows,recovery,cold_pin,digest) as cold:
            again=cold.read(a,offset=0,length=len(after))
            reread=cold.diff(a)
    check('local_lost_response_recovery',clean() and again['data']==after and reread==delta
          and again['snapshot']['task']==b1['task'] and again['manifest_sha256']==digest,events=dict(events))
    denied('local_recovery_context_exit',lambda:cold.prefetch(a,max_bytes=1024))
    import subprocess
    data={'scope':scope,'pin':asdict(pin),'rows':[asdict(e) for e in entries],'digest':digest,'label':a,'n':len(after)}
    probe=subprocess.run([sys.executable,'-I','-S','-B',str(Path(__file__).resolve()),'--reopen',str(base)],
                         input=json.dumps(data).encode(),capture_output=True,timeout=15)
    report=json.loads(probe.stdout) if probe.returncode==0 else {}
    check('new_process_pin_recovery',probe.returncode==0 and report.get('sha256')==sha(after) and report.get('same_task')==b1['task']
          and report.get('count')==len(after) and report.get('unchanged') and report.get('clean') and report.get('no_source')
          and report.get('independent'),exit=probe.returncode,events=report.get('events'))

def reopen():
    base=Path(sys.argv[2]).resolve(strict=True)
    sys.path.insert(0,str(base))
    from distillflow import FilePersonal, FileInstallation, FileMode, LocalContext
    from distillflow.local_context import LocalVersion,LocalEntry
    data=json.load(sys.stdin)
    pin=FileInstallation(**data['pin'])
    db=Path(pin.database)
    assert db.parent==base
    initial=sha(db.read_bytes())
    rows=tuple(LocalEntry(e['label'],LocalVersion(**e['current']),LocalVersion(**e['previous']) if e['previous'] else None) for e in data['rows'])
    with observe():
        store=FilePersonal(pin,mode=FileMode.RECOVERY,**data['scope'])
        with LocalContext.open(store,retained_installation=pin,entries=rows,expected_manifest_sha256=data['digest']) as c:
            out=c.read(data['label'],offset=0,length=data['n'])
    print(json.dumps(dict(sha256=sha(out['data']),count=len(out['data']),same_task=out['snapshot']['task'],events=dict(events),
                          unchanged=initial==sha(db.read_bytes()),clean=clean(),no_source=not list(base.glob('*.py')),
                          independent=not (base/'state.db').exists() and not (base/'.handoff').exists())))

if __name__=='__main__':
    if sys.argv[1]=='--reopen':
        reopen()
        raise SystemExit(0)
    with tempfile.TemporaryDirectory(prefix='IR32-',dir=str(Path(__file__).resolve().parent)) as tmp:
        base=Path(tmp)
        stage(base)
        prep(base)

