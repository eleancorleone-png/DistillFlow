function evaluate(v) {
  "use strict";
  const tupleKeys = ["release","attempt","epoch","generation","scope","grant","policy"];
  const observables = ["phase","binding","local","head","fence","effectScope","order","observation"];
  const boundProofKeys = ["binding","authenticatedInModel","currentInModel","independentInModel"];
  const statuses = {PREP:"ELIGIBLE_FOR_MODELED_ONCE_CONSUME_ONLY",
    BADINPUT:"HOLD_OBSERVABLE_SCHEMA_UNPROVEN", HEAD:"HOLD_CURRENT_HEAD_UNAUTHENTICATED",
    STALE:"HOLD_STALE_OR_CONFLICTING_HEAD", FENCE:"HOLD_EFFECT_FENCE_UNPROVEN",
    REVOKED:"DENY_REVOKED", ORDER:"HOLD_ORDER_UNPROVEN",
    UNKNOWN:"HOLD_UNKNOWN_EFFECT", ONE:"RECONCILED_ORIGINAL_EFFECT_ONE_READONLY",
    ZERO:"RECONCILED_ORIGINAL_EFFECT_ZERO_READONLY", VIOLATION:"DENY_PROVEN_EFFECT_VIOLATION_READONLY"};
  const record = (o,k) => o !== null && typeof o === "object" &&
    Object.getPrototypeOf(o) === Object.prototype &&
    Object.keys(o).length === k.length && k.every(s => Object.hasOwn(o,s));
  const label = x => typeof x === "string" && /^[A-Za-z0-9._:-]{1,64}$/.test(x);
  const tuple = o => record(o,tupleKeys) && tupleKeys.every(k => label(o[k]));
  const equal = (a,b) => tuple(a) && tuple(b) && tupleKeys.every(k => a[k] === b[k]);
  const proof = (s,more=[]) => record(s,[...boundProofKeys,...more]) &&
    equal(s.binding,v.binding) && s.authenticatedInModel === true &&
    s.currentInModel === true && s.independentInModel === true;
  const scope = s => proof(s,["kind","eligibleInModel"]) &&
    s.kind === "first_controlled_effect" && s.eligibleInModel === true;
  const reject = (klass,effect) => ret(klass,false,effect);
  function ret(klass,admit,effect) {
    return {class:klass,admit,effect,
      next:admit?"prepare_modeled_consume_only":v?.phase==="reconcile_only"?"reconcile_only":"none",
      dispatch:false,retry:false,newConsume:false,modifyEvidence:false};
  }
  if (!record(v,observables) || !tuple(v.binding) ||
      !["pre_use","reconcile_only"].includes(v.phase) ||
      !record(v.local,["binding","genesis","head","state"]) ||
      !equal(v.local.binding,v.binding) || !label(v.local.genesis) || !label(v.local.head) ||
      !["authorized_unspent_local","matching_h1_local","consumed_local"].includes(v.local.state)) {
    return reject(statuses.BADINPUT,"unknown");
  }
  const recon = v.phase === "reconcile_only";
  if (!proof(v.head,["genesis","head","consumeKnownInModel"]) ||
      v.head.genesis !== v.local.genesis || !label(v.head.head) ||
      typeof v.head.consumeKnownInModel !== "boolean") {
    return reject(recon ? statuses.UNKNOWN : statuses.HEAD,"unknown");
  }
  if (v.head.head !== v.local.head) {
    return reject(recon ? statuses.UNKNOWN : statuses.STALE,recon ? "unknown" : "not_claimed");
  }
  if (recon) {
    const obs = v.observation;
    if (v.head.consumeKnownInModel !== true || v.local.state !== "consumed_local" ||
        !proof(obs,["exactBinding","protectedOriginalInModel","coverage","order","lateEffectFence"]) ||
        obs.exactBinding !== true || obs.protectedOriginalInModel !== true ||
        !scope(v.effectScope)) return reject(statuses.UNKNOWN,"unknown");
    if (obs.coverage === "complete_same_attempt") {
      if (proof(obs.order,["atUse"]) && obs.order.atUse === "revoke_before_first_need")
        return reject(statuses.VIOLATION,"proven_violation");
      if (proof(obs.order,["atUse"]) && obs.order.atUse === "use_before_later_revocation")
        return reject(statuses.ONE,"confirmed_one");
    }
    if (obs.coverage === "complete_same_attempt_terminal_zero" &&
        proof(obs.lateEffectFence,["kind","enforcedInModel"]) &&
        obs.lateEffectFence.kind === "prevents_late_original_effect" &&
        obs.lateEffectFence.enforcedInModel === true)
      return reject(statuses.ZERO,"confirmed_zero");
    return reject(statuses.UNKNOWN,"unknown");
  }
  if (!scope(v.effectScope)) return reject(statuses.ORDER,"unknown");
  if (v.order !== null) {
    if (!proof(v.order,["atUse"])) return reject(statuses.ORDER,"unknown");
    if (v.order.atUse === "revoke_before_first_need")
      return reject(statuses.REVOKED,"not_claimed");
    return reject(statuses.ORDER,"unknown");
  }
  if (v.head.consumeKnownInModel !== false || v.local.state !== "authorized_unspent_local" ||
      !proof(v.fence,["kind","eligibleInModel"]) ||
      v.fence.kind !== "modeled_atomic_bound_at_use" || v.fence.eligibleInModel !== true)
    return reject(statuses.FENCE,"unknown");
  return ret(statuses.PREP,true,"not_claimed");
}
