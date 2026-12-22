"""Trusted offline recovery of encrypted synthetic audit only. No generated code executed."""
import json,hashlib,io,os,re,sqlite3,stat,sys,zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from seal_audit import unseal,allowed,C,h,CAP
U=100_000_000;RESERVE=216_268_800;MAX_INPUT=1_048_576;MAX_OUTPUT=8192
def need(ok):
    if not ok:raise RuntimeError('HOLD_AUDIT_VERIFY')
def decode(raw):
    def no_dupes(pairs):
        x=dict(pairs);need(len(x)==len(pairs));return x
    return json.loads(raw,object_pairs_hook=no_dupes,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('constant')))
def recover(cipher,dest,key,trigger,fixture):
    raw=unseal(cipher,key,trigger,fixture)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members=z.infolist();names=[f.filename for f in members]
        need(len(names)==len(set(names)) and 1<=len(names)<=1601 and 'manifest.json' in names and all(n=='manifest.json' or allowed(n) for n in names))
        need(all(not f.is_dir() and f.compress_type==zipfile.ZIP_STORED and 0<=f.file_size<=2*1024*1024 and f.compress_size==f.file_size for f in members) and sum(f.file_size for f in members)<=514*1024*1024)
        manifest=decode(z.read('manifest.json'))
        need(type(manifest)is dict and set(manifest)=={'schema','files'} and manifest['schema']=='DF-LONG-AUDIT-MANIFEST/1' and type(manifest['files'])is dict and set(manifest['files'])==set(names)-{'manifest.json'})
        # Validate every canonical name and digest before creating or writing any file.
        for n,r in manifest['files'].items():
            need(allowed(n) and type(r)is dict and set(r)=={'size','sha256'} and type(r['size'])is int and 0<=r['size']<=2*1024*1024 and type(r['sha256'])is str and re.fullmatch('[a-f0-9]{64}',r['sha256']))
            b=z.read(n);need(r=={'size':len(b),'sha256':h(b)})
        need(not dest.exists() and not dest.is_symlink() and dest.parent.is_dir() and dest.parent.resolve()==dest.parent.absolute())
        dest.mkdir(mode=0o700)
        owned=dest.resolve()
        for n,r in manifest['files'].items():
            b=z.read(n);need(r=={'size':len(b),'sha256':h(b)})
            p=dest/n;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            need(p.parent.resolve().is_relative_to(owned) and not p.is_symlink())
            with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:need(f.write(b)==len(b))
    return manifest
def verify(root,trigger,run_id=None,*,expected_mode="paid"):
    need(expected_mode in ("paid","dummy"))
    p=root/'ledger/ledger.sqlite';need(p.is_file());a=root/'engine/private-audit'
    # This is trusted parent accounting DB, never candidate database.
    db=sqlite3.connect(p.absolute().as_uri()+'?mode=ro',uri=True)
    try:
        occurrence,cap=db.execute('SELECT occurrence,cap FROM config').fetchone();need(cap<=100*U)
        if run_id is not None:need(type(run_id)is int and run_id>0 and occurrence==h((trigger+':'+str(run_id)).encode()))
        rows=db.execute('SELECT a.id,a.lane,a.stage,a.request_sha,a.reserve,a.start_ns,r.status,r.usage,r.estimate,r.model,r.fingerprint,r.response_sha,r.elapsed_ns,r.disposition FROM attempts a LEFT JOIN receipts r ON a.id=r.id ORDER BY a.id').fetchall()
    finally:db.close()
    lane={k:dict(attempts=0,complete=0,unknown=0,tokens=0,prompt_hit=0,prompt_miss=0,completion=0,peak_estimate_units=0,obligation_units=0,provider_elapsed_ns=0,metered_truncated=0) for k in ('BASELINE','TREATMENT')}
    seen=set();fps=set();last_ns=0;counts={};all_known=True;total=0
    for i,row in enumerate(rows,1):
        ident,l,s,request,reserve,start,status,usage,cost,model,fp,response,elapsed,disposition=row
        need(ident==i and l in lane and 1<=s<=4 and reserve==RESERVE and (l,request) not in seen and start>=last_ns and all_known)
        seen.add((l,request));counts[l,s]=counts.get((l,s),0)+1;need(counts[l,s]<=15 and len(rows)<=120);last_ns=start
        need(total+reserve<=cap)
        r=lane[l];r['attempts']+=1
        req=a/f'{i:03d}-request.json'
        if req.exists():
            b=req.read_bytes();need(h(b)==request);q=decode(b)
            need(q.get('model')=='deepseek-flash' and q.get('max_tokens')==MAX_OUTPUT and q.get('thinking')=={'type':'disabled'} and q.get('stream') is False)
        elif status=='COMPLETE':need(False)
        if status!='COMPLETE':
            need(status in (None,'UNKNOWN'));all_known=False;r['unknown']+=1;r['obligation_units']+=reserve;total+=reserve;continue
        raw=(a/f'{i:03d}-response.json').read_bytes();need(h(raw)==response and model=='deepseek-flash' and type(elapsed)is int and elapsed>=0)
        e=decode(raw);u=decode(usage);need(e['model']==model and e['system_fingerprint']==fp and all(e['usage'][k]==v for k,v in u.items()))
        keys={'prompt_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens','completion_tokens','total_tokens'}
        need(set(u)==keys and all(type(v)is int and v>=0 for v in u.values()) and u['prompt_tokens']==u['prompt_cache_hit_tokens']+u['prompt_cache_miss_tokens']<=MAX_INPUT and u['total_tokens']==u['prompt_tokens']+u['completion_tokens'] and u['completion_tokens']<=MAX_OUTPUT)
        estimate=u['prompt_cache_hit_tokens']*4+u['prompt_cache_miss_tokens']*200+u['completion_tokens']*800
        need(estimate==cost and cost<=reserve);fps.add(fp);need(len(fps)==1)
        need(disposition in ('USABLE','METERED_TRUNCATED'))
        if disposition=='METERED_TRUNCATED':
            need(e['choices'][0]['finish_reason']=='length' and u['completion_tokens']==MAX_OUTPUT and not list(a.glob(f'{i:03d}-tool-*')))
            need((a/f'{i:03d}-truncated.json').is_file());r['metered_truncated']+=1
        else:need(e['choices'][0]['finish_reason'] in ('stop','tool_calls'))
        r['complete']+=1;r['tokens']+=u['total_tokens'];r['prompt_hit']+=u['prompt_cache_hit_tokens'];r['prompt_miss']+=u['prompt_cache_miss_tokens'];r['completion']+=u['completion_tokens'];r['peak_estimate_units']+=estimate;r['obligation_units']+=estimate;r['provider_elapsed_ns']+=elapsed;total+=estimate
    need(total<=cap)
    report=decode((root/'report.json').read_bytes()) if (root/'report.json').exists() else None
    final={};stages=[]
    if report:
        need(report['trigger']==trigger and report['mode']==expected_mode and report['ledger']['occurrence']==occurrence and report['ledger']['attempts']==len(rows) and report['ledger']['conservative_obligation_units']==total)
        stages=report['summary']['reports'];need(len(stages)<=8)
        order=[(l,s) for s in range(1,5) for l in (('BASELINE','TREATMENT') if s%2 else ('TREATMENT','BASELINE'))]
        for x,(l,s) in zip(stages,order):
            need((x['lane'],x['stage'])==(l,s) and x['calls']==counts.get((l,s),0))
            ck=decode((a/f'{l}-{s}-checkpoint.json').read_bytes());need(ck['report']==x)
            for name,pin in x['source_hashes'].items():
                f=a/f'{l}-{s}-source-{name}';need(allowed('engine/private-audit/'+f.name) and h(f.read_bytes())==pin)
            if s==4:final[l]=x['source_hashes']
    return dict(schema='DF-LONG-RECOVERED-AUDIT/1',trigger=trigger,occurrence=occurrence,cap_units=cap,attempts=len(rows),known_usage_complete=all_known,lanes=lane,obligation_units=total,actual_billed_cny=None,public_stage_reports=stages,final_hashes=final,formal_quality=False,automatic_retry=False)
if __name__=='__main__':
    try:
        cipher=Path(sys.argv[1]).read_bytes();dest=Path(sys.argv[2]);trigger=sys.argv[3];fixture=sys.argv[4];run_id=int(sys.argv[5])
        key=bytes.fromhex(Path('/workspace/shared/df-long-private/transfer-key').read_text())
        recover(cipher,dest,key,trigger,fixture)
        report=verify(dest,trigger,run_id);out=dest.parent/'verified-report.json'
        with os.fdopen(os.open(out,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:f.write(C(report))
        print('DF_LONG_AUTHENTICATED_AUDIT_AND_ACCOUNTING_VERIFIED')
    except Exception as exc:
        print('DF_LONG_RECOVERY_HOLD '+type(exc).__name__,file=sys.stderr);sys.exit(2)
