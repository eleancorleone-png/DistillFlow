'use strict';
const { assessMigration }=require('./assess-migration.cjs');
const assert=require('node:assert/strict');
const p={old_epoch:10,new_epoch:11,old_anchor:'1'.repeat(32),new_anchor:'2'.repeat(32),old_attempt:'3'.repeat(32),
 old_journal_sha256:'4'.repeat(64),new_anchor_sha256:'5'.repeat(64),rule_digest:'6'.repeat(64),routing_digest:'7'.repeat(64),
 entries:{Q02:'8'.repeat(64),Q03_FILE:'9'.repeat(64),Q03_RT:'a'.repeat(64)}};
const c={epoch:10,anchor:p.old_anchor,journal_sha256:p.old_journal_sha256,phase:'PARKED',old_attempt:p.old_attempt,old_disposition:'DISPATCHED_STOPPED_HOLD'};
const good=(key,binding)=>({key,binding,verified:true,evidence_digest:'b'.repeat(64)});
let count=0;
function check(args,reason,decision='HOLD_BOTH'){const r=assessMigration(...args);assert.equal(r.reason,reason);assert.equal(r.decision,decision);assert.equal(r.can_dispatch,false);assert.equal(r.old_attempt_settled,false);count++;}
check([null,c,good],'INPUT_UNAVAILABLE');
check([{...p,new_epoch:10},c,good],'BINDING_INVALID');
check([{...p,new_anchor:p.old_anchor},c,good],'BINDING_INVALID');
check([p,{...c,epoch:9},good],'STALE_OR_UNPARKED');
check([p,{...c,old_attempt:'c'.repeat(32)},good],'STALE_OR_UNPARKED');
check([p,{...c,journal_sha256:'0'.repeat(64)},good],'STALE_OR_UNPARKED');
check([p,{...c,old_disposition:'SETTLED'},good],'STALE_OR_UNPARKED');
check([p,{...c,phase:'ACTIVE'},good],'STALE_OR_UNPARKED');
check([{...p,entries:{Q02:p.entries.Q02,Q03_FILE:p.entries.Q03_FILE}},c,good],'LANE_SET_INVALID');
for(const [key,why] of [
 ['prospective_rule_and_owner_decision','NO_REVIEWED_RETIREMENT_RULE'],
 ['old_entry_fence_including_direct_native','OLD_FENCE_UNPROVEN'],
 ['terminal_stopped_old_attempt_preserved','HISTORICAL_RECORD_UNPROVEN'],
 ['stale_epoch_partial_and_crash_rollback_fail_closed','RECOVERY_BOUNDARY_UNPROVEN'],
 ['parked_bound_Q02','LANE_UNBOUND_Q02'],['parked_bound_Q03_FILE','LANE_UNBOUND_Q03_FILE'],
 ['parked_bound_Q03_RT','LANE_UNBOUND_Q03_RT'],['atomic_cas_and_independent_readback_provider','ROUTING_AUTHORITY_UNPROVEN']]){
 check([p,c,(k,b)=>k===key?null:good(k,b)],why);
}
check([p,c,(k,b)=>({...good(k,b),binding:{...b,new_epoch:12}})],'NO_REVIEWED_RETIREMENT_RULE');
check([p,c,()=>{throw Error('provider offline')}],'EVIDENCE_PROVIDER_FAILED');
check([p,c,good],'REQUIRES_REAL_COMMIT_READBACK_AND_SEPARATE_RUN_APPROVAL','PREPARED_NO_DISPATCH');
console.log(JSON.stringify({tests_passed:count,actual_etw:false,live_routing_changed:false,synthetic_verifier_only:true}));
