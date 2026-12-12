'use strict';
// W07 X1: offline intake routing ONLY, personal_local_test. No acceptance or side effects.
// Call plan(lane, priorEffect, tags) with primitive metadata only. Never send evidence,
// names, signatures, tokens, host details, paths or keys. Tags mean inventory claims,
// NOT proof. Upstream must determine effect status independently; default to unknown.
// Existing P1.diagnose compares projections of an already existing attempt only.
// E1.check has hardcoded fixture pins: NEVER substitute actual data or promote that result.
const sources={
  "index": {
    "commit": "aaaba776b5fd11239c001a12965fc2c8ced22102",
    "path": ".handoff/checkpoints/W07-Q01-Q03-resume-index-20261212.json",
    "blob": "898243ae324b0a4cb1a91d01d6a4c090f780bf71"
  },
  "P1": {
    "commit": "268ec592d2c962b29e50d8394bc54fd7758d3ba2",
    "path": ".handoff/checkpoints/Q01-Provider-Resolution-P1-20261212/receipt.json",
    "blob": "515d45f86bec6d1ea832fa59ebfa135c7f4ea7f3"
  },
  "E1": {
    "commit": "fb1fa6af09eea9b838db9c574a145fde40713f61",
    "path": ".handoff/checkpoints/W07-Q03-Enrollment-Recheck-E1-20261212/receipt.json",
    "blob": "20454a741c7bab4e45549325e2f117308fc21e50"
  },
  "R2": {
    "commit": "b737e01a1db1c62983ed83010758e6adc73d4114",
    "path": ".handoff/checkpoints/W07-Q01-Q03-native-gates-R2-20261212.json",
    "blob": "f4b75223e9f89e1d6a89a9f9da1cecbf9e84462c"
  },
  "P1source": {
    "commit": "75a0ad71ab07b697b74e073c615d88b3582052a5",
    "path": ".handoff/checkpoints/Q01-Provider-Resolution-P1-20261212/provider_resolution.cjs",
    "blob": "c7d5b0a22e3d974680800a70d77f17b2a906712b"
  },
  "E1source": {
    "commit": "fca3f2df562f44021ae026d03dcd74a5c0941b3a",
    "path": ".handoff/checkpoints/W07-Q03-Enrollment-Recheck-E1-20261212/recheck.cjs",
    "blob": "59cdea1e8d0dd0a6e4770bce0cfdaab68c433d21"
  }
};
const common=['independent_root_pin','signed_enrollment_original','independent_role_custody',
  'host_boot_candidate_binding','fresh_revocation_readback'];
const rows={
  Q01:{before:['commissioned_build_manifest','independent_broker_object_inventory','four_defined_backend_abis'],
    after:['distinct_warrant','same_nonce_attempt','held_db_open_generation','durable_consumption_once','protected_terminal_record'],
    next:'P1_READ_ONLY_PROJECTION_OF_EXISTING_ATTEMPT'},
  Q03_FILE:{before:['file_manifest','two_same_boot_root_and_registry_readbacks','effective_roles_and_cleanup_plan'],
    after:['same_original_protected_file','positive_native_LogBuffersLost'],
    next:'FILE_INDEPENDENT_SAME_ORIGINAL_REVIEW'},
  Q03_RT:{before:['rt_manifest','two_same_boot_root_and_registry_readbacks','effective_roles_and_cleanup_plan'],
    after:['ready_consumer_native_callbacks','same_generation_stop','natural_drain','positive_native_RealTimeBuffersLost'],
    next:'RT_INDEPENDENT_CALLBACK_AND_DRAIN_REVIEW'}
};
// Common vocabulary, never pooled credentials. Roles, revocation, freshness and
// generation must be proven outside the candidate. FILE/RT and Q02 share one ETW
// resource, never run concurrently. Q01: no linker/loader; no path/pointer identity.
// The two Q03 held-root reads must agree on object, generation, ACL epoch, registry
// head, validity window and lane-specific enrollment; changed heads require readback.
// Don't demand post-run evidence for a never-started attempt, or create a run to fill it.
function plan(lane,priorEffect='unknown',tags=[]) {
  const stop=(reason,missing=[],later=[])=>({reason,missing,later,status:'HOLD',
    native:'not_run',authenticity:'unverified',qualified:false,armed:false,
    dispatch:false,link:false,retry:false,formal_acceptance:false,personal_acceptance:false});
  if(typeof lane!=='string'||!Object.hasOwn(rows,lane))return stop('UNKNOWN_LANE');
  if(!['none_confirmed','existing_terminal'].includes(priorEffect))
    return stop('INDEPENDENT_READBACK_ONLY_NO_REDISPATCH');
  const row=rows[lane],prefix=k=>lane+':'+k;
  const before=[...common,...row.before].map(prefix),after=row.after.map(prefix);
  const all=new Set([...before,...after]);
  if(!Array.isArray(tags)||tags.length>all.size)return stop('INVALID_INVENTORY');
  const seen=new Set();
  for (const t of tags) {
    if(!all.has(t)||seen.has(t))return stop('UNSCOPED_DUPLICATE_OR_FOREIGN');
    seen.add(t);
  }
  const absent=k=>!seen.has(k);
  if(priorEffect==='none_confirmed'&&after.some(k=>seen.has(k)))return stop('CONTRADICTORY_HISTORY');
  const missing=before.filter(absent);
  if(priorEffect==='none_confirmed')return stop(missing.length?'REQUEST_ORIGINALS_OR_FRESH_COMMISSIONING':'REVIEW_BEFORE_SEPARATE_NATIVE_ADMISSION',missing,after);
  const pending=[...missing,...after.filter(absent)];
  return stop(pending.length?'RECOVER_EXISTING_ORIGINALS_ONLY':row.next,pending);
}
function run(){
  let passed=0;
  function check(v,expected,m,l){
    if(v.reason!==expected||v.status!=='HOLD'||v.native!=='not_run'||v.authenticity!=='unverified'||
       ['qualified','armed','dispatch','link','retry','formal_acceptance','personal_acceptance'].some(k=>v[k]!==false)||
       v.missing.length!==m||v.later.length!==l)throw Error(expected);
    passed++;
  }
  for(const [lane,row] of Object.entries(rows)){
    const fresh=(...a)=>plan(lane,'none_confirmed',a),old=(...a)=>plan(lane,'existing_terminal',a);
    const b=[...common,...row.before].map(k=>lane+':'+k),a=row.after.map(k=>lane+':'+k);
    check(plan(lane),'INDEPENDENT_READBACK_ONLY_NO_REDISPATCH',0,0);
    check(plan(lane,'pending',[...b,...a]),'INDEPENDENT_READBACK_ONLY_NO_REDISPATCH',0,0);
    check(fresh(),'REQUEST_ORIGINALS_OR_FRESH_COMMISSIONING',8,a.length);
    check(fresh(...b),'REVIEW_BEFORE_SEPARATE_NATIVE_ADMISSION',0,a.length);
    check(fresh(a[0]),'CONTRADICTORY_HISTORY',0,0);
    check(old(...b,...a),row.next,0,0);
    check(old(b[0],b[0]),'UNSCOPED_DUPLICATE_OR_FOREIGN',0,0);
    check(old('signed_enrollment_original'),'UNSCOPED_DUPLICATE_OR_FOREIGN',0,0);
    check(plan(lane,'existing_terminal',null),'INVALID_INVENTORY',0,0);
    for(const other of Object.keys(rows))if(other!==lane)
      check(old(other+':signed_enrollment_original'),'UNSCOPED_DUPLICATE_OR_FOREIGN',0,0);
    for(const dropped of [...b,...a]){
      const v=old(...[...b,...a].filter(k=>k!==dropped));
      if(v.missing[0]!==dropped)throw Error('wrong missing tag');
      check(v,'RECOVER_EXISTING_ORIGINALS_ONLY',1,0);
    }
  }
  for(const lane of ['__proto__','Q02','Q03',null])check(plan(lane),'UNKNOWN_LANE',0,0);
  check(plan('Q03_FILE','existing_terminal',['Q03_FILE:positive_native_RealTimeBuffersLost']),'UNSCOPED_DUPLICATE_OR_FOREIGN',0,0);
  check(plan('Q03_RT','existing_terminal',['Q03_RT:positive_native_LogBuffersLost']),'UNSCOPED_DUPLICATE_OR_FOREIGN',0,0);
  return {passed,scope:'synthetic_routing_only',native:'not_run',qualified:false};
}
module.exports={plan,run,sources};
if(require.main===module)console.log(JSON.stringify(run()));
