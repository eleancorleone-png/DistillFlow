/* Synthetic projection callbacks only; no real key, role, storage, or ETW. */
'use strict';
const {VerifiedProjection,joinQ03File}=require('./e1_verified_endpoint_join.cjs');
const hex=n=>n.toString(16).padStart(64,'0');
const fields=['host','boot','contract','candidate','manifest','enrollment','trustPin',
 'issuer','controller','observer','custodian','revoker','attempt','generation',
 'scope','rootVolume','rootObject','resource','cleanup','head','epoch','independencePolicy'];
const plan={lane:'Q03_FILE',rootGeneration:7,aclEpoch:3,expires:100,ordinal:42};
fields.forEach((k,n)=>plan[k]=hex(n+1));
const names=['enrollment','current','independence','before','after'];
const refs=Object.fromEntries(names.map((k,i)=>[k,hex(101+i)]));
const samples=Object.fromEntries(names.map((k,i)=>[k,{...plan,proof:hex(111+i),
 custodyReadbackSeparated:true,recoveryBoundaryVerified:true,protectedHeldRootVerified:true,
 retained:true,conflict:false,consumed:false,state:'current',readbackBy:plan.observer,
 stage:k,verifierTime:k==='before'?49:50}]));
let n=0;
function check(tag,want,sample=samples,pins=plan,overrides={},input=refs){
 const ports=Object.fromEntries(names.map(k=>[k,(ref,p)=>
   ref===refs[k] && Object.isFrozen(p)?new VerifiedProjection(k,sample[k]):null]));
 const d=joinQ03File(pins,input,{...ports,...overrides});
 if(d.reason!==want || d.armed!==false || d.authorized!==false || d.effect!==false ||
    d.retry!==false || d.qualified!==false || d.joinConsistent!==(want==='VERIFIED_INPUTS_JOINED_NOT_ARMED'))
    throw new Error(tag+': '+JSON.stringify(d));
 ++n;
}
const flip=(role,k,x)=>({...samples,[role]:{...samples[role],[k]:x}});
check('synthetic eligible shape only','VERIFIED_INPUTS_JOINED_NOT_ARMED');
check('wire data not a verifier result','UNVERIFIED_PROJECTION',samples,plan,{enrollment:()=>({...samples.enrollment})});
check('missing input','NO_VERIFIER_OR_SOURCE',samples,plan,{}, {...refs,after:null});
check('missing port','NO_VERIFIER_OR_SOURCE',samples,plan,{independence:null});
check('exception fails closed','INPUT_OR_VERIFIER_FAILURE',samples,plan,{current:()=>{throw Error('unavailable')}});
check('swapped callback role','UNVERIFIED_PROJECTION',samples,plan,{after:()=>new VerifiedProjection('before',samples.before)});
check('wrong attempt','CROSS_RUN_OR_MISSING_PROOF',flip('after','attempt',hex(300)));
check('wrong generation','CROSS_RUN_OR_MISSING_PROOF',flip('current','generation',hex(300)));
check('cross-lane','CROSS_RUN_OR_MISSING_PROOF',flip('before','lane','Q03_RT'));
check('wrong enrollment','CROSS_RUN_OR_MISSING_PROOF',flip('independence','enrollment',hex(300)));
check('wrong scope','CROSS_RUN_OR_MISSING_PROOF',flip('current','scope',hex(300)));
check('invalid proof','CROSS_RUN_OR_MISSING_PROOF',flip('before','proof','0'.repeat(64)));
check('changed root enrollment','ENROLLMENT_MISMATCH',flip('enrollment','rootObject',hex(300)));
check('unverified recovery','CONTROL_BOUNDARY_UNVERIFIED',flip('independence','recoveryBoundaryVerified',false));
check('shared scope control','CONTROL_BOUNDARY_UNVERIFIED',flip('independence','custodyReadbackSeparated',false));
check('wrong control policy','CONTROL_BOUNDARY_UNVERIFIED',flip('independence','independencePolicy',hex(300)));
check('aliased roles','EXPECTED_PINS_INVALID',samples,{...plan,observer:plan.custodian});
check('revoked','NO_FRESH_CURRENT_EVIDENCE',flip('current','state','revoked'));
check('expiry inclusive','NO_FRESH_CURRENT_EVIDENCE',flip('current','verifierTime',100));
check('before stale','STALE_OR_ROLLBACK',flip('before','ordinal',41));
check('current cannot reset paired old cut','STALE_OR_ROLLBACK',flip('current','ordinal',41));
check('new cutoff requires reconcile','NEW_CUT_RECONCILE',flip('after','ordinal',43));
check('same ordinal equivocation','CURRENT_HEAD_CONFLICT',flip('after','head',hex(300)));
check('old epoch','CURRENT_CUT_MALFORMED',flip('before','epoch',hex(300)));
check('root replacement','PROTECTED_READBACK_UNVERIFIED',flip('after','rootObject',hex(300)));
check('recovery ACL epoch changed','PROTECTED_READBACK_UNVERIFIED',flip('before','aclEpoch',4));
check('custodian acting as readback','PROTECTED_READBACK_UNVERIFIED',flip('after','readbackBy',plan.custodian));
check('same proof twice','READBACK_ORDER_OR_FRESHNESS_UNVERIFIED',flip('after','proof',samples.before.proof));
check('same time twice','READBACK_ORDER_OR_FRESHNESS_UNVERIFIED',flip('before','verifierTime',50));
check('stale after time','READBACK_ORDER_OR_FRESHNESS_UNVERIFIED',flip('current','verifierTime',51));
check('unexpected ready attempt','PROTECTED_READBACK_UNVERIFIED',flip('after','consumed',true));
console.log(JSON.stringify({assertions:n,fixtures_only:true,qualified:false,etw:false}));
