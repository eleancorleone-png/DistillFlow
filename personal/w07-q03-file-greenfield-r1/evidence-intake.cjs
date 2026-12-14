'use strict';
// Q03 FILE greenfield: deterministic evidence intake, not capture/approval.
// The verifier provides provenance decisions from an externally protected
// trust domain. Its absence is a hard hold; artifacts cannot self-assert trust.
const keys=['host','boot','lease','generation','attempt','session','clock'];
const hex64=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)&&!/^[0]+$/.test(x);
const n=x=>Number.isInteger(x)&&x>=0&&x<=0xffffffff;
const id=x=>typeof x==='string'&&/^[a-zA-Z0-9_.:-]{1,128}$/.test(x);
const holds=(why,terminal='UNKNOWN')=>Object.freeze({state:'HOLD',why,terminal,can_dispatch:false,can_release_slot:false,accepted:false});
const scope=(a,b)=>a&&b&&keys.every(k=>id(a[k])&&a[k]===b[k]);
function snapshot(x, depth=0, budget={nodes:0}) {
  if(++budget.nodes>256 || depth>8)throw Error('snapshot size');
  if(x===null || typeof x==='boolean')return x;
  if(typeof x==='string' && x.length<=512)return x;
  if(typeof x==='number' && Number.isFinite(x))return x;
  if(!x || typeof x!=='object' || ![Object.prototype,null].includes(Object.getPrototypeOf(x)))throw Error('plain data only');
  const d=Object.getOwnPropertyDescriptors(x), out=Object.create(null);
  if(Object.getOwnPropertySymbols(x).length)throw Error('symbol key');
  for(const [key,desc] of Object.entries(d)){
    if(key.length>60 || !Object.prototype.hasOwnProperty.call(desc,'value'))throw Error('accessor not allowed');
    if(desc.value!==undefined)out[key]=snapshot(desc.value,depth+1,budget);
  }
  return Object.freeze(out);
}
function evaluate(bundle, verifier) {
  if(typeof verifier!=='function')return holds('NO_TRUSTED_READER');
  try{bundle=snapshot(bundle);}catch{return holds('INVALID_EVIDENCE_SHAPE');}

  if(!bundle||!bundle.scope||bundle.scope.lane!=='Q03_FILE')return holds('WRONG_OR_MISSING_LANE');
  const s=bundle.scope;
  try {
    const f=bundle.intake,t=bundle.terminal,o=bundle.observer;
    if(!f||!scope(s,f.scope)||f.scope.lane!=='Q03_FILE'||
       verifier('E1_ORIGINAL_ROLE_AUTHORITY_CUSTODY',f,s)!==true)return holds('E1_UNVERIFIED');
    if(!t||!scope(s,t.scope)||t.scope.lane!=='Q03_FILE'||!id(t.controller)||
       t.stop_result!==0||!hex64(t.raw_stop_sha256)||
       verifier('ORIGINAL_SAME_GENERATION_STOP',t,s)!==true)return holds('STOP_UNVERIFIED');
    const terminal='VERIFIED_STOP_ONLY';
    if(t.win64_prefix_bytes!==120||t.mode_raw!==1||
       !n(t.log_buffers_lost)||
       !Number.isSafeInteger(t.start_tick)||!Number.isSafeInteger(t.stop_begin_tick)||!Number.isSafeInteger(t.stop_end_tick)||
       !(t.start_tick>0&&t.start_tick<=t.stop_begin_tick&&t.stop_begin_tick<t.stop_end_tick))
       return holds('E2_RAW_PROFILE_OR_WINDOW',terminal);
    if(!o||!scope(s,o.scope)||o.scope.lane!=='Q03_FILE'||!id(o.reader)||o.reader===t.controller||
       !hex64(t.etl_sha256)||o.etl_sha256!==t.etl_sha256||
       !id(t.volume)||!id(t.file_id)||o.volume!==t.volume||o.file_id!==t.file_id||
       o.raw_stop_sha256!==t.raw_stop_sha256||!hex64(t.header_sha256)||o.header_sha256!==t.header_sha256||
       o.header_mode!==1||!n(o.header_buffers_lost)||o.header_buffers_lost!==t.log_buffers_lost||
       !Number.isSafeInteger(o.read_tick)||o.read_tick<t.stop_end_tick||
       verifier('INDEPENDENT_CONTINUOUS_ORIGINAL_READBACK',o,s)!==true)
       return holds('INDEPENDENT_E2_READBACK_UNVERIFIED',terminal);
    if(t.log_buffers_lost===0)return holds('NO_POSITIVE_FILE_LOSS','TERMINAL_AND_READBACK_OBSERVED');
    return Object.freeze({state:'METADATA_CONSISTENCY_ONLY_NATIVE_E2_PENDING',why:'POSITIVE_STOP_METADATA_ONLY',
       terminal:'TERMINAL_AND_READBACK_OBSERVED',stop_reported_log_buffers_lost:t.log_buffers_lost,
       can_dispatch:false,can_release_slot:false,accepted:false});
  }catch {return holds('EVIDENCE_PROVIDER_FAILED');}
}
module.exports={evaluate};
