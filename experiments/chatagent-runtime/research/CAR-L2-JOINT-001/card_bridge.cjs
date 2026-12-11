'use strict';
const {evaluate,hash,frozenCardDigest}=require('../CAR-L2-OFFLINE-SLICES-001/csm/card.cjs');
const {readFileSync}=require('node:fs');
const e=JSON.parse(readFileSync(0,'utf8')); // fixed inputs from the enclosing synthetic harness only
if(hash(e.pin)!=='37707e831dcfeb5d1da64bc7ebbcd0423f76e4ed47dd0479793b38df23e065e4')throw Error('not the frozen synthetic envelope');
const scope0={project:'syn-joint-project',task:'syn-joint-task',revision:1,role:'execute',track:'A-manual',actor:'syn-owner',account:'syn-account',workspace:'syn-workspace',generation:1};
const effect={project:scope0.project,lineage:'syn-joint-lineage',slot:'syn-joint-counter'};
const b={session:'00000000-0000-4000-8000-000000000001',native:'syn-web-projection',provider:'syn-fixture',project:scope0.project,account:scope0.account,workspace:scope0.workspace,track:scope0.track,role:scope0.role,epoch:1};
const prompt='SYNTHETIC FIXTURE: fixed join test';
const body=e.pin;
const file={ref:'syn-join-envelope',source:'syn-frozen-fixture',body};
const grant=(action,epoch,attempt,bound)=>({action,scope:scope0,effect,epoch:2,expires:20,bindingEpoch:epoch,attempt,bound});
const a={scope:scope0,effect,authEpoch:2,phase:'start',binding:b,manifest:[{ref:file.ref,source:file.source,sha256:hash(body),bytes:Buffer.byteLength(body)}],promptDigest:hash(prompt),returnRef:'syn-original-return',receiptSchema:'syn-joint-receipt-v1',prior:{state:'none',attempt:null,receipt:null}};
const r={scope:scope0,effect,phase:'start',candidates:[b],observed:b,startGrant:grant('start',1,null,frozenCardDigest(a)),setupGrant:null,readGrant:null,files:[file],prompt};
if(e.case==='wrong-session')r.observed={...b,native:'syn-unrelated'};
if(e.case==='changed-return')a.returnRef='syn-alternate-return';
if(e.case==='changed-envelope')r.files=[{...file,body:body+' '}];
if(e.phase==='recover'){
 a.prior={state:'unknown',attempt:'syn-original-attempt',receipt:'syn-original-receipt'};
 if(e.case!=='read-revoked')r.readGrant=grant('readback',null,a.prior.attempt,a.prior.receipt);
 if(e.case==='wrong-read-ref')a.prior.receipt='syn-unrelated-receipt';
 if(e.case==='self-consistent-read-splice'){
   a.prior={state:'unknown',attempt:'syn-other-attempt',receipt:'syn-other-receipt'};
   r.readGrant=grant('readback',null,a.prior.attempt,a.prior.receipt);
 }
}
console.log(JSON.stringify(evaluate(a,r,10)));
