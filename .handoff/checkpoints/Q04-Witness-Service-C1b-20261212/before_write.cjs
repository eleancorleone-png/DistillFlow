'use strict';
// Q04 C1b: in-memory synthetic sequence oracle only. No provider or side effects.
// C0 e25ba27370b34ea062ef2d42ff12a4437573015c steps 3-5.
// C1 343634795f6350291fb8e01a43cc6968ea9b06a9 writes too early; C1a
// e1eb49dd544b0d1c7f1eec73b538b42f304b4523 is strictly identity-only.
// Reuse fixture labels, not C1a as a writer. Input: complete fixed tuples,
// not JSON wire data, claims, launch arguments or authentic native evidence.
// Time: fixture monotonic ticks on one boot. Deadline is exclusive, including
// at CREATE. STOP/REVOKE before CREATE ends the trace; any uncertain outcome
// after a possible consume requires external readback; never infer safe replay.
// No durable replay prevention or assurance across calls. Even an exact match
// cannot dispatch. Native transition needs authenticated monotonic external
// state, held objects and atomic cancel/consume, not this trace checker.
const bind = Object.freeze([
  'fixture:C0:01','fixture:boot01','fixture:service:birth01',101,
  'fixture:held_process01','fixture:writer01','fixture:service_sid01',
  'fixture:restricted_enabled_no_impersonation','fixture:image01',
  'fixture:volume:root01','fixture:held_root01','synthetic-c1.bin',
  'Q04:C0:synthetic-only','fixture:owner01','fixture:observer01',
  'fixture:grant01',100,110
]);
const stages = Object.freeze([
  'OWNER_INTENT','EXTERNAL_HELD_TOKEN_ROOT_VERIFIED','OWNER_BOUND_ACK',
  'CONSUME_ONCE','CREATE_FLUSH_CLOSE','INDEPENDENT_READBACK'
]);
const actor = Object.freeze(['owner','observer','owner','custodian','service','reader']);
const result = (state,reason) => Object.freeze({
  state,reason,gate:79,provider:'missing',dispatch:false,write:false,retry:false,
  windowsRun:false,qualified:false
});
function row(i) {
  const event = [stages[i],101+i,actor[i],...bind];
  if (i >= 4) event.push('fixture:file:0001',1);
  return event;
}
function fixture() { return stages.map((_,i)=>row(i)); }
function check(trace) {
  if (!Array.isArray(trace) || trace.length>6)
    return result('HOLD_UNKNOWN','not_bounded');
  // Never classify a truncated/misordered trace with a later possible effect
  // as a safe pre-consume stop. Scan the full bounded trace before walking it.
  const consumed=trace.some(r=>!Array.isArray(r) || ![
    'OWNER_INTENT','EXTERNAL_HELD_TOKEN_ROOT_VERIFIED','OWNER_BOUND_ACK','STOP','REVOKE'
  ].includes(r[0]));
  let prev=99;
  const hold=reason=>result(consumed?'HOLD_UNKNOWN':'HOLD',reason);
  for(let i=0;i<trace.length;++i) {
    const r=trace[i], expected=row(i);
    if (!Array.isArray(r)) return result('HOLD_UNKNOWN','not_tuple');
    const [op,t]=r;
    if(op==='STOP'||op==='REVOKE'||op==='EFFECT_UNKNOWN') return hold('aborted');
    if(op!==stages[i] || r.length!==expected.length) return hold('order_or_length');
    if(!Number.isSafeInteger(t)||t<=prev||t<100||t>=110) return hold('clock');
    for(let j=0;j<expected.length;++j)
      if(j!==1 && r[j]!==expected[j]) return hold('unbound');
    prev=t;
  }
  return trace.length===6 ? result('SYNTHETIC_MATCH','only') : hold('incomplete');
}
function selftest() {
  let total=0, positive=0;
  function test(x,want) {
    const v=check(x);
    if(v.gate!==79 || v.dispatch || v.write || v.retry || v.windowsRun || v.qualified ||
       (want ? v.state!==want : v.state==='SYNTHETIC_MATCH'))
      throw Error('failed fixture '+total+' '+JSON.stringify(v));
    total++; if(v.state==='SYNTHETIC_MATCH') positive++;
  }
  test(fixture(),'SYNTHETIC_MATCH');
  const edge=fixture();edge[5][1]=109;test(edge,'SYNTHETIC_MATCH');
  for(let i=0;i<6;i++){
    const x=fixture();
    test(x.slice(0,i),i>=4?'HOLD_UNKNOWN':'HOLD');
    test(x.filter((_,j)=>j!==i));
    test([...x.slice(0,i),x[i],...x.slice(i)]);
    for(const t of [true,-1,99,110,111,101.5,NaN,Infinity,Number.MAX_SAFE_INTEGER+1]){
      const a=fixture(); a[i][1]=t;test(a);
    }
    for(let j=0;j<x[i].length;++j) {
      const a=fixture();a[i][j]=null;test(a);
    }
    for(const signal of ['STOP','REVOKE','EFFECT_UNKNOWN']) {
      const a=fixture();a[i][0]=signal;
      test(a,'HOLD_UNKNOWN');
      test(a.slice(0,i+1),i>=4||signal==='EFFECT_UNKNOWN'?'HOLD_UNKNOWN':'HOLD');
    }
    if(i){const a=fixture();a[i][1]=a[i-1][1];test(a);}
  }
  test([...fixture(),...fixture()],'HOLD_UNKNOWN');
  test([row(0),row(4)],'HOLD_UNKNOWN'); // C1 write without external live check
  test([row(0),row(1),row(2),row(3),row(3)],'HOLD_UNKNOWN');
  for(const bad of [null,{},0,[],[null],['approval'],[[true]]]) test(bad);
  return {total,positive,negative:total-positive,gate:79,dispatch:false,native:'not_run'};
}
module.exports=Object.freeze({check,fixture,selftest});
if (require.main===module) {
  process.stdout.write(JSON.stringify(selftest())+'\n');
  process.exitCode=79;
}
