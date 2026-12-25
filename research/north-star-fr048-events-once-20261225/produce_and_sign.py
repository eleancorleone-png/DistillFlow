"""Bounded genuine M11 producer and local-only synthetic signature."""
import base64, hashlib, json, subprocess, sys, time, pathlib, datetime, os
ROOT=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'signer'))
from standardwebhooks import Webhook, __version__
assert __version__=='1.4.2'
BLOBS={"part1":"676b242b639a2dad739f118a51986ec3d1605a00","part2":"cdf51c3fc05cce8d81e5cd09b4527d4ce3b579c2","fr037":"c1b3749a13476213b684e76aca6f81b5c037fc74","fr040":"ee9f76d1d9bfac533553093d7af2c546a0c62e6c","fr041":"12c4e3e1752e407253c2b64199490f57ef10cbad","fr042":"74da61bef1201d642d95e45dac75c89b2b88d8ed","fr043":"da9c4fec20c894fcab31b58686c50be70b5608cb","fr044":"e7697d915bbaa3f2701ac75003f0bd783695add8","fr045":"9547ef0aab8429e785f0fc1ed2dde098b5eaf24f","fr046":"6ad09a187a1bd403dc9ced2ad8088229e70d9046","fr047":"c52df26fa9d1a32d30ae23f2140e380b87d78339"}
PROGRAM='ac64b6b968811e6f7e273af6171914f0ed0771081d5153147bfd006b1d436a5e'
RECEIPT='fcec3493617023a9225888162f23c6fb6aee9f6dbec95c3e1fc38a825152dc28'
PROJECTION='42b3b979b5e44c72950b6cd12cdf4fcdcde7bfb2f838d775bcc8e631643a2f19'
STATUS='PASS_SCOPED_LOCAL_STATIC_PROJECTION_AND_REUSED_MOCK_DOM'
TASK='DF-FR-M11-FR040-047-LOCAL-PROJECTION'
SUB='synthetic-m11-scope-v1'
def need(x,label):
 if not x: raise ValueError(label)
def sha(b): return hashlib.sha256(b).hexdigest()
def now(): return datetime.datetime.now(datetime.timezone.utc)
def write(path,content):
 with path.open('xb') as f:f.write(content)
def enc(obj): return json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False,ensure_ascii=False).encode()
def strict(raw):
 def pairs(xs):
  r={}
  for k,v in xs:need(k not in r,'DUPLICATE_KEY');r[k]=v
  return r
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('NONFINITE')))
def main():
 os.umask(0o077)
 workload=ROOT/'workload';workload.mkdir()
 (workload/'sources').mkdir()
 raw=(ROOT/'project-extension-v2.py').read_bytes();need(sha(raw)==PROGRAM,'PROGRAM_PIN')
 write(workload/'project-extension-v2.py',raw)
 for name,oid in BLOBS.items():
  # Local immutable Git object access only; no network, remote or prompt.
  p=subprocess.run(['git','cat-file','blob',oid],cwd=ROOT,check=True,capture_output=True,timeout=10)
  b=p.stdout;need(len(b)<=65536,'INPUT_SIZE')
  need(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid,'GIT_BLOB_PIN')
  write(workload/'sources'/name,b)
 start=now();t0=time.monotonic_ns()
 # No shell. Fixed producer, fixed arguments, fixed environment from runner.
 run=subprocess.run([sys.executable,'-I','-B','project-extension-v2.py'],cwd=workload,capture_output=True,timeout=60)
 elapsed_ns=time.monotonic_ns()-t0;exit_time=now()
 need(run.returncode==0,'PRODUCER_NONZERO_EXIT')
 receipt=(workload/'candidate/receipt.json').read_bytes();projection=(workload/'candidate/projection.json').read_bytes()
 need(sha(receipt)==RECEIPT and sha(projection)==PROJECTION,'RESULT_PINS')
 r=strict(receipt);p=strict(projection)
 need(strict(run.stdout)==r and r['status']==STATUS,'PRODUCER_STDOUT_BIND')
 need(r['source_program_sha256']==PROGRAM and r['projection_sha256']==PROJECTION and r['real_data'] is False and p['actual_market_data'] is False,'RESULT_SCOPE')
 need(r['verified_source_receipts']==p['source_receipts'] and r['mock_dom']['status']=='PASS_MOCK_DOM','SOURCE_RECEIPT_BIND')
 for label,h in r['render_files_sha256'].items():
  need(label in ('index.html','app.js','style.css'),'RENDER_SCOPE')
  need(sha((workload/'candidate/dist'/label).read_bytes())==h,'RENDER_PIN')
 terminal={'task':TASK,'status':'completed','producer_status':STATUS,'producer_program_sha256':PROGRAM,'receipt_sha256':RECEIPT,'result_sha256':PROJECTION,'producer_exit_code':run.returncode,'producer_start':start.isoformat(),'producer_exit':exit_time.isoformat(),'producer_duration_ns':elapsed_ns,'observed_and_verified':now().isoformat(),'real_data':False,'deployment':'NOT_DONE'}
 write(ROOT/'terminal.json',enc(terminal))
 digest=sha(enc(terminal))
 secret='whsec_'+base64.b64encode(bytes([7])*32).decode()
 signer=Webhook(secret)
 def envelope(eid):
  stamp=now()
  body=enc({'eventId':eid,'name':'job.completed','timestamp':stamp.isoformat(),'data':{'task':TASK,'status':'completed','terminal_sha256':digest,'result_sha256':PROJECTION,'receipt_sha256':RECEIPT,'program_sha256':PROGRAM}}).decode()
  return {'body':body,'headers':{'Content-Type':'application/json','webhook-id':eid,'webhook-timestamp':str(int(stamp.timestamp())),'webhook-signature':signer.sign(eid,stamp,body),'X-MCP-Subscription-Id':SUB}}
 first=envelope('m11-'+PROJECTION[:24]);distinct=envelope('m11-repeat-'+PROJECTION[:24])
 write(ROOT/'envelopes.json',enc({'first':first,'distinct':distinct,'signed_at':now().isoformat()}))
 print(json.dumps({'status':'PRODUCER_EXITED_AND_VERIFIED','duration_ns':elapsed_ns,'program_sha256':PROGRAM,'receipt_sha256':RECEIPT,'projection_sha256':PROJECTION,'terminal_sha256':digest}))
if __name__=='__main__':main()
