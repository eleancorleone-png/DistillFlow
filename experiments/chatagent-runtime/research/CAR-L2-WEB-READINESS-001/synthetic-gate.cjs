'use strict';
// Fixed offline discriminators only. Inputs below are synthetic records, not attestation/authority.
const assert = require('node:assert/strict');
const id=['launch','plan','slot','attempt','challenge','target','returnRef','deployment'];
const pin={launch:'syn-l1',plan:'syn-p1',slot:'syn-slot1',attempt:'syn-attempt1',challenge:'syn-nonce1',target:'syn-private-csm1',returnRef:'syn-return1',deployment:'syn-build1'};
const check=(record,witness)=>{
 if(!record||id.some(k=>typeof record[k]!=='string'||record[k]!==pin[k]))return 'HOLD_LAUNCH_BINDING';
 if(witness.terminalTarget!==pin.target||witness.terminalAttempt!==pin.attempt||witness.actualOrigin!=='synthetic_web_fixture')return 'HOLD_SESSION';
 if(witness.readAuthority!=='synthetic_read_only' || witness.complete!==true ||witness.scope!==pin.slot||witness.original!==true)return 'HOLD_READBACK';
 if(witness.receipts!==1||witness.effects!==1||witness.retries!==0||witness.rows?.length!==1)return 'HOLD_EFFECTS';
 if(id.some(k=>witness.rows[0][k]!==pin[k])||record.digest!==witness.rows[0].digest)return 'HOLD_ORIGINAL';
 if(witness.starts!==1||witness.extraActions!==0)return 'HOLD_INTERACTION';
 return 'SYNTHETIC_GATE_MATCH';
};
const baseRecord={...pin,digest:'fixture-digest'};
const witness={terminalTarget:pin.target,terminalAttempt:pin.attempt,actualOrigin:'synthetic_web_fixture',readAuthority:'synthetic_read_only',complete:true,scope:pin.slot,original:true,receipts:1,effects:1,retries:0,rows:[baseRecord],starts:1,extraActions:0};
const cases=[
 ['synthetic positive',baseRecord,witness,'SYNTHETIC_GATE_MATCH'],
 ['historic schema even if digest matches',{task_id:'example',challenge:'historical',schema:'old',result_proof:'opaque',result:10,recorded_at:'none',digest:'fixture-digest'},witness,'HOLD_LAUNCH_BINDING'],
 ['wrong plan',{...baseRecord,plan:'other'},witness,'HOLD_LAUNCH_BINDING'],
 ['wrong slot',{...baseRecord,slot:'other'},witness,'HOLD_LAUNCH_BINDING'],
 ['wrong challenge',{...baseRecord,challenge:'other'},witness,'HOLD_LAUNCH_BINDING'],
 ['different terminal chat',baseRecord,{...witness,terminalTarget:'other'},'HOLD_SESSION'],
 ['owner surface only',baseRecord,{...witness,actualOrigin:'owner_report'},'HOLD_SESSION'],
 ['reader has no grant',baseRecord,{...witness,readAuthority:null},'HOLD_READBACK'],
 ['partial query',baseRecord,{...witness,complete:false},'HOLD_READBACK'],
 ['one receipt but two effects',baseRecord,{...witness,effects:2},'HOLD_EFFECTS'],
 ['endpoint retry was rejected but still occurred',baseRecord,{...witness,retries:1},'HOLD_EFFECTS'],
 ['wrong original despite one row',baseRecord,{...witness,rows:[{...baseRecord,attempt:'different'}]},'HOLD_ORIGINAL'],
 ['original digest changed',baseRecord,{...witness,rows:[{...baseRecord,digest:'changed'}]},'HOLD_ORIGINAL'],
 ['one extra confirmation',baseRecord,{...witness,extraActions:1},'HOLD_INTERACTION']
];
const results=cases.map(([id,r,w,expected])=>{const got=check(r,w);assert.equal(got,expected,id);return {id,status:got};});
console.log(JSON.stringify({scope:'offline_spec_only',launch_allowed:false,real_requests:0,formal_acceptance:false,passed:results.length,results},null,2));
