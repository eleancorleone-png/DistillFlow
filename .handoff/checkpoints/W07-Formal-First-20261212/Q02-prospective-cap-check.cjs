'use strict';
// Q02 prospective no-capture checker for decoded draft metadata only.
// No filesystem, ETW, signatures, authorization, consume, lock, or effects.
const slots=['intent','duration_bound','aggregate_write_bound','same_generation_manual_terminal','crash_containment','independent_custody','conflict_clearance','independent_review'];
const exact=(x,k)=>x&&Object.getPrototypeOf(x)===Object.prototype&&Object.keys(x).length===k.length&&k.every(y=>Object.hasOwn(x,y));
const opaque=x=>typeof x==='string'&&/^Q02_[A-Z][A-Z0-9_]{1,35}$/.test(x);
const sha=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)&&x!=='0'.repeat(64);
const u=x=>typeof x==='string'&&/^[1-9][0-9]{0,19}$/.test(x)&&BigInt(x)<=18446744073709551615n;
const stop=(reason,missing=[])=>({reason,missing,decision:'HOLD_NOT_ARMABLE',native:'not_run',authorize:false,launch:false,lock:false,release:false,retry:false,qualified:false});
function inspect(p){
 try{
  if(!exact(p,['profile','phase','scope','attempt','candidate','f0','caps','refs'])||
     p.profile!=='formal'||p.phase!=='prospective_unissued'||p.scope!=='synthetic_only'||
     !opaque(p.attempt)||!sha(p.candidate)||p.f0!=='2df19fc7b5f4ea692ab3a92f3957bd5c79e1b560d0e988b3d9e71bfa3cc30c72'||
     !exact(p.refs,slots))return stop('SCOPE');
  const c=p.caps;
  if(!exact(c,['closed_bytes','buffers','write_bytes','elapsed_ticks','clock_frequency','stop_max','conflict'])||
     c.closed_bytes!=='2097152'||c.buffers!=='256'||c.stop_max!=='1'||c.conflict!=='Q02/Q03_FILE/Q03_RT')
   return stop('PROFILE_LIMIT');
  if((c.write_bytes!==null&&!u(c.write_bytes))||(c.elapsed_ticks!==null&&!u(c.elapsed_ticks))||
     (c.clock_frequency!==null&&!u(c.clock_frequency)))return stop('BOUND_ENCODING');
  const missing=[], seen=new Set([p.candidate,p.f0,p.attempt]);
  for(const k of ['write_bytes','elapsed_ticks','clock_frequency'])if(c[k]===null)missing.push(k);
  for(const k of slots){
   const v=p.refs[k];
   if(v===null){missing.push(k);continue;}
   if(!exact(v,['kind','attempt','candidate','record_ref','sha256'])||v.kind!==k||
      v.attempt!==p.attempt||v.candidate!==p.candidate||!opaque(v.record_ref)||!sha(v.sha256)||
      seen.has(v.record_ref)||seen.has(v.sha256))return stop('REFERENCE');
   seen.add(v.record_ref);seen.add(v.sha256);
  }
  return missing.length?stop('MISSING_PRE_EFFECT_PROOF_REFERENCES',missing):stop('SHAPE_COMPLETE_NEEDS_INDEPENDENT_NATIVE_PROOF');
 }catch{return stop('MALFORMED');}
}
function test(){
 const p={profile:'formal',phase:'prospective_unissued',scope:'synthetic_only',attempt:'Q02_TEST_ATTEMPT',
  candidate:'c'.repeat(64),f0:'2df19fc7b5f4ea692ab3a92f3957bd5c79e1b560d0e988b3d9e71bfa3cc30c72',
  caps:{closed_bytes:'2097152',buffers:'256',write_bytes:'2097152',elapsed_ticks:'120',clock_frequency:'10000000',stop_max:'1',conflict:'Q02/Q03_FILE/Q03_RT'}};
 p.refs=Object.fromEntries(slots.map((k,i)=>[k,{kind:k,attempt:p.attempt,candidate:p.candidate,record_ref:'Q02_TEST_REF_'+i,sha256:String(i+1).repeat(64)}]));
 let total=0;function t(reason,mut=()=>{},missing=[]){const x=JSON.parse(JSON.stringify(p));mut(x);const before=JSON.stringify(x),z=inspect(x);if(z.reason!==reason||z.decision!=='HOLD_NOT_ARMABLE'||[z.authorize,z.launch,z.lock,z.release,z.retry,z.qualified].some(x=>x!==false)||JSON.stringify(z.missing)!==JSON.stringify(missing)||before!==JSON.stringify(x))throw Error(reason+':'+z.reason);total++;}
 t('SHAPE_COMPLETE_NEEDS_INDEPENDENT_NATIVE_PROOF');
 for(const k of ['write_bytes','elapsed_ticks','clock_frequency']){
  for(const value of [0,1,'-1','0','00','01','1e2','18446744073709551616'])t('BOUND_ENCODING',x=>x.caps[k]=value);
  t('MISSING_PRE_EFFECT_PROOF_REFERENCES',x=>x.caps[k]=null,[k]);
 }
 for(const k of ['closed_bytes','buffers','stop_max','conflict'])t('PROFILE_LIMIT',x=>x.caps[k]='50000');
 for(const k of ['profile','phase','scope','f0'])t('SCOPE',x=>x[k]='other');
 for(const k of slots){
  t('MISSING_PRE_EFFECT_PROOF_REFERENCES',x=>x.refs[k]=null,[k]);
  for(const f of ['kind','attempt','candidate','record_ref','sha256'])t('REFERENCE',x=>x.refs[k][f]='wrong');
 }
 t('REFERENCE',x=>x.refs.crash_containment.record_ref=x.refs.intent.record_ref);
 t('REFERENCE',x=>x.refs.crash_containment.sha256=x.refs.intent.sha256);
 return {passed:total,total,decision:'HOLD_NOT_ARMABLE',native:'not_run'};
}
module.exports={inspect,test};