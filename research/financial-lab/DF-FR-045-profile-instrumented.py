import os,sys,json,time,hashlib,runpy,resource,platform,statistics
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
S=P.parent/'restored-fr040'
def pin(p,h):
 b=p.read_bytes();assert hashlib.sha256(b).hexdigest()==h,p.name
 return b
pin(S/'fast.py','9fc4fa6323b68107b3f6843309183bfb8e4657f1395808e8bd2da8923e08b9d3')
pin(S/'scale.py','8e6b29f881c692cd8dbd148764b319de896b1738a71594518da34f7be2d33a20')
M0=json.loads(pin(S/'manifest.json','1fedd3cb359dce398c2fd5d18ec2ca520668c87731ff50d697ed9ce6876b3e07'))
F=runpy.run_path(str(S/'fast.py')); G=runpy.run_path(str(S/'scale.py')); 
N=160; BARS=10005; B=128; C=G['COUNTERS']; sha=F['sha']; digest=F['digest']; save=F['save']
assert np.__version__=='2.3.5' and G['B']==B and M0['candidates'] and M0['source_pins']==F['PINS']
assert M0['policy']==F['POLICY'] and M0['warmup']==5
A=M0['candidates'][:10]; V=M0['variants'][:16]; assert [v['seed'] for v in V]==list(range(40000,40016))
assert len(A)==len({a['id'] for a in A})==10 and all(F['astid'](a['ast'])==a['id'] for a in A)
def build(check=False):
 variants=[]; closes=[]; opens=[]; cases=[]
 for v in V:
  r=F['rows'](v['seed'],BARS)
  assert r.shape==(BARS,8) and r.dtype==np.dtype('<i8')
  if check:
   full=F['rows'](v['seed'],100005)
   assert sha(full.tobytes(order='C'))==v['rows_sha'] and np.array_equal(full[:BARS],r)
  variants.append({**v,'rows_sha':sha(r.tobytes(order='C'))})
  closes.append(r[:,6].copy());opens.append(r[:,3].copy())
 for a in A:
  for v in variants:
   b={'schema':'DF-FR040/1','candidate':a['id'],'seed':v['seed'],'family':v['family'],'ast_sha':digest(a['ast']),'rows_sha':v['rows_sha'],'policy':F['POLICY'],'bars':BARS}
   cases.append({**b,'case_id':digest(b)})
 m={'schema':'DF-FR040-DIAGNOSTIC/1','scope':'SYNTHETIC_PROFILE_ONLY','original_manifest_sha':sha((S/'manifest.json').read_bytes()),'fast_sha':sha((S/'fast.py').read_bytes()),'scale_sha':sha((S/'scale.py').read_bytes()),'numpy':np.__version__,'bars':BARS,'warmup':5,'valid_per_case':BARS-5,'block_bars':B,'fields':list(F['FIELDS']),'bounds':F['bound'](BARS),'policy':F['POLICY'],'candidates':A,'variants':variants,'cases':cases}
 assert len(cases)==len({x['case_id'] for x in cases})==N
 return m,np.stack(closes),np.stack(opens)
def validate(r,m):
 assert r['manifest_sha']==digest(m)
 assert [x['case_id'] for x in r['cases']]==[x['case_id'] for x in m['cases']]
 assert r['bars']==BARS and r['valid_events']==N*(BARS-5) and r['warmup_events']==N*5
 assert len(r['blocks'])==(BARS+B-1)//B and sum(b['bars'] for b in r['blocks'])==BARS
 assert [b['first_bar'] for b in r['blocks']]==list(range(0,BARS,B))
 for x in r['cases']:
  assert x['bars']==BARS and x['valid']==BARS-5 and len(x['ledger_sha'])==64
  assert x['orders']==x['positive_fills']+x['zero_fill_cancels'] and x['all_cancels']==x['partial_cancels']+x['zero_fill_cancels']
  assert 0<=x['partial_cancels']<=x['positive_fills']<=x['orders']<=BARS-5
  assert 0<=x['base_lot']<=2000 and 0<=x['cash8']<=m['bounds']['max_cash8']
 assert r['total']=={k:sum(x[k] for x in r['cases']) for k in C}
def run(m,out):
 out.mkdir(mode=0o700); overall=time.monotonic_ns(); times={k:0 for k in ['generation_signals','step_counter','copy_hash','json_fsync','readback_verify']}
 t=time.monotonic_ns(); mm,c,o=build();assert mm==m
 cs=np.tile(c,(10,1));sig=np.concatenate([F['signals'](a['ast'],c,o) for a in A],axis=0);del c,o
 assert cs.shape==sig.shape==(N,BARS)
 st=F['state'](N);cnt=np.zeros((N,len(C)),np.int64);blocks=[];hashes=[hashlib.sha256() for _ in range(N)];done=0
 oldcash=st[0].copy();oldbase=st[1].copy();oldcnt=cnt.copy()
 times['generation_signals']+=time.monotonic_ns()-t
 mp=digest(m)
 step_inner_ns=0; counter_inner_ns=0
 def rec():
  r={'schema':'DF-FR040-DIAGNOSTIC/1','scope':'SYNTHETIC_PROFILE_ONLY','manifest_sha':mp,'fields':list(F['FIELDS']),'codec':'little-endian int64; block shape(case,time,field); case digest concatenated time,field bytes','bars':done,'valid_events':max(0,done-5)*N,'warmup_events':min(done,5)*N,'actual_market_data':False,'blocks':blocks.copy()}
  r['cases']=[{'case_id':z['case_id'],'bars':done,'valid':max(0,done-5),'ledger_sha':h.hexdigest(),'cash8':int(oldcash[k]),'base_lot':int(oldbase[k]),**dict(zip(C,map(int,oldcnt[k])))} for k,(z,h) in enumerate(zip(m['cases'],hashes))]
  r['total']={k:sum(x[k] for x in r['cases']) for k in C};return r
 while done<BARS:
  assert time.monotonic_ns()-overall<85_000_000_000,'deadline'
  t=time.monotonic_ns();end=min(BARS,done+B);buf=np.empty((N,end-done,len(F['FIELDS'])),dtype='<i8')
  for j in range(done,end):
   inner=time.monotonic_ns();z=F['step'](st,cs[:,j],sig[:,j]);step_inner_ns+=time.monotonic_ns()-inner
   inner=time.monotonic_ns();buf[:,j-done,:]=z
   ordered=z[:,2]!=0;filled=z[:,6]>0;partial=filled&(z[:,9]>0);zero=ordered&~filled
   cnt+=np.stack((ordered,filled,partial,zero,ordered&(z[:,9]>0),z[:,8]),axis=1);counter_inner_ns+=time.monotonic_ns()-inner
  times['step_counter']+=time.monotonic_ns()-t
  t=time.monotonic_ns();next_hashes=[h.copy() for h in hashes]
  for k in range(N):next_hashes[k].update(buf[k].tobytes(order='C'))
  blocks.append({'first_bar':done,'bars':end-done,'sha':sha(buf.tobytes(order='C'))});hashes=next_hashes;done=end
  oldcash=st[0].copy();oldbase=st[1].copy();oldcnt=cnt.copy()
  times['copy_hash']+=time.monotonic_ns()-t
  t=time.monotonic_ns();G['checkpoint'](out,rec());times['json_fsync']+=time.monotonic_ns()-t
 t=time.monotonic_ns();r=rec();save(out/'result.json',r);times['json_fsync']+=time.monotonic_ns()-t
 t=time.monotonic_ns();rb=(out/'result.json').read_bytes();read=json.loads(rb);assert read==r;validate(read,m);assert json.loads((out/'checkpoint.json').read_bytes())==read
 times['readback_verify']+=time.monotonic_ns()-t
 overall_ns=time.monotonic_ns()-overall
 result={'status':'PASS_DIAGNOSTIC_ONLY','phase_ns':times,'overall_ns':overall_ns,'unattributed_ns':overall_ns-sum(times.values()),'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'result_sha':sha(rb),'total':r['total'],'blocks':len(r['blocks']),'case_ids_sha':digest([z['case_id'] for z in r['cases']]),'block_digest_sha':digest(r['blocks']),'ledger_digest_sha':digest([z['ledger_sha'] for z in r['cases']]),'valid_events':r['valid_events'],'warmup_events':r['warmup_events']}
 result['narrow_ns']={'step_call_including_slices':step_inner_ns,'buffer_counter':counter_inner_ns,'step_counter_unattributed':times['step_counter']-step_inner_ns-counter_inner_ns};result['profiling']='CPROFILE_AND_NARROW_CLOCKS; NOT PRODUCT BENCHMARK'
 save(out/'timing.json',result);print(json.dumps(result,sort_keys=True),flush=True)
if sys.argv[1]=='prepare':
 m,_,_=build(check=True);save(P/'manifest.json',m);print(json.dumps({'manifest_sha':digest(m),'cases':len(m['cases']),'first_case_id':m['cases'][0]['case_id'],'last_case_id':m['cases'][-1]['case_id'],'unique_rows':len({v['rows_sha'] for v in m['variants']}),'script_sha':sha(Path(__file__).read_bytes())}),flush=True)
elif sys.argv[1]=='run':
 m=json.loads((P/'manifest.json').read_bytes())
 print(json.dumps({'environment':{'numpy':np.__version__,'python':sys.version.split()[0],'platform':platform.platform(),'affinity':sorted(os.sched_getaffinity(0)),'rlimit_as':resource.getrlimit(resource.RLIMIT_AS),'uid':os.getuid(),'cpu_count':os.cpu_count(),'cgroup':G['cg'](),'network_namespace':os.readlink('/proc/self/ns/net'),'cache':'fresh process, OS page cache uncontrolled'}}),flush=True)
 run(m,P/sys.argv[2])
else:raise ValueError('args')
