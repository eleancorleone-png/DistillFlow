/* Q03 FILE E1 post-verification continuity join; NOT native admission.
 * No JSON/parser, I/O, crypto policy, signing, consumption, or ETW. The
 * trusted internal composition passes approved pins and read-only verifier
 * callbacks. The typed record is an API contract, not a security boundary
 * against arbitrary code in the process. Do not expose callbacks to a caller
 * or a raw configuration/wire request.
 */
'use strict';
const fields = [
  'host','boot','contract','candidate','manifest','enrollment','trustPin',
  'issuer','controller','observer','custodian','revoker','attempt','generation',
  'scope','rootVolume','rootObject','resource','cleanup'
];
const exactFields = [...fields, 'rootGeneration','aclEpoch','expires'];
const pin = x => typeof x === 'string' && /^[0-9a-f]{64}$/.test(x) && /[1-9a-f]/.test(x);
const integer = x => Number.isSafeInteger(x) && x >= 0;
const same = (a,b,keys) => keys.every(k => a[k] === b[k]);
class VerifiedProjection {
  constructor(role, claims) {
    this.role = role;
    this.claims = Object.freeze({...claims});
    Object.freeze(this);
  }
}
const decision = (reason, joinConsistent=false) => Object.freeze({
  reason, joinConsistent, armed:false, authorized:false, effect:false,
  retry:false, qualified:false
});
function joinQ03File(expected, references, ports) {
  try {
    const plan = Object.freeze({...expected});
    if (plan.lane !== 'Q03_FILE' || !fields.every(k=>pin(plan[k])) ||
        !['rootGeneration','aclEpoch','expires','ordinal'].every(k=>integer(plan[k])) ||
        !pin(plan.head) || !pin(plan.epoch) || !pin(plan.independencePolicy) ||
        !plan.expires || plan.controller === plan.observer ||
        plan.controller === plan.custodian || plan.observer === plan.custodian)
      return decision('EXPECTED_PINS_INVALID');
    const names = ['enrollment','current','independence','before','after'];
    if (!references || !ports ||
        !names.every(k => references[k] != null && typeof ports[k] === 'function'))
      return decision('NO_VERIFIER_OR_SOURCE');
    const p = {};
    for (const k of names) {
      const item = ports[k](references[k],plan);
      if (Object.getPrototypeOf(item ?? {}) !== VerifiedProjection.prototype ||
          item.role !== k || !Object.isFrozen(item) || !Object.isFrozen(item.claims))
        return decision('UNVERIFIED_PROJECTION');
      const c = item.claims;
      if (!same(c,plan,['lane','scope','attempt','generation','enrollment']) || !pin(c.proof))
        return decision('CROSS_RUN_OR_MISSING_PROOF');
      p[k] = c;
    }
    if (!same(p.enrollment,plan,exactFields)) return decision('ENROLLMENT_MISMATCH');
    if (!same(p.independence,plan,['controller','observer','custodian','issuer','revoker',
            'rootVolume','rootObject','rootGeneration','aclEpoch','independencePolicy']) ||
        p.independence.custodyReadbackSeparated !== true ||
        p.independence.recoveryBoundaryVerified !== true)
      return decision('CONTROL_BOUNDARY_UNVERIFIED');
    const current = p.current;
    if (!same(current,plan,['revoker','boot','epoch','issuer','trustPin']) ||
        current.state !== 'current' || !integer(current.verifierTime) ||
        current.verifierTime >= plan.expires)
      return decision('NO_FRESH_CURRENT_EVIDENCE');
    for (const x of [current,p.before,p.after]) {
      if (!integer(x.ordinal) || !pin(x.head) || x.epoch !== plan.epoch)
        return decision('CURRENT_CUT_MALFORMED');
      if (x.ordinal < plan.ordinal) return decision('STALE_OR_ROLLBACK');
      if (x.ordinal > plan.ordinal) return decision('NEW_CUT_RECONCILE');
      if (x.head !== plan.head) return decision('CURRENT_HEAD_CONFLICT');
    }
    const a=p.before,b=p.after;
    for (const x of [a,b]) {
      if (!same(x,plan,['boot','observer','custodian','rootVolume','rootObject',
                       'rootGeneration','aclEpoch','trustPin']) ||
          x.readbackBy !== plan.observer || x.readbackBy === plan.custodian ||
          x.protectedHeldRootVerified !== true || x.retained !== true ||
          x.conflict !== false || x.consumed !== false || x.state !== 'current')
        return decision('PROTECTED_READBACK_UNVERIFIED');
    }
    if (a.proof === b.proof || a.stage !== 'before' || b.stage !== 'after' ||
        !integer(a.verifierTime) || !integer(b.verifierTime) ||
        a.verifierTime >= b.verifierTime || b.verifierTime !== current.verifierTime)
      return decision('READBACK_ORDER_OR_FRESHNESS_UNVERIFIED');
    return decision('VERIFIED_INPUTS_JOINED_NOT_ARMED',true);
  } catch {
    return decision('INPUT_OR_VERIFIER_FAILURE');
  }
}
module.exports={VerifiedProjection,joinQ03File};
