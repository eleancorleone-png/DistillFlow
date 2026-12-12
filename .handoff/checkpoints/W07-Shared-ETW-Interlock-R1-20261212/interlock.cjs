'use strict';
// Single original-host ETW slot coordination, synthetic fixture only.
// No trace APIs, no capture, no proof of actual lease custody.
const lanes=['Q02','Q03_FILE','Q03_RT'];
const hold=(reason,state)=>({reason,state,etw_start:false,retry:false,gate:79});
const t=x=>typeof x==='string'&&/^[A-Za-z0-9_.:-]{1,80}$/.test(x);
const clean={phase:'EMPTY',lease:null};
function matched(a,b){return a&&b&&a.lane===b.lane&&a.host===b.host&&a.boot===b.boot&&a.lease===b.lease&&a.generation===b.generation;}
function leaseOk(x){return x&&lanes.includes(x.lane)&&[x.host,x.boot,x.lease,x.generation].every(t);}
function apply(s,e){
 if(!s||!e||!['EMPTY','RESERVED','UNKNOWN','DRAIN_REQUIRED'].includes(s.phase)||!leaseOk(e.binding))return hold('INVALID',s);
 if(e.kind==='prepare'){
  if(s.phase!=='EMPTY'||s.lease)return hold('MUTEX_HOLD',s);
  if(e.history!=='none_confirmed'||e.intent!=='scoped_metadata_only')return hold('HISTORY_HOLD',s);
  return hold('RESERVATION_FIXTURE_ONLY',{phase:'RESERVED',lease:{...e.binding}});
 }
 if(!matched(s.lease,e.binding))return hold('SAME_GENERATION_REQUIRED',s);
 if(e.kind==='uncertain')return hold('READ_BACK_NO_RETRY',{...s,phase:'UNKNOWN'});
 if(e.kind!=='terminal'||e.original_controller!==true||e.independent_reader!==true||
    e.controller_is_reader!==false||e.stop_semantics!=='confirmed_same_generation'||
    e.original_effect_unknown!==false)return hold('TERMINAL_UNVERIFIED',s);
 if(s.lease.lane==='Q03_RT'&&e.drain!=='natural')return hold('RT_DRAIN_REQUIRED',{...s,phase:'DRAIN_REQUIRED'});
 if(s.lease.lane!=='Q03_RT'&&e.drain!=='not_applicable')return hold('DO_NOT_BORROW_RT',s);
 if(e.protected_readback!==true)return hold('CUSTODY_HOLD',s);
 return hold('RELEASE_FIXTURE_ONLY',clean);
}
function run(){
 const a={lane:'Q02',host:'fixture-host',boot:'fixture-boot',lease:'l1',generation:'g1'};
 const b={...a,lane:'Q03_FILE',lease:'l2'},c={...a,lane:'Q03_RT',lease:'l3'};
 const seen=[];
 function chk(x,y,w,p){const z=apply(x,y);if(z.reason!==w||z.etw_start||z.retry||z.gate!==79||(p&&z.state.phase!==p))throw Error(w);seen.push(w);return z.state;}
 const event=x=>({kind:'prepare',binding:x,history:'none_confirmed',intent:'scoped_metadata_only'});
 const term=x=>({kind:'terminal',binding:x,original_controller:true,independent_reader:true,controller_is_reader:false,stop_semantics:'confirmed_same_generation',original_effect_unknown:false,drain:x.lane==='Q03_RT'?'natural':'not_applicable',protected_readback:true});
 for(const x of [a,b,c]){
  const s=chk(clean,event(x),'RESERVATION_FIXTURE_ONLY','RESERVED');
  for(const y of [a,b,c])chk(s,event(y),'MUTEX_HOLD','RESERVED');
  chk(s,{...term(x),binding:{...x,generation:'old'}},'SAME_GENERATION_REQUIRED','RESERVED');
  chk(s,{...term(x),stop_semantics:'active_connections'},'TERMINAL_UNVERIFIED','RESERVED');
  const u=chk(s,{kind:'uncertain',binding:x},'READ_BACK_NO_RETRY','UNKNOWN');
  chk(u,{...term(x),original_effect_unknown:true},'TERMINAL_UNVERIFIED','UNKNOWN');
  chk(u,{...term(x),protected_readback:false},'CUSTODY_HOLD','UNKNOWN');
  chk(u,term(x),'RELEASE_FIXTURE_ONLY','EMPTY');
  if(x.lane==='Q03_RT')chk(s,{...term(x),drain:'close_trace'},'RT_DRAIN_REQUIRED','DRAIN_REQUIRED');
  else chk(s,{...term(x),drain:'natural'},'DO_NOT_BORROW_RT','RESERVED');
 }
 chk(clean,{...event(a),history:'unknown'},'HISTORY_HOLD','EMPTY');
 return {passed:seen.length,native:'not_run',scope:'synthetic_resource_gate'};
}
module.exports={apply,run};
if(require.main===module){console.log(JSON.stringify(run()));process.exitCode=79;}
