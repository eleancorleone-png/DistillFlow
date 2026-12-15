'use strict';
// Isolated synthetic verifier projections only. References are supplied
// from the fixture's separately constructed expected inputs.
const assert = require('node:assert/strict');
const {VerifiedProjection} = require('../../.handoff/checkpoints/DF6-W07-Q03-FILE-SPRINT-R1/authority/e1_verified_endpoint_join.cjs');
const {comparePositive} = require('./file_positive_e1_r15.cjs');
const [carrier, expected, scopePin] = process.argv.slice(2);
const hex=n=>n.toString(16).padStart(64,'0');
const fields=['host','boot','contract','candidate','manifest','enrollment','trustPin',
 'issuer','controller','observer','custodian','revoker','attempt','generation',
 'scope','rootVolume','rootObject','resource','cleanup','head','epoch','independencePolicy'];
const plan={lane:'Q03_FILE',rootGeneration:7,aclEpoch:3,expires:100,ordinal:42};
fields.forEach((k,n)=>plan[k]=hex(n+1));
plan.attempt='0b'.repeat(32);
plan.generation='0c'.repeat(32);
const names=['enrollment','current','independence','before','after'];
const refs=Object.fromEntries(names.map((k,i)=>[k,hex(101+i)]));
const ports=Object.fromEntries(names.map((k,i)=>[k,()=>new VerifiedProjection(k,{
 ...plan,proof:hex(111+i),custodyReadbackSeparated:true,recoveryBoundaryVerified:true,
 protectedHeldRootVerified:true,retained:true,conflict:false,consumed:false,state:'current',
 readbackBy:plan.observer,stage:k,verifierTime:k==='before'?49:50})]));
const approved = {...plan,scopePin,carrier:expected};
assert.equal(comparePositive(plan,refs,ports,approved,carrier),true);
assert.equal(comparePositive(plan,refs,ports,approved,carrier.replace(':ffffffff',':00000001')),false);
assert.equal(comparePositive(plan,refs,ports,{...approved,scopePin:hex(400)},carrier),false);
assert.equal(comparePositive(plan,refs,ports,{...approved,attempt:hex(401)},carrier),false);
assert.equal(comparePositive(plan,refs,{...ports,after:null},approved,carrier),false);
assert.equal(comparePositive(plan,refs,{...ports,current:()=>new VerifiedProjection('current',
 {...ports.current().claims,state:'revoked'})},approved,carrier),false);
// Retained approved E1 -> E2 mapping and projections cannot name different
// principals or different current/installation cuts under matching labels.
for (const key of Object.keys(plan)) {
  const drift=typeof plan[key]==='number' ? plan[key]+1 : hex(600);
  assert.equal(comparePositive(plan,refs,ports,{...approved,[key]:drift},carrier),false,key);
}
console.log('E1_COMPARISON_ONLY');
