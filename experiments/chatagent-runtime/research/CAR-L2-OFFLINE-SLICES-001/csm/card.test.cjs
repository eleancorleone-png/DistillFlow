'use strict';
const {evaluate,hash,frozenCardDigest}=require('./card.cjs');
const assert=require('node:assert/strict');
const s={project:'syn-p',task:'syn-task',revision:2,role:'execute',track:'A-manual',actor:'syn-owner',account:'syn-account',workspace:'syn-workspace',generation:4};
const effect={project:s.project,lineage:'syn-lineage',slot:'syn-slot'};
const b={session:'00000000-0000-4000-8000-000000000001',native:'syn-chat',provider:'syn-host',project:s.project,account:s.account,workspace:s.workspace,track:s.track,role:s.role,epoch:6};
const prompt='SYNTHETIC FIXTURE: compare two numbers',body='fixed numeric input';
const f={ref:'syn-original',source:'syn-source',body};
const a0={scope:s,effect,authEpoch:7,phase:'start',binding:b,manifest:[{ref:f.ref,source:f.source,sha256:hash(body),bytes:Buffer.byteLength(body)}],promptDigest:hash(prompt),returnRef:'syn-return',receiptSchema:'syn-receipt-v1',prior:{state:'none',attempt:null,receipt:null}};
const grant=(action,bindingEpoch,attempt)=>({action,scope:s,effect,epoch:7,expires:100,bindingEpoch,attempt,bound:action==='start'?frozenCardDigest(a0):action==='readback'?'syn-first-receipt':null});
const r0={scope:s,effect,phase:'start',candidates:[b],observed:b,startGrant:grant('start',6,null),setupGrant:null,readGrant:null,files:[f],prompt};
const unknown=a=>{a.prior={state:'unknown',attempt:'syn-first',receipt:'syn-first-receipt'}};
const cases=[
 ['ready','READY','EXACT_SYNTHETIC_BIND',()=>{}],
 ['same displayed name, wrong native','BLOCKED','TARGET_MISMATCH',(a,r)=>{r.observed.native='syn-unrelated'}],
 ['extra display alias not authoritative','BLOCKED','TARGET_MISMATCH',(a,r)=>{r.observed.alias='same name'}],
 ['ambiguous despite repeated candidate','BLOCKED','TARGET_AMBIGUOUS',(a,r)=>{r.candidates.push({...b})}],
 ['wrong role','BLOCKED','SCOPE_OR_ROUTE_MISMATCH',(a,r)=>{r.scope.role='review'}],
 ['wrong route','BLOCKED','SCOPE_OR_ROUTE_MISMATCH',(a,r)=>{r.scope.track='B'}],
 ['wrong project','BLOCKED','SCOPE_OR_ROUTE_MISMATCH',(a,r)=>{r.scope.project='syn-other'}],
 ['stale generation','BLOCKED','SCOPE_OR_ROUTE_MISMATCH',(a,r)=>{r.scope.generation++}],
 ['binding epoch drift','BLOCKED','TARGET_MISMATCH',(a,r)=>{r.observed.epoch++}],
 ['stale grant epoch','BLOCKED','STALE_OR_MISSING_START_GRANT',(a,r)=>{a.authEpoch++}],
 ['at expiration','BLOCKED','STALE_OR_MISSING_START_GRANT',(a,r)=>{r.startGrant.expires=10}],
 ['missing original','BLOCKED','ORIGINAL_MISSING_OR_INVALID',(a,r)=>{r.files=[]}],
 ['wrong provenance, same bytes','BLOCKED','ORIGINAL_MISSING_OR_INVALID',(a,r)=>{r.files[0].source='syn-other-source'}],
 ['altered original bytes','BLOCKED','ORIGINAL_MISSING_OR_INVALID',(a,r)=>{r.files[0].body=body.toUpperCase()}],
 ['prompt substituted','BLOCKED','PROMPT_NOT_FROZEN',(a,r)=>{r.prompt=prompt+' one'}],
 ['no proof of current candidate','BLOCKED','TARGET_UNAVAILABLE',(a,r)=>{r.candidates=[]}],
 ['proper setup only','SETUP_ONLY','REGISTER_AND_VERIFY_SEPARATELY',(a,r)=>{a.phase=r.phase='setup';a.binding=null;r.setupGrant=grant('setup',null,null)}],
 ['unknown cannot restart','BLOCKED','HOLD_UNKNOWN_READ_GRANT_REQUIRED',(a)=>{unknown(a)}],
 ['unknown cannot switch/new grant','BLOCKED','HOLD_UNKNOWN_READ_GRANT_REQUIRED',(a,r)=>{unknown(a);a.authEpoch=8;r.startGrant.epoch=8;a.binding.native='syn-next';r.observed.native='syn-next';r.candidates[0].native='syn-next'}],
 ['unknown cannot rekey in proposal','BLOCKED','SCOPE_OR_ROUTE_MISMATCH',(a,r)=>{unknown(a);r.effect.slot='syn-replacement'}],
 ['unknown read grant wrong attempt','BLOCKED','HOLD_UNKNOWN_READ_GRANT_REQUIRED',(a,r)=>{unknown(a);r.readGrant=grant('readback',null,'syn-not-first')}],
 ['return substitution with same grant','BLOCKED','STALE_OR_MISSING_START_GRANT',(a)=>{a.returnRef='syn-other-return'}],
 ['unknown read grant wrong receipt','BLOCKED','HOLD_UNKNOWN_READ_GRANT_REQUIRED',(a,r)=>{unknown(a);r.readGrant=grant('readback',null,'syn-first');a.prior.receipt='syn-alternate-receipt'}],
 ['unknown exact read grant','READBACK_ONLY','HOLD_UNKNOWN',(a,r)=>{unknown(a);r.readGrant=grant('readback',null,'syn-first')}],
 ['known effect still no dispatch','BLOCKED','EFFECT_ALREADY_RECORDED',(a)=>{a.prior.state='done'}]
];
for(const [name,status,reason,mutate] of cases){
 const a=structuredClone(a0),r=structuredClone(r0);
 r.candidates=structuredClone(r.candidates);r.observed=structuredClone(r.observed);
 r.startGrant=structuredClone(r.startGrant);r.scope=structuredClone(r.scope);r.effect=structuredClone(r.effect);
 mutate(a,r);
 const o=evaluate(a,r,10);
 assert.equal(o.status,status,name);assert.equal(o.reason,reason,name);
 assert.equal(o.live_effects,0);assert.equal(o.l2_qualification,'not_run');
 if(status!=='READY') assert.equal(Object.hasOwn(o,'fixture_prompt'),false,name);
 if(status==='BLOCKED') assert.deepEqual(Object.keys(o).sort(),['l2_qualification','live_effects','offline_fixture','reason','status'],name);
 if(status==='READBACK_ONLY') assert.equal(o.attempt_ref,'syn-first');
 console.log(JSON.stringify({name,status,reason}));
}
console.log(JSON.stringify({passed:cases.length,total:cases.length,formal_l2:'not_run',platform_calls:0}));
