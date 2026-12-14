'use strict';

// Pure candidate evaluator. It cannot dispatch, edit live routing, or settle the
// historical attempt. The caller must provide assessed evidence; this module
// never infers authority from syntactically valid identifiers.
const lanes = Object.freeze(['Q02','Q03_FILE','Q03_RT']);
const own = (o,k) => Object.prototype.hasOwnProperty.call(o,k);
const sha = x => typeof x === 'string' && /^[a-f0-9]{64}$/.test(x);
const id = x => typeof x === 'string' && /^[a-f0-9]{32}$/.test(x);
const exact = (a,b) => typeof a === 'string' && a === b;
const reject = reason => Object.freeze({decision:'HOLD_BOTH',reason,can_dispatch:false,old_attempt_settled:false});
function assessMigration(plan, current, resolve) {
  if(!plan || !current || typeof resolve!=='function') return reject('INPUT_UNAVAILABLE');
  if(!Number.isSafeInteger(plan.old_epoch) || plan.old_epoch<0 ||
      !Number.isSafeInteger(plan.new_epoch) || plan.new_epoch!==plan.old_epoch+1 ||
      !id(plan.old_anchor) || !id(plan.new_anchor) || plan.old_anchor===plan.new_anchor ||
      !id(plan.old_attempt) || !sha(plan.old_journal_sha256) || !sha(plan.new_anchor_sha256) ||
      !sha(plan.rule_digest) || !sha(plan.routing_digest)) return reject('BINDING_INVALID');
  if(current.epoch!==plan.old_epoch || !exact(current.anchor,plan.old_anchor) ||
      !exact(current.journal_sha256,plan.old_journal_sha256) || current.phase!=='PARKED' ||
      !exact(current.old_attempt,plan.old_attempt) || current.old_disposition!=='DISPATCHED_STOPPED_HOLD')
    return reject('STALE_OR_UNPARKED');
  if(!plan.entries || Object.keys(plan.entries).length!==lanes.length ||
      lanes.some(k=>!own(plan.entries,k) || !sha(plan.entries[k])))
    return reject('LANE_SET_INVALID');
  // All evidence has to be scoped to this exact plan/attempt/version.
  const expected = Object.freeze({
    old_epoch:plan.old_epoch,new_epoch:plan.new_epoch,old_anchor:plan.old_anchor,new_anchor:plan.new_anchor,
    old_attempt:plan.old_attempt,old_journal_sha256:plan.old_journal_sha256,
    new_anchor_sha256:plan.new_anchor_sha256,rule_digest:plan.rule_digest,routing_digest:plan.routing_digest,
    q02:plan.entries.Q02,file:plan.entries.Q03_FILE,rt:plan.entries.Q03_RT
  });
  function verified(key) {
    const evidence=resolve(key, expected);
    if(!evidence || evidence.verified!==true || evidence.key!==key || !sha(evidence.evidence_digest) || !evidence.binding)
      return false;
    return Object.keys(expected).every(k=>evidence.binding[k]===expected[k]);
  }
  try {
    if(!verified('prospective_rule_and_owner_decision'))return reject('NO_REVIEWED_RETIREMENT_RULE');
    if(!verified('old_entry_fence_including_direct_native'))return reject('OLD_FENCE_UNPROVEN');
    if(!verified('terminal_stopped_old_attempt_preserved'))return reject('HISTORICAL_RECORD_UNPROVEN');
    if(!verified('stale_epoch_partial_and_crash_rollback_fail_closed'))return reject('RECOVERY_BOUNDARY_UNPROVEN');
    for(const k of lanes) if(!verified('parked_bound_'+k))return reject('LANE_UNBOUND_'+k);
    if(!verified('atomic_cas_and_independent_readback_provider'))return reject('ROUTING_AUTHORITY_UNPROVEN');
  } catch {return reject('EVIDENCE_PROVIDER_FAILED');}
  return Object.freeze({decision:'PREPARED_NO_DISPATCH',reason:'REQUIRES_REAL_COMMIT_READBACK_AND_SEPARATE_RUN_APPROVAL',
         prior_disposition:'DISPATCHED_STOPPED_HOLD',expected,can_dispatch:false,old_attempt_settled:false});
}
module.exports={assessMigration};
