'use strict';
// Deterministic W07 scheduler / route selector. No launching, credentials, or file I/O.
// Upstream must authenticate observations. No input can make this module authorize an effect.
const LANES=['A','B','C','D','E','F'];
const OFF=['NOT_STARTED','SOURCE_ACTIVE','SOURCE_READY','REVIEW_READY','OFFLINE_VERIFIED','BLOCKED'];
const status=(lane,next,why)=>({lane,next,why,authorize_effect:false,acceptance:false});
function route(lane,state){
 if(!LANES.includes(lane)||!state||!OFF.includes(state.phase))return status(lane,'HOLD','malformed');
 if(state.prior_effect==='unknown')return status(lane,'READ_ONLY_RECONCILE','possible previous effect');
 if(state.phase==='BLOCKED')return status(lane,'HOLD','documented blocker');
 if(state.phase==='NOT_STARTED')return status(lane,'PIN_ORIGINALS','no work effect');
 if(state.phase==='SOURCE_ACTIVE')return status(lane,'WAIT_SOURCE_RESULT','work already assigned');
 if(state.phase==='SOURCE_READY')return status(lane,'VERIFY_ARCHIVE_AND_REVIEW','no native effect');
 if(state.phase==='REVIEW_READY')return status(lane,'OFFLINE_CHECK','no native effect');
 if(lane==='A')return status(lane,'CHECK_A_INPUTS','original-host readiness only');
 if(lane==='B'||lane==='C')return status(lane,'CHECK_EXTERNAL_ORIGINALS','no self-signing or merged authority');
 if(state.trust_ready!==true||state.custody_ready!==true)
  return status(lane,'HOLD_NATIVE','can continue independent offline work; external prerequisites missing');
 if((lane==='E'||lane==='F')&&state.etw_lock!=='free')
  return status(lane,'WAIT_ETW_LOCK','one shared original-host ETW resource');
 return status(lane,'OWNER_NATIVE_GATE','a candidate for separately bounded authorization only');
}
function apply(a,event){
 if(!a||!event||!LANES.includes(event.lane)||typeof event.id!=='string'||!event.id)
  return {accepted:false,reason:'malformed',retries:false};
 if(a.seen.includes(event.id))return {accepted:false,reason:'duplicate',retries:false};
 const current=a.lanes[event.lane];
 if(!current||!Number.isSafeInteger(event.prior_revision)||event.prior_revision!==current.rev)
  return {accepted:false,reason:'stale',retries:false};
 const phase={assigned:'SOURCE_ACTIVE',source_done:'SOURCE_READY',cold_review_done:'REVIEW_READY',offline_done:'OFFLINE_VERIFIED',blocked:'BLOCKED'}[event.kind];
 const need={assigned:'NOT_STARTED',source_done:'SOURCE_ACTIVE',cold_review_done:'SOURCE_READY',offline_done:'REVIEW_READY'}[event.kind];
 if(!phase||((event.kind!=='blocked')&&current.phase!==need)||current.prior_effect==='unknown')
  return {accepted:false,reason:'transition_hold',retries:false};
 const next={...current,rev:current.rev+1,phase};
 return {accepted:true,state:{seen:[...a.seen,event.id],lanes:{...a.lanes,[event.lane]:next}},plan:route(event.lane,next),retries:false};
}
function run(){
 const queue={seen:[],lanes:Object.fromEntries(LANES.map(x=>[x,{phase:'NOT_STARTED',rev:0}]))};
 let count=0;
 function eq(r,next){if(r.next!==next||r.authorize_effect||r.acceptance)throw Error('bad '+count);count++;}
 for(const lane of LANES){
  eq(route(lane,{phase:'NOT_STARTED'}),'PIN_ORIGINALS');
  eq(route(lane,{phase:'REVIEW_READY',prior_effect:'unknown'}),'READ_ONLY_RECONCILE');
  eq(route(lane,{phase:'SOURCE_READY'}),'VERIFY_ARCHIVE_AND_REVIEW');
  eq(route(lane,{phase:'BLOCKED'}),'HOLD');
 }
 for(const lane of ['D','E','F'])eq(route(lane,{phase:'OFFLINE_VERIFIED',trust_ready:false,custody_ready:true,etw_lock:'free'}),'HOLD_NATIVE');
 for(const lane of ['E','F'])eq(route(lane,{phase:'OFFLINE_VERIFIED',trust_ready:true,custody_ready:true,etw_lock:'occupied'}),'WAIT_ETW_LOCK');
 eq(route('F',{phase:'OFFLINE_VERIFIED',trust_ready:true,custody_ready:true,etw_lock:'free'}),'OWNER_NATIVE_GATE');
 const e={lane:'B',id:'evt1',kind:'assigned',prior_revision:0};
 const v=apply(queue,e);if(!v.accepted)throw Error('assignment');eq(v.plan,'WAIT_SOURCE_RESULT');
 if(apply(v.state,e).reason!=='duplicate')throw Error('duplicate');count++;
 if(apply(v.state,{...e,id:'evt2',kind:'source_done'}).reason!=='stale')throw Error('stale');count++;
 const u=apply(v.state,{...e,id:'evt3',kind:'source_done',prior_revision:1});if(!u.accepted)throw Error('source');eq(u.plan,'VERIFY_ARCHIVE_AND_REVIEW');
 eq(route('C',{phase:'OFFLINE_VERIFIED'}),'CHECK_EXTERNAL_ORIGINALS');
 return {passed:count,native:'not_run',effects_authorized:false};
}
module.exports={route,apply,run};
if(require.main===module){console.log(JSON.stringify(run()));process.exitCode=79;}
