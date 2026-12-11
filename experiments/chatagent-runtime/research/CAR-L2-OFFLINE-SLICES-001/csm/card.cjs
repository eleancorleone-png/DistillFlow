'use strict';
const {createHash}=require('node:crypto');
const {isDeepStrictEqual:eq}=require('node:util');
const id=x=>typeof x==='string'&&/^syn-[a-z0-9][a-z0-9-]{0,79}$/.test(x);
const uuid=x=>typeof x==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(x);
const nat=x=>Number.isSafeInteger(x)&&x>0;
const digest=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const hash=x=>createHash('sha256').update(x).digest('hex');
const keys=(o,ks)=>!!o&&Object.getPrototypeOf(o)===Object.prototype&&eq(Object.keys(o).sort(),[...ks].sort());
const fields='project task revision role track actor account workspace generation'.split(' ');
const role=x=>['execute','review'].includes(x);
const scope=s=>keys(s,fields)&&['project','task','actor','account','workspace'].every(k=>id(s[k]))&&nat(s.revision)&&nat(s.generation)&&role(s.role)&&s.track==='A-manual';
const effectKeys=['project','lineage','slot'];
const effect=e=>keys(e,effectKeys)&&effectKeys.every(k=>id(e[k]));
const bindingKeys='session native provider project account workspace role track epoch'.split(' ');
const binding=b=>keys(b,bindingKeys)&&uuid(b.session)&&['native','provider','project','account','workspace'].every(k=>id(b[k]))&&role(b.role)&&b.track==='A-manual'&&nat(b.epoch);
const originKeys=['ref','source','sha256','bytes'];
const original=o=>keys(o,originKeys)&&id(o.ref)&&id(o.source)&&digest(o.sha256)&&nat(o.bytes);
const result=(status,reason,extra={})=>({status,reason,offline_fixture:true,live_effects:0,l2_qualification:'not_run',...extra});
const denied=reason=>result('BLOCKED',reason);
const checkGrant=(g,action,a,now,bindingEpoch,attempt,bound)=>keys(g,['action','scope','effect','epoch','expires','attempt','bindingEpoch','bound'])&&g.action===action&&eq(g.scope,a.scope)&&eq(g.effect,a.effect)&&g.epoch===a.authEpoch&&nat(g.expires)&&now<g.expires&&g.bindingEpoch===bindingEpoch&&g.attempt===attempt&&g.bound===bound;
function frozenCardDigest(a){return hash(JSON.stringify(['car-csm-start-v2',fields.map(k=>a.scope[k]),effectKeys.map(k=>a.effect[k]),a.authEpoch,a.phase,bindingKeys.map(k=>a.binding[k]),a.manifest.map(o=>originKeys.map(k=>o[k])),a.promptDigest,a.returnRef,a.receiptSchema]));}
function evaluate(a,r,now){
 if(!keys(a,['scope','effect','authEpoch','phase','binding','manifest','promptDigest','returnRef','receiptSchema','prior'])||!keys(r,['scope','effect','phase','candidates','observed','startGrant','setupGrant','readGrant','files','prompt'])||!scope(a.scope)||!scope(r.scope)||!effect(a.effect)||!id(a.returnRef)||!id(a.receiptSchema)||!nat(a.authEpoch)||!nat(now)||a.effect.project!==a.scope.project||!eq(r.scope,a.scope)||!eq(r.effect,a.effect))return denied('SCOPE_OR_ROUTE_MISMATCH');
 const p=a.prior;
 if(!keys(p,['state','attempt','receipt'])||!['none','unknown','done'].includes(p.state))return denied('INVALID_EFFECT_LEDGER');
 if(p.state==='unknown'){
   if(!id(p.attempt)||!id(p.receipt))return denied('INVALID_EFFECT_LEDGER');
   if(!checkGrant(r.readGrant,'readback',a,now,null,p.attempt,p.receipt))return denied('HOLD_UNKNOWN_READ_GRANT_REQUIRED');
   return result('READBACK_ONLY','HOLD_UNKNOWN',{attempt_ref:p.attempt,receipt_ref:p.receipt});
 }
 if(p.state==='done')return denied('EFFECT_ALREADY_RECORDED');
 if(p.attempt!==null||p.receipt!==null)return denied('INVALID_EFFECT_LEDGER');
 if(r.phase!==a.phase)return denied('PHASE_MISMATCH');
 if(a.phase==='setup'){
   if(a.binding!==null||!checkGrant(r.setupGrant,'setup',a,now,null,null,null))return denied('SETUP_NOT_AUTHORIZED');
   return result('SETUP_ONLY','REGISTER_AND_VERIFY_SEPARATELY');
 }
 const b=a.binding;
 if(a.phase!=='start'||!binding(b)||!['project','account','workspace','role','track'].every(k=>b[k]===a.scope[k]))return denied('INVALID_FROZEN_BINDING');
 if(!Array.isArray(r.candidates)||r.candidates.length===0)return denied('TARGET_UNAVAILABLE');
 if(r.candidates.length!==1)return denied('TARGET_AMBIGUOUS');
 if(!binding(r.observed)||!binding(r.candidates[0])||!eq(r.observed,b)||!eq(r.candidates[0],b))return denied('TARGET_MISMATCH');
 if(!Array.isArray(a.manifest)||!a.manifest.length||a.manifest.some(x=>!original(x))||new Set(a.manifest.map(x=>x.ref)).size!==a.manifest.length||!Array.isArray(r.files)||r.files.length!==a.manifest.length)return denied('ORIGINAL_MISSING_OR_INVALID');
 const files=new Map();
 for(const x of r.files){
   if(!keys(x,['ref','source','body'])||!id(x.ref)||!id(x.source)||typeof x.body!=='string'||files.has(x.ref))return denied('ORIGINAL_MISSING_OR_INVALID');
   files.set(x.ref,x);
 }
 for(const o of a.manifest){
   const x=files.get(o.ref);
   if(!x||x.source!==o.source||Buffer.byteLength(x.body,'utf8')!==o.bytes||hash(x.body)!==o.sha256)return denied('ORIGINAL_MISSING_OR_INVALID');
 }
 if(!digest(a.promptDigest)||typeof r.prompt!=='string'||!/^SYNTHETIC FIXTURE: [a-z0-9 ]{1,100}$/.test(r.prompt)||hash(r.prompt)!==a.promptDigest)return denied('PROMPT_NOT_FROZEN');
 if(!checkGrant(r.startGrant,'start',a,now,b.epoch,null,frozenCardDigest(a)))return denied('STALE_OR_MISSING_START_GRANT');
 return result('READY','EXACT_SYNTHETIC_BIND',{task:a.scope.task,revision:a.scope.revision,standard_label:['CAR',a.scope.project,a.scope.role,b.session].join('/'),model_actual:null,effort_actual:null,input_manifest:a.manifest,fixture_prompt:r.prompt,receipt_schema:a.receiptSchema,return_ref:a.returnRef});
}
module.exports={evaluate,hash,frozenCardDigest};
