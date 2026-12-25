/* F17 local signed-handler to atomic downstream artifact. Node SDK 2.6. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync,writeFileSync,existsSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {verifyWebhookRequest} from '@modelcontextprotocol/client/ext/events';
import {performance} from 'node:perf_hooks';
const sha=x=>createHash('sha256').update(x).digest('hex');
const read=p=>readFileSync(new URL(p,import.meta.url));
const parse=p=>JSON.parse(read(p));
const now=()=>new Date().toISOString();
const sdk=parse('./node_modules/@modelcontextprotocol/client/package.json').version;assert.equal(sdk,'2.6.0');
const task='DF-FR-M11-FR040-047-LOCAL-PROJECTION';
const program='ac64b6b968811e6f7e273af6171914f0ed0771081d5153147bfd006b1d436a5e';
const receiptPin='fcec3493617023a9225888162f23c6fb6aee9f6dbec95c3e1fc38a825152dc28';
const resultPin='42b3b979b5e44c72950b6cd12cdf4fcdcde7bfb2f838d775bcc8e631643a2f19';
const completed='PASS_SCOPED_LOCAL_STATIC_PROJECTION_AND_REUSED_MOCK_DOM';
const subscription='synthetic-m11-scope-v1',dummy='whsec_'+Buffer.alloc(32,7).toString('base64');
const endpoint='https://callback.invalid/events',operation='m11-owner-research-navigation-v1';
let blockedNetwork=0;
globalThis.fetch=async()=>{++blockedNetwork;throw Error('NETWORK_FORBIDDEN')};
const terminalRaw=read('./terminal.json'),terminal=JSON.parse(terminalRaw),terminalPin=sha(terminalRaw),envs=parse('./envelopes.json');
assert.equal(terminal.task,task);assert.equal(terminal.status,'completed');assert.equal(terminal.producer_status,completed);
assert.equal(terminal.producer_exit_code,0);assert.equal(terminal.producer_program_sha256,program);assert.equal(terminal.receipt_sha256,receiptPin);assert.equal(terminal.result_sha256,resultPin);assert.equal(terminal.real_data,false);assert.equal(terminal.deployment,'NOT_DONE');
assert(Date.parse(terminal.producer_start)<=Date.parse(terminal.producer_exit));assert(Date.parse(terminal.producer_exit)<=Date.parse(terminal.observed_and_verified));assert(Date.parse(terminal.observed_and_verified)<=Date.parse(envs.signed_at));
const key=sha(JSON.stringify([task,program,resultPin,receiptPin,operation]));
assert(!existsSync(new URL('./effect.sqlite',import.meta.url)));
const db=new DatabaseSync(new URL('./effect.sqlite',import.meta.url));
db.exec(`PRAGMA synchronous=FULL;PRAGMA journal_mode=DELETE;PRAGMA foreign_keys=ON;
CREATE TABLE actions(action_key TEXT PRIMARY KEY,task TEXT NOT NULL,program_sha TEXT NOT NULL,result_sha TEXT NOT NULL,receipt_sha TEXT NOT NULL,operation TEXT NOT NULL,first_event_id TEXT NOT NULL) STRICT;
CREATE TABLE derived_artifacts(action_key TEXT PRIMARY KEY REFERENCES actions(action_key),artifact_sha TEXT NOT NULL,artifact_json TEXT NOT NULL) STRICT;
CREATE TABLE accepted_delivery(event_id TEXT PRIMARY KEY,body_sha TEXT NOT NULL,action_key TEXT NOT NULL REFERENCES actions(action_key)) STRICT;`);
const count=()=>Object.fromEntries(['actions','derived_artifacts','accepted_delivery'].map(t=>[t,Number(db.prepare('SELECT count(*) n FROM '+t).get().n)]));
const sourceReads={receipt:0,projection:0};
function derive(){
 const rr=read('./workload/candidate/receipt.json');++sourceReads.receipt;
 const pp=read('./workload/candidate/projection.json');++sourceReads.projection;
 assert.equal(sha(rr),receiptPin);assert.equal(sha(pp),resultPin);
 const r=JSON.parse(rr),p=JSON.parse(pp);
 assert.equal(r.projection_sha256,resultPin);assert.equal(r.source_program_sha256,program);assert.equal(r.status,completed);
 assert.equal(r.real_data,false);assert.equal(p.actual_market_data,false);assert.equal(r.deployment,'NOT_DONE');
 assert.deepEqual(r.verified_source_receipts,p.source_receipts);
 assert.equal(r.M11_formal,'HOLD');assert.equal(p.acceptance.M11_formal,'HOLD');
 const anchor={'fr037':'#historical','fr040':'#recent-research','fr041':'#recent-research','fr042':'#recent-research','fr043':'#recent-research','fr044':'#recent-research','fr045':'#recent-research','fr046':'#recent-research','fr047':'#recent-research'};
 const refs=Object.entries(p.source_receipts).map(([id,s])=>{
  assert(Object.hasOwn(anchor,id));assert(/^[a-f0-9]{40}$/.test(s.git_blob_sha1));assert(/^[a-f0-9]{64}$/.test(s.sha256));
  return {round:id.toUpperCase(),git_blob_sha1:s.git_blob_sha1,sha256:s.sha256,status:s.status,section:id==='fr037'?'legacy-base':'recent-research'};
 });
 assert.equal(refs.length,9);assert.equal(new Set(refs.map(s=>s.round)).size,9);
 return {schema:'north-star.fr-m11-source-bound-owner-research-navigation.v1',scope:'LOCAL_SYNTHETIC_STATIC_NOT_DEPLOYED',task,source_program_sha256:program,source_receipt_sha256:receiptPin,source_projection_sha256:resultPin,source_terminal_sha256:terminalPin,
  recent_section:'#recent-research',references:refs,qualification:{cloud_synthetic_rows:p.qualification.cloud_synthetic.rows,cloud_real_requests:p.qualification.cloud_synthetic.real_requests,native_status:p.qualification.native.status,native_stage:p.qualification.native.stage,native_real_requests:p.qualification.native.real_requests},
  independent_diagnostics:{capacity_valid_events:p.capacity.actual.valid,recovery_repeat_missing:p.recovery.actual.repeat_resume_computed,structural_counterexample_count:p.binding_counterexamples.records.length},acceptance:p.acceptance,
  hold_or_unknown:Object.entries(p.acceptance).filter(([_,v])=>v!=='PASS').map(([criterion,status])=>({criterion,status})),
  legacy_rows:r.legacy_rows,mock_dom:r.mock_dom,cohort_policy:p.cohort_policy,real_data:false,deployment:'NOT_DONE'};
}
let active=true;
async function handle(label,delivery){
 const started=now(),t0=performance.now(),before=count();
 const v=await verifyWebhookRequest(new Request(endpoint,{method:'POST',...delivery}),{forSubscription:id=>active&&id===subscription?[dummy]:undefined,pending:()=>[]});
 assert.equal(v.kind,'event');assert.equal(v.webhookId,v.event.eventId);assert.equal(v.subscriptionId,subscription);assert.equal(v.event.name,'job.completed');
 assert.deepEqual(v.event.data,{task,status:'completed',terminal_sha256:terminalPin,result_sha256:resultPin,receipt_sha256:receiptPin,program_sha256:program});
 db.exec('BEGIN IMMEDIATE');
 try{
  const artifact=JSON.stringify(derive()),digest=sha(artifact),bodySha=sha(delivery.body);
  const prior=db.prepare('SELECT * FROM actions WHERE action_key=?').get(key);
  const prev=db.prepare('SELECT * FROM accepted_delivery WHERE event_id=?').get(v.event.eventId);
  if(prev){assert.equal(prev.body_sha,bodySha);assert.equal(prev.action_key,key);}
  let state;
  if(prior){
   const a=db.prepare('SELECT * FROM derived_artifacts WHERE action_key=?').get(key);
   assert.equal(a.artifact_sha,digest);assert.equal(a.artifact_json,artifact);
   state=prev?'RECONCILED_REDELIVERY':'RECONCILED_SAME_RESULT';
  }else{
   assert(!prev);db.prepare('INSERT INTO actions VALUES(?,?,?,?,?,?,?)').run(key,task,program,resultPin,receiptPin,operation,v.event.eventId);
   db.prepare('INSERT INTO derived_artifacts VALUES(?,?,?)').run(key,digest,artifact);
   state='ARTIFACT_COMMITTED';
  }
  if(!prev)db.prepare('INSERT INTO accepted_delivery VALUES(?,?,?)').run(v.event.eventId,bodySha,key);
  db.exec('COMMIT');
  const after=count(),finished=now();
  return {label,status:state,sdk_verified:true,start:started,finish:finished,elapsed_ms:performance.now()-t0,action_writes:after.actions-before.actions,artifact_writes:after.derived_artifacts-before.derived_artifacts,delivery_writes:after.accepted_delivery-before.accepted_delivery,artifact_sha256:digest};
 }catch(e){db.exec('ROLLBACK');throw e;}
}
try{
 const first=await handle('first',envs.first);assert.equal(first.status,'ARTIFACT_COMMITTED');assert.equal(first.artifact_writes,1);
 const replay=await handle('exact_replay',envs.first);assert.equal(replay.status,'RECONCILED_REDELIVERY');assert.equal(replay.artifact_writes,0);assert.equal(replay.delivery_writes,0);
 const other=await handle('distinct_event_same_result',envs.distinct);assert.equal(other.status,'RECONCILED_SAME_RESULT');assert.equal(other.artifact_writes,0);assert.equal(other.delivery_writes,1);
 assert.deepEqual(count(),{actions:1,derived_artifacts:1,accepted_delivery:2});assert.equal(db.prepare('PRAGMA integrity_check').get().integrity_check,'ok');assert.equal(db.prepare('PRAGMA foreign_key_check').all().length,0);assert.equal(blockedNetwork,0);
 active=false;
 const closed=await verifyWebhookRequest(new Request(endpoint,{method:'POST',...envs.first}),{forSubscription:()=>undefined,pending:()=>[]});assert.equal(closed.kind,'rejected');
 const row=db.prepare('SELECT * FROM derived_artifacts WHERE action_key=?').get(key);assert.equal(sha(row.artifact_json),row.artifact_sha);
 // Canonical DB row is the transactional artifact. Export exactly once after
 // commit as an inspectable copy, not an additional business effect.
 writeFileSync(new URL('./owner-research-navigation.json',import.meta.url),row.artifact_json,{flag:'wx'});
 const final={status:'PASS_ACTUAL_SCOPED_FR_M11_EXIT_TO_SIGNED_LOCAL_SDK_EFFECT',sdk_version:sdk,terminal_sha256:terminalPin,producer:terminal,events_signed_at:envs.signed_at,observations:[first,replay,other],artifact_sha256:row.artifact_sha,artifact_bytes:Buffer.byteLength(row.artifact_json),counts:count(),source_reads:sourceReads,integrity:'ok',closed_grant_rejected:closed.response.status,blocked_fetch_attempts:blockedNetwork,real_subscriptions:0,real_callbacks:0,external_actions:0,real_data:false,formal_acceptance:'HOLD'};
 writeFileSync(new URL('./chain-receipt.json',import.meta.url),JSON.stringify(final,null,2),{flag:'wx'});
 console.log(JSON.stringify(final));
}finally{db.close();}
