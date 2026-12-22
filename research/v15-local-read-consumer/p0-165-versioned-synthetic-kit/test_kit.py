"""Fresh private extraction; verify before entry and use only synthetic data."""
import base64,hashlib,json,os,pathlib,subprocess,sys,tempfile,zipfile
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from build import build,h
def need(x):
    if not x:raise AssertionError('HOLD_TEST')
def c(x):return (json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False)+'\n').encode()
def role(text):
    b=text.encode();return {'sha256':h(b),'size':len(b),'body_base64':base64.b64encode(b).decode()}
def main():
    with tempfile.TemporaryDirectory(prefix='df165-') as td:
        p=pathlib.Path(td);z1=p/'one.zip';z2=p/'two.zip';build(z1);build(z2)
        need(z1.read_bytes()==z2.read_bytes());package=h(z1.read_bytes())
        dest=p/'installed';dest.mkdir(mode=0o700)
        with zipfile.ZipFile(z1) as z:
            names=z.namelist();need(len(names)==len(set(names))==7 and all('/' not in n and n not in ('.','..') for n in names))
            for n in names:
                b=z.read(n)
                with (dest/n).open('xb') as f:need(f.write(b)==len(b))
        manifest=json.loads((dest/'SOURCE-PROVENANCE.json').read_bytes())
        need(set(manifest['members'])==set(names)-{'SOURCE-PROVENANCE.json'})
        need(all(h((dest/n).read_bytes())==pin for n,pin in manifest['members'].items()))
        s=p/'store';entry=dest/'entry.py'
        def call(op,q,expect=0,path=None):
            out=subprocess.run([sys.executable,'-I','-S','-B',str(entry),op,str(s if path is None else path)],input=c(q),cwd=p,capture_output=True,timeout=20)
            need(out.returncode==expect and not out.stderr)
            if expect==2:need(json.loads(out.stdout)=={'status':'DENIED'})
            if expect in (73,74,75):need(not out.stdout);return None
            return json.loads(out.stdout)
        init={'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','create':True}
        cp=call('init',init)['checkpoint'];call('init',init,2)
        occupied=p/'occupied';occupied.mkdir(mode=0o700);call('init',init,2,occupied);need(not list(occupied.iterdir()))
        project='a'*64;tip=None;originals={}
        for n in range(1,4):
            roles={k:role(f'Version {n} {k} 中文\r\n') for k in ('decision','evidence','policy')}
            q=dict(checkpoint=cp,project=project,version=n,expected_tip=tip,operation_id=h(str(n).encode())[:32],roles=roles)
            result=call('commit',q);tip=result['manifest'];cp=result['checkpoint'];originals[n]=roles
            need(call('verify',dict(checkpoint=cp,project=project,operation_id=q['operation_id'],candidate_sha256=h(c(q)),version=n,manifest=tip))['status']=='COMMITTED_VERIFIED')
        db=s/'private.sqlite';before=h(db.read_bytes())
        q=dict(checkpoint=cp,project=project,selections=[dict(selection={'type':'VERSION','version':1},roles=['decision']),dict(selection={'type':'CURRENT'},roles=['policy'])])
        b=call('read-many',q);t=call('read-text',q)
        need(b['results'][0]['roles']=={'decision':originals[1]['decision']} and b['results'][1]['roles']=={'policy':originals[3]['policy']})
        for i,n,k in [(0,1,'decision'),(1,3,'policy')]:
            need(role(t['results'][i]['roles'][k]['text'])==originals[n][k])
        call('read-text',dict(q,checkpoint=dict(cp,head='0'*64)),2)
        need(h(db.read_bytes())==before)
        # Unexpected members are denied, including import-shadow and cache names.
        extra=dest/'base64.py';extra.write_bytes(b'# synthetic extra file\n');call('read-text',q,2);extra.unlink()
        cache=dest/'__pycache__';cache.mkdir();call('read-text',q,2);cache.rmdir()
        # Tamper control: invalid member must cause fixed denial before use.
        bad=dest/'read_text.py';content=bad.read_bytes();bad.write_bytes(content+b'# changed\n')
        call('read-text',q,2);need(h(db.read_bytes())==before)
        print('DF165_RESULT '+json.dumps({'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','package_sha256':package,'package_bytes':z1.stat().st_size,'members':len(names),'deterministic':True,'fresh_extraction':True,'versions':3,'exact_read':True,'wrong_pin_denied':True,'tamper_denied':True,'extra_member_denied':True,'cache_directory_denied':True,'occupied_directory_unchanged':True,'no_overwrite':True,'read_only_db_unchanged':True},sort_keys=True),flush=True)
    print('DF165_CLEANUP_PASS',flush=True)
if __name__=='__main__':main()
