
import subprocess, sys, tempfile, uuid, pathlib, json, hashlib, sqlite3, os, shutil, threading, concurrent.futures
from pathlib import Path
sku=Path(sys.argv[1])
SHA=lambda b: hashlib.sha256(b).hexdigest()
before=SHA(sku.read_bytes())
print(json.dumps({'subject':sku.name,'sha256_before':before,'build':sys.getwindowsversion().build,'python':sys.version.split()[0],'sqlite':sqlite3.sqlite_version}),flush=True)
assert before == 'df5c19bee38690cb444c5b65d46e9a7bc4d46d777b2608b4f622713b217e6121'
def run(*args):
 r=subprocess.run([sys.executable,'-I','-S','-B',str(sku),*map(str,args)], stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=24)
 return r.returncode,r.stdout,r.stderr
def check(case,cond):
 print(json.dumps({'case':case,'ok':bool(cond)}),flush=True)
 assert cond, case

import ctypes
from ctypes import wintypes as wt
kernel = ctypes.WinDLL("kernel32",use_last_error=True)
create=kernel.CreateFileW
create.argtypes=[wt.LPCWSTR,wt.DWORD,wt.DWORD,wt.LPVOID,wt.DWORD,wt.DWORD,wt.HANDLE]
create.restype=wt.HANDLE
close=kernel.CloseHandle
close.argtypes=[wt.HANDLE]
close.restype=wt.BOOL
def denied(path):
 h=create(str(path),0x80000000,0,None,3,0x80,None)
 if h is None or h==wt.HANDLE(-1).value:
  raise ctypes.WinError(ctypes.get_last_error())
 return h

with tempfile.TemporaryDirectory(prefix='DF30-IR-') as temp:
 db=Path(temp)/'alias.p30db'
 project='p30:'+str(uuid.uuid4())
 rc,out,err=run('init',db,project)
 print(json.dumps({'status':json.loads(out),'residue':db.exists(),'size':db.stat().st_size if db.exists() else None,'sidecars':sum(1 for f in db.parent.iterdir() if f!=db)}))
 print('sha_after',SHA(sku.read_bytes()))
 check('preopen_alias',json.loads(out)['reason']=='DB_ALIAS' and not db.exists() and not list(db.parent.iterdir()))
with tempfile.TemporaryDirectory(prefix='DF30-IR-', dir=sku.parent) as temp:
 root=Path(temp)
 data=bytes(range(256))*1009+b'\r\n\x1a\x00\xffend'
 digest=SHA(data)
 db=root/'ledger.sqlite'
 source=root/'original.bin'
 source.write_bytes(data)
 

 make=lambda: 'p30:'+str(uuid.uuid4())
 project=make();task=make(); reserve_task=make()
 db=root/'custody.p30db';data_orig=data;src_hash=digest
 def call(*args):
  c,stdout,stderr=run(*args)
  try:
   r=json.loads(stdout or stderr)
   assert r['measurement_qualified'] is False and r['coverage']=='UNKNOWN' and r['LogBuffersLost'] is None
   return r
  except: print(c,stdout[:200],stderr[:160]);raise
 r=call('init',db,project);print(r.get('reason','INITIAL_OK'));check('init',r['status']=='CREATED')
 pin=r['store'];prefix=(db,project,pin)
 check('reject_legacy',call('admit',*prefix,'01'*32,digest,len(data))['status']=='REJECTED')
 check('unknown_absent',call('deliver',*prefix,task,digest,len(data),source)['status']=='UNKNOWN')
 check('admitted',call('admit',*prefix,task,digest,len(data))['status']=='NEW')
 check('other_digest_rejected',call('deliver',*prefix,task,'f'*64,len(data),source)['status']=='REJECTED')
 check('new_unconsumed',call('inspect',*prefix,task)['status']=='NEW')
 def race(i):return call('deliver',*prefix,task,digest,len(data),source)['status']
 with concurrent.futures.ThreadPoolExecutor(max_workers=3) as tx:
  statuses=list(tx.map(race,range(3)))
 print(json.dumps({'race':statuses}));check('one_effect',statuses.count('DELIVERED')==1)
 check('input_preserved',SHA(source.read_bytes())==src_hash)
 receipt=call('inspect',*prefix,task);check('committed',receipt['status']=='DELIVERED')
 check('receipt_bytes',receipt['receipt']['actual_sha256']==digest and receipt['receipt']['actual_bytes']==len(data))
 check('receipt_integrity',SHA(json.dumps(receipt['receipt'],ensure_ascii=True,sort_keys=True,separators=(',',':')).encode())==receipt['receipt_sha256'])
 source.rename(root/'parked.bin')
 d0=SHA(db.read_bytes())
 for i in range(2):
  rc,b,e=run('retrieve',*prefix,task)
  check('retrieve_without_source_'+str(i),rc==0 and b==data and not e)
 check('source_not_needed_after',call('deliver',*prefix,task,digest,len(data),source).get('reason')=='ALREADY_DELIVERED')
 check('retrieval_unchanged_db',d0==SHA(db.read_bytes()))
 source=root/'parked.bin'
 check('different_new',call('admit',*prefix,reserve_task,digest,len(data))['status']=='NEW')
 h=denied(source)
 try:
  fail=call('deliver',*prefix,reserve_task,digest,len(data),source)
 finally:
  assert close(h)
 print(json.dumps({'locked':fail}))
 check('real_windows_open_refusal',fail.get('status')=='HOLD' and fail.get('reason')=='OPEN_FAILED')
 check('after_unlock_task_held',call('inspect',*prefix,reserve_task).get('state')=='RESERVED')
 check('same_task_cannot_resume',call('deliver',*prefix,reserve_task,digest,len(data),source).get('status')=='HOLD')
 rc,b,e=run('retrieve',*prefix,reserve_task)
 check('no_held_output',rc!=0 and b==b'' and json.loads(e)['status']=='HOLD')
 another=make()
 check('fresh_task_allowed',call('admit',*prefix,another,digest,len(data))['status']=='NEW' and call('deliver',*prefix,another,digest,len(data),source)['status']=='DELIVERED')
 check('separate_project',call('inspect',db,make(),pin,task)['status']=='HOLD')
 current=db.read_bytes()
 j=current.index(data[:64])
 with db.open('r+b') as f:
  f.seek(j);f.write(b'\x8f')
 rc,b,e=run('retrieve',*prefix,task)
 check('corruption_held',rc!=0 and not b and json.loads(e).get('status')=='HOLD')
 db.rename(root/'retained.p30db')
 check('absent_store_no_recreate',call('inspect',*prefix,task)['status']=='HOLD' and not db.exists())
 fresh=call('init',db,project)
 check('store_changed',fresh['status']=='CREATED' and pin!=fresh['store'])
 check('original_store_binding_after_replace',call('inspect',*prefix,task)['status']=='HOLD')
 print(json.dumps({'payload_expected':len(data),'payload_sha':SHA(data)}))

check('subject_bytes_unchanged',before==SHA(sku.read_bytes()))
with tempfile.TemporaryDirectory(prefix='DF30-IR-', dir=sku.parent) as temp:
 root=Path(temp)
 data=bytes(range(256))*1009+b'\r\n\x1a\x00\xffend'
 digest=SHA(data)
 db=root/'ledger.sqlite'
 source=root/'original.bin'
 source.write_bytes(data)
 

 make=lambda: 'p30:'+str(uuid.uuid4())
 project=make();task=make(); reserve_task=make()
 db=root/'custody.p30db';data_orig=data;src_hash=digest
 def call(*args):
  c,stdout,stderr=run(*args)
  try:
   r=json.loads(stdout or stderr)
   assert r['measurement_qualified'] is False and r['coverage']=='UNKNOWN' and r['LogBuffersLost'] is None
   return r
  except: print(c,stdout[:200],stderr[:160]);raise

 r=call('init',db,project)
 pin=r['store'];prefix=(db,project,pin)
 check('admitted',call('admit',*prefix,task,digest,len(data))['status']=='NEW')
 checkpoint=db.read_bytes()
 r1=call('deliver',*prefix,task,digest,len(data),source)
 check('first_verified_completion',r1['status']=='DELIVERED' and run('retrieve',*prefix,task)[1]==data)
 delivery1=r1['receipt']
 final_image=db.read_bytes()
 with db.open('r+b') as f:
  f.write(checkpoint);f.truncate();f.flush();os.fsync(f.fileno())
 restored=call('inspect',*prefix,task)
 print('isolated_restore',restored['status'])
 if restored.get('status')=='NEW':
  r2=call('deliver',*prefix,task,digest,len(data),source)
  assert r2['status']=='DELIVERED'
  print(json.dumps(dict(
    known_good_synthetic_db_reverted_in_place=True,
    after_restore_repeat=r2['status'],
    content_stayed_identical=run('retrieve',*prefix,task)[1]==data,
    changed_receipt=r1['receipt_sha256']!=r2['receipt_sha256'],
    changed_nonce=delivery1['reservation']!=r2['receipt']['reservation'])))

check('subject_bytes_unchanged',before==SHA(sku.read_bytes()))
