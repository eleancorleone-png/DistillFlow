"""Bounded compatibility witness using exact existing P100/P165 packages.

Synthetic, fresh fixtures only; no automatic migration of any real workspace.
The source remains intact; the copy is not independent custody.
"""
import base64, hashlib, json, os, pathlib, sqlite3, subprocess, sys, tempfile, zipfile
from contextlib import closing
P100=pathlib.Path('/workspace/shared/df-p100-Sn0Ott')
P165=pathlib.Path('/workspace/shared/df-p165-kit/p165-final.zip')
P100_SHA='598bb95babff766448a1ea2c7faa149e39b18ed5c402c2c0aa48e9bea97a2381'
P165_SHA='1865adf3dcd2a795987f62b475453816cf1effaf8ad89ae6ab7697aa07931a0d'
HOST_SHA='fce72f8bf72ee65816a0593bbecd38b5719326714dafda4463013709431e939b'
CONT_SHA='2eaee5742aef20111f5bb33f69ed8cf6885d1e5e886c727025073a99d6cba01a'
STORE_SHA='51b888a785c0ef008a64931d81d519f9d6c8cc6b0ce95ee7a527a5e4610afe18'
ROOTS={'entry.py','SOURCE-PROVENANCE.json','v16.py','v16_cli.py','storage.py','read_many.py','read_text.py'}
def h(b):return hashlib.sha256(b).hexdigest()
def c(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)+'\n').encode()
def need(x):
    if not x:raise RuntimeError('HOLD_BRIDGE')
def ref(b):return {'sha256':h(b),'size':len(b)}
def row(b):return dict(ref(b),body_base64=base64.b64encode(b).decode())
def install(dest):
    need(h(P165.read_bytes())==P165_SHA)
    dest.mkdir(mode=0o700)
    with zipfile.ZipFile(P165) as z:
        names=z.namelist();need(len(names)==len(ROOTS) and set(names)==ROOTS)
        for n in names:
            with (dest/n).open('xb') as f:need(f.write(z.read(n))==z.getinfo(n).file_size)
    manifest=json.loads((dest/'SOURCE-PROVENANCE.json').read_bytes())
    need(set(manifest['members'])==ROOTS-{'SOURCE-PROVENANCE.json'})
    need(all(h((dest/n).read_bytes())==pin for n,pin in manifest['members'].items()))
def main():
    need(os.geteuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    for n,pin in [('p100.zip',P100_SHA),('host.py',HOST_SHA),('continuity.py',CONT_SHA),('storage.py',STORE_SHA)]:
        need(h((P100/n).read_bytes())==pin)
    # Existing host modules are trusted, pinned local research assets.
    sys.path.insert(0,str(P100))
    from host import fixture,call,verify
    from storage import Store
    with tempfile.TemporaryDirectory(prefix='df166-') as tmp:
        root=pathlib.Path(tmp)
        project='a'*64
        one=dict(decision=b'synthetic first decision',evidence=b'unchanged evidence',policy=b'unchanged policy')
        two=dict(one,decision='synthetic second decision 中文'.encode())
        seat,req,full,_=fixture(root/'legacy',project,one,two,'FULL')
        old_check=verify(seat)
        olddb=seat/'tools/archive/private.sqlite'
        old_hash=h(olddb.read_bytes())
        selected=call(seat,req)
        need(selected.returncode==0 and not selected.stderr and selected.stdout==full)
        legacy=json.loads(selected.stdout)
        old_meter=json.loads((seat/'meter-receipt.json').read_bytes())['meter']
        need(old_meter['status']=='NORMAL_COMPLETE' and old_meter['launch_count']==1)
        old_source=Store(olddb.parent);initial=old_source.checkpoint()
        # Preserve legacy CAS bytes in a fresh copy, no modification of the source.
        target=root/'versioned'
        copied=old_source.backup(target);need(copied==initial)
        installed=root/'installed';install(installed)
        entry=installed/'entry.py'
        def invoke(op,q,rc=0):
            p=subprocess.run([sys.executable,'-I','-S','-B',str(entry),op,str(target)],input=c(q),cwd=root,capture_output=True,timeout=20)
            need(p.returncode==rc and not p.stderr)
            value=json.loads(p.stdout)
            if rc==2:need(value=={'status':'DENIED'})
            return value
        # Old store schema is not silently interpreted as v16 history.
        invoke('read',dict(checkpoint=initial,project=project,selection={'type':'CURRENT'},roles=['decision']),2)
        cp=initial;tip=None;mapping=[]
        for n,key in [(1,'previous'),(2,'current')]:
            m=legacy[key];need(m['project']==project and m['version']==n)
            roles={}
            for name,claim in m['roles'].items():
                body=legacy['contents'][claim['sha256']].encode()
                need(ref(body)==claim);roles[name]=row(body)
            q=dict(checkpoint=cp,project=project,version=n,expected_tip=tip,operation_id=h(f'p166-{n}'.encode())[:32],roles=roles)
            result=invoke('commit',q);tip=result['manifest'];cp=result['checkpoint']
            old_manifest_ref=ref(c(m))
            mapping.append({'version':n,'legacy_manifest':old_manifest_ref,'versioned_manifest':tip})
            need(old_manifest_ref!=tip)
            need(invoke('verify',dict(checkpoint=cp,project=project,version=n,operation_id=q['operation_id'],candidate_sha256=h(c(q)),manifest=tip))['status']=='COMMITTED_VERIFIED')
        need(cp['generation']==initial['generation']+2)
        # Continue with a real third commit through P165; reuse unchanged roles.
        third=dict(two,decision=b'synthetic third decision')
        q=dict(checkpoint=cp,project=project,version=3,expected_tip=tip,operation_id=h(b'p166-3')[:32],roles={k:row(v) for k,v in third.items()})
        r=invoke('commit',q);need(r['checkpoint']['generation']==cp['generation']+2)
        cp=r['checkpoint']
        selection=dict(checkpoint=cp,project=project,selections=[{'selection':{'type':'VERSION','version':1},'roles':['decision','policy']},{'selection':{'type':'VERSION','version':2},'roles':['decision','evidence']},{'selection':{'type':'CURRENT'},'roles':['decision','policy']}])
        before=h((target/'private.sqlite').read_bytes())
        read=invoke('read-text',selection)
        need(read['status']=='READ_MANY_TEXT' and len(read['results'])==3)
        expected_manifests=[x['versioned_manifest'] for x in mapping]+[r['manifest']]
        for n,(result,want,request,manifest) in enumerate(zip(read['results'],(one,two,third),selection['selections'],expected_manifests),1):
            need(result['status']=='READ' and result['project']==project and result['version']==n and result['manifest']==manifest)
            need(set(result['roles'])==set(request['roles']))
            for name,item in result['roles'].items():
                need(item['text'].encode()==want[name] and ref(want[name])=={k:item[k] for k in ('sha256','size')})
        invoke('read-text',dict(selection,checkpoint=initial),2)
        need(h((target/'private.sqlite').read_bytes())==before)
        # Independent ordinary read-only query confirms the original CAS rows
        # in the new copy, not simply a matching self-reported checkpoint.
        def rows(db):
            with closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as conn:
                return conn.execute('SELECT seq,sha,size,tier,body FROM objects ORDER BY seq').fetchall()
        original=rows(olddb);new=rows(target/'private.sqlite')
        need(new[:len(original)]==original and h(olddb.read_bytes())==old_hash and verify(seat)==old_check)
        appended=new[len(original):];need(len(appended)==4)
        for item in appended:need(item[3]=='private' and item[1]==h(item[4]) and item[2]==len(item[4]))
        need([{'sha256':x[1],'size':x[2]} for x in appended[:2]]==expected_manifests[:2])
        need({(x[1],x[2]) for x in appended[2:]}=={(r['manifest']['sha256'],r['manifest']['size']),(h(third['decision']),len(third['decision']))})
        print('DF166_RESULT '+json.dumps({'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','p100_package':P100_SHA,'p165_package':P165_SHA,'legacy_full_occurrences':1,'legacy_rows':len(original),'new_rows':len(new),'import_added_only_manifests':2,'third_revision_added_rows':2,'old_database_unchanged':True,'exact_legacy_cas_prefix_retained':True,'selected_roles_exact':True,'old_schema_denied_without_explicit_conversion':True,'stale_checkpoint_denied':True,'old_and_new_manifest_mapping':mapping,'source_and_copy_not_independent_custody':True,'exact_new_cas_suffix_verified':True,'exact_result_version_and_manifest_verified':True},sort_keys=True),flush=True)
    print('DF166_CLEANUP_PASS',flush=True)
if __name__=='__main__':main()
