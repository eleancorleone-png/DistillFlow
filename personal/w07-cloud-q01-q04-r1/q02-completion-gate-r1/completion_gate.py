"""Offline Q02 verdict; python -IB completion_gate.py REPOSITORY_ROOT [--test].
Read two exact Git blobs only (LF). Never start ETW. Exit 0 = diagnostic verified,
not permission. Explicit stream cancellation never establishes natural EOF.
https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-processtrace
https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nf-evntrace-closetrace
https://learn.microsoft.com/en-us/windows/win32/api/evntrace/nc-evntrace-petw_buffer_completion_callback
"""
from pathlib import Path
from hashlib import sha256
import sys, json, copy, re, stat

ARCHIVE='89ea063f5b1358526f278496bb2db4baf8105671'
FILES={
    'personal/w07-cloud-q01-q04-r1/q02-buffer-transfer-r1/windows-receipt.json':
    '4827724941951b9b4975c801e53f8343af7ff8ec22f7550e67d4f564c6fcf23b',
    '.github/workflows/df-personal-q02-buffer-transfer-r1.yml':
    '78f7755d1d34cf8176dd02b4f827ea925e960e61b463408e0e250d551fbdf031'
}
HOLD=dict(acceptance=False, qualified=False, allow_capture=False, initial_open='path',
          internal_handle='unverified', independent_custody=False, source_scope='HOLD_SOURCE_SCOPE',
          source_file='not_witnessed', stream_end='not_witnessed', natural_stream_eof=False)

def check(ok, reason):
    if not ok: raise ValueError(reason)

def match(pattern,s):
    m=re.fullmatch(pattern,s)
    check(m,'invalid diagnostics')
    return tuple(map(int,m.groups()))

def classify(r):
    # Used on the pinned pair and on isolated in-memory negative controls only.
    out=dict(HOLD)
    check(r['scope']=='windows_cloud_q02_buffer_transfer' and r['kernel']==r['rt']==r['original_host']=='not_run'
          and r['initial_open']=='path' and r['internal_handle']=='unverified'
          and r['source_scope']=='HOLD_SOURCE_SCOPE' and r['capture']=='one_provider_ordered_buffer_copy_verified'
          and r['build']=='passed' and r['cleanup']=='workdir_absent' and type(r['code']) is int and r['code']==0
          and all(r[k] is False for k in ('independent_custody','qualified','natural_drain_claim','acceptance')),
          'scope or exit')
    d=r['diagnostics']
    check(len(d)==10 and d[:6]==['sdk_exports_verified=3','register=0','start=0','enable=0','write=0',
                                'stop=0 unregister=0'],'phases')
    n,=match(r'stop_mode=133121 events_lost=0 file_lost=0 rt_lost=0 buffers=([1-9][0-9]{0,2})',d[6])
    f,h=match(r'file_process=0 file_close=0 source_buffers=(\d+) source_seen=1 source_exact=1 header_buffers=(\d+) header_event_loss=0 header_buffer_loss=0',d[7])
    check(n==f==h and 1<=n<=128,'source counts')
    out['source_file']='process_returned_then_closed'
    sent,=match(r'submitted=(\d+) add_result=0',d[8])
    status,seen,done,stop=match(r'stream_process=(0|1223) stream_close=0 stream_buffers=(\d+) stream_seen=1 stream_exact=1 completion=(\d+) explicit_callback_stop=([01]) bad_completion=0 mismatch=0',d[9])
    check(sent==seen==done==n,'transfer counts')
    if not stop: return out  # Absence of an explicit stop is not an end-of-input witness.
    return dict(out,stream_end='explicit_callback_stop',stream_process=status,completed=done,
                order_evidence='pinned_program_checked_per_slot_sha256',raw_buffers_independently_replayed=False,
                max_copy_arena_bytes=2097152, completion_proves_stream_eof=False)

def verify(raw,workflow):
    for data,h in zip((raw,workflow),FILES.values()):
        check(sha256(data).hexdigest()==h,'archive pin')
    envelope=json.loads(raw)
    r=envelope['receipt']
    check(envelope['job_id']==151199883672 and r['run']=='49151720078'
          and r['sha']=='889999aa9630a0b2d43e19e57fbaf3bbe861a832','identity')
    text=workflow.decode('ascii').rsplit("            @'\n",1)[1].split("\n          '@ | Set-Content probe.cpp",1)[0]
    src=''.join(line[10:]+'\r\n' for line in text.splitlines())
    check(sha256(src.encode()).hexdigest().upper()==r['source_sha256'],'source')
    # Exact source pin plus ordered source landmarks, not generic code analysis.
    pos=-1
    for part in ('openFile(full','ProcessTrace(&input','CloseTrace(input','openStream(&two',
                 'for(;sent<src.count;++sent)','memcmp(sha,s.hash,32)','addBuffer(output',
                 'ProcessTrace(&output','CloseTrace(output)','completed!=sent'):
        pos=src.index(part,pos+1)
    check('memcmp(actual,s.hash,32)' in src and 's.released.exchange(true)' in src and
          'cap=2*1024*1024, slots=128' in src and 'v.stopped=true;return FALSE;' in src,'bounds')
    verdict=classify(r)
    check(verdict['stream_end']=='explicit_callback_stop','stream terminal missing')
    return dict(verdict,run=r['run'],source_sha256=r['source_sha256'],archive=ARCHIVE,inputs=FILES),r

def tests(raw,workflow,r):
    cases=[]
    def rejected(name,func,*args):
        try: func(*args)
        except ValueError:
            cases.append(name)
            return
        raise AssertionError(name)
    rejected('receipt_drift',verify,raw+b' ',workflow)
    rejected('workflow_drift',verify,raw,workflow+b' ')
    for k,v in [('internal_handle','verified'),('independent_custody',True),('natural_drain_claim',True)]:
        rejected(k,classify,dict(r,**{k:v}))
    for i,x,y in [(6,'events_lost=0','events_lost=1'),(7,'file_close=0','file_close=6'),
                  (7,'file_process=0','file_process=1223'),(7,'header_buffers=2','header_buffers=3'),
                  (8,'submitted=2','submitted=1'),(9,'completion=2','completion=1'),
                  (9,'bad_completion=0','bad_completion=1'),(9,'mismatch=0','mismatch=1')]:
        t=copy.deepcopy(r)
        t['diagnostics'][i]=t['diagnostics'][i].replace(x,y)
        rejected(x,classify,t)
    t=copy.deepcopy(r)
    d=t['diagnostics']
    d[7],d[8]=d[8],d[7]
    rejected('reordered_phases',classify,t)
    t=copy.deepcopy(r)
    t['diagnostics']=[s.replace('=2','=129') for s in r['diagnostics']]
    rejected('all_counts_129',classify,t)
    t=copy.deepcopy(r)
    t['diagnostics'][9]=t['diagnostics'][9].replace('explicit_callback_stop=1','explicit_callback_stop=0')
    v=classify(t)
    check(v['stream_end']=='not_witnessed' and not v['natural_stream_eof'],'false natural EOF')
    return dict(rejected=cases,missing_stream_end=v['stream_end'],negative_controls=len(cases)+1)

def read(root,name):
    p=root
    for part in Path(name).parts:
        p=p/part
        st=p.lstat()
        check(not stat.S_ISLNK(st.st_mode) and not getattr(st,'st_file_attributes',0)&1024,'link')
    check(stat.S_ISREG(st.st_mode) and st.st_size<=65536,'file')
    with p.open('rb') as f: return f.read(65537)

if __name__=='__main__':
    try:
        check(len(sys.argv)==2 or (len(sys.argv)==3 and sys.argv[2]=='--test'),'args')
        blobs=[read(Path(sys.argv[1]),p) for p in FILES]
        verdict,r=verify(*blobs)
        if len(sys.argv)==3: verdict['synthetic']=tests(*blobs,r)
    except (OSError,KeyError,ValueError,IndexError,TypeError,AssertionError):
        print(json.dumps(dict(HOLD,status='invalid_or_missing_input')))
        raise SystemExit(2)
    print(json.dumps(verdict,indent=2,sort_keys=True))
