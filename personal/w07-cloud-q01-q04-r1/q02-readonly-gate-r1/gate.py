"""Bounded Q02 evidence recheck. Python 3.10+, no network, trace or admission side effects.
Run: python -IB gate.py <archive-root>. Use exact LF Git blobs, not CRLF checkout conversions.
Pass --test before the root to run in-memory negative controls after real readback.
A valid diagnostic record never authorizes collection or identifies the internal decoder handle.
"""
from pathlib import Path
from hashlib import sha256
import json, re, stat, sys
BASE = '734cecfc9c6afb19182db85d9bf79d916351d578'
P = 'personal/w07-cloud-q01-q04-r1/'
W = '.github/workflows/df-personal-q02-'
FILES = {
    P+'q02-kernel-metadata-r1/receipt.json':'472ef222ee8fe72178b14128d4b09fbf2089fa26c5d44794fb44fedf49c69226',
    W+'kernel-metadata-r1.yml':'d2bbd0cef700521bcb71d00ac5c936757a43cfe2871baade2e5847cfb732dc3f',
    P+'q02-held-etl-receipt-r1.json':'4aea3c5d7a535d41b36fb2a4d99e4645fdcc6fd7a3a103dc6c210bdcc712badb',
    W+'custody-r1.yml':'1d534fb834b6e0268f70503b473b550ba3e6b1affcdad3b1d58ae8cef5d49468'
}
def need(ok,reason):
    if not ok: raise ValueError(reason)
def digest(b): return sha256(b).hexdigest()
def file(root,name):
    p=root
    for part in Path(name).parts:
        p=p/part
        info=p.lstat()
        need(not stat.S_ISLNK(info.st_mode) and not getattr(info,'st_file_attributes',0)&1024,'link')
    need(stat.S_ISREG(info.st_mode) and info.st_size<=65536,'not a small file')
    with p.open('rb') as f: return f.read(65537)
def source(workflow):
    # This is not a general YAML or PowerShell parser. Only the pinned templates are allowed.
    b=workflow.rsplit(b"            @'\n",1)[1].split(b"\n          '@ | Set-Content probe.cpp -Encoding ascii",1)[0]
    lines=b.split(b'\n')
    need(all(l.startswith(b' '*10) and l.isascii() for l in lines),'source-template')
    return digest(b''.join(l[10:]+b'\r\n' for l in lines)).upper()
def schema(lines):
    need(len(lines)==3 and lines[:2]==['event_code=0 filter_code=0','manifest_filter_count=0'],'metadata')
    m=re.fullmatch(r'event_count=(\d+) listed=(\d+) id_version=([0-9:,]+)',lines[2])
    need(m is not None,'syntax')
    ids=m[3].split(',')
    need(int(m[1])==int(m[2])==len(ids)==len(set(ids))==43,'count')
    expected={str(i)+':0' for i in range(10,31)}|{str(i)+':1' for i in range(12,35) if i!=24}
    need(set(ids)==expected,'descriptor')
    return len(ids),len({x.split(':')[0] for x in ids})
def held(r):
    need(r['path_checks']==['before_open','in_event_callback','after_close'],'path_sequence')
    need(r['etl_access']=='path_based' and r['consumer_handle_identity']=='unverified','consumer')
    need(r['kernel_file_io']==r['independent_custody']==r['kernel_trace']=='not_run','scope')
    need(r['original_sha256_stable'] is True and r['original_file_id_stable'] is True and
         r['same_digest_twin']=='rejected_different_id' and r['positive_controls']==2 and
         r['write_open']==r['delete_open']=='sharing_violation','guard')
    lines=r['diagnostics']
    need(lines[5]=='stop=0 unregister=0' and len(lines)==10,'stop')
    m=re.fullmatch('stop_mode=133121 events_lost=0 file_lost=0 rt_lost=0 buffers=([1-9][0-9]*)',lines[6])
    need(m and lines[8]=='process=0 close=0 seen=1 exact=1 header_mode=133121 header_buffers='+m[1]+
         ' header_events_lost=0 header_buffers_lost=0','loss_or_header')
    n=re.fullmatch('same_input=1 distinct_etl=1 bytes=([0-9]+) handles_closed=1 path_at_event=1 path_after=1 held_post=1 sha256_stable=1',lines[9])
    need(n and 0<int(n[1])<=2097152,'size')
    return int(n[1])
def check(blobs):
    need(len(blobs)==4 and all(digest(x)==h for x,h in zip(blobs,FILES.values())),'archive_pin')
    records=[]
    for body,workflow in ((blobs[0],blobs[1]),(blobs[2],blobs[3])):
        b=json.loads(body)
        r=b['receipt']
        need(r['sha']==b['tested_commit'] and b['run_url'].endswith('/runs/'+r['run']) and
             r['source_sha256']==source(workflow) and r['code']==0 and r['cleanup']=='workdir_absent','pair')
        records.append(r)
    m,c=records
    need(m['guid']=='EDD08927-9CC4-4E65-B970-C2560FB5C289' and m['capture']=='not_run' and m['run']!=c['run'],'provider')
    count,distinct=schema(m['diagnostics'])
    n=held(c)
    return dict(archive_ref=BASE, mode='offline_recheck_only', hashes=FILES,
        runs=[r['run'] for r in records], cpp_sha256_matched=[r['source_sha256'] for r in records],
        metadata_id_version_pairs=count,distinct_event_ids=distinct,manifest_filters_reported=0,
        provider_source_scope_verified=False, same_attempt=False, kernel_capture='not_run',
        etl_bytes_reported=n,etl_path_observations=3,etl_raw_bytes_reread=False,
        direct_consumer_handle='unverified',diagnostic='pinned_pair_valid_not_joinable')
def negatives(blobs):
    import copy
    m=json.loads(blobs[0])['receipt']['diagnostics']
    r=json.loads(blobs[2])['receipt']
    checks=[]
    def reject(fn,x,label):
        try: fn(x)
        except ValueError: checks.append(label); return
        raise AssertionError(label)
    for i in range(4):
        a=list(blobs); a[i]+=b'\n'; reject(check,a,'changed_blob_'+str(i))
    reject(check,blobs[2:]+blobs[:2],'mixed_roles')
    for a,b in [('listed=43','listed=42'),('10:0','11:0'),('12:1','24:1'),('manifest_filter_count=0','manifest_filter_count=1'),('filter_code=0','filter_code=2')]:
        reject(schema,[v.replace(a,b) for v in m],a)
    for k,v in [('path_checks',r['path_checks'][:2]),('etl_access','by_handle'),('consumer_handle_identity','verified'),('kernel_file_io','pass'),('same_digest_twin','accepted'),('original_file_id_stable',1),('positive_controls',0)]:
        reject(held,dict(r,**{k:v}),k)
    for idx,a,b in [(5,'stop=0','stop=1'),(6,'buffers=2','buffers=3'),(6,'file_lost=0','file_lost=1'),(9,'bytes=32768','bytes=2097153'),(8,'exact=1','exact=2')]:
        v=copy.deepcopy(r); v['diagnostics'][idx]=v['diagnostics'][idx].replace(a,b)
        reject(held,v,a)
    return checks
def main(args):
    result=dict(status='HOLD_SOURCE_SCOPE',allow_capture=False,qualified=False,personal_acceptance=False,formal_acceptance=False)
    try:
        need(len(args)==1 or len(args)==2 and args[0]=='--test','args')
        blobs=[file(Path(args[-1]),f) for f in FILES]
        result.update(check(blobs))
        if len(args)==2: result.update(synthetic_rejections=negatives(blobs))
    except (OSError,ValueError,KeyError,IndexError,TypeError,AssertionError):
        print(json.dumps(dict(result,diagnostic='invalid_or_incomplete'))); return 2
    print(json.dumps(result,sort_keys=True,indent=2)); return 0
if __name__=='__main__': raise SystemExit(main(sys.argv[1:]))
