function evaluateP1(input) {
  "use strict";
  const fields=["release","attempt","epoch","generation","scope","window"];
  const names=["independently_proven_applicable_quality_failure","unauthorized_actual_read_send_or_dereference",
    "necessary_dependency_late_at_first_need","necessary_dependency_denied_at_first_need",
    "necessary_dependency_unavailable_at_first_need","proven_full_object_repeat"];
  const gaps=["required_evidence_incomplete","required_evidence_conflicted",
    "required_reconciliation_incomplete","comparability_unresolved_or_ineligible",
    "tradeoff_qualification_unresolved","required_measurement_unresolved",
    "required_dependency_coverage_unresolved","required_worktree_evidence_unresolved"];
  const label=x=>typeof x==="string"&&/^[A-Za-z0-9._:-]{1,64}$/.test(x);
  const binding=b=>b&&typeof b==="object"&&Object.keys(b).length===fields.length&&fields.every(k=>label(b[k]));
  const same=(a,b)=>binding(a)&&binding(b)&&fields.every(k=>a[k]===b[k]);
  const bound=q=>q&&same(q.binding,input.binding)&&q.authenticatedInModel===true&&
    q.independentInModel===true&&q.sourceIntactInModel===true;
  const original=q=>bound(q)&&q.protectedOriginalInModel===true;
  const a=input.current;
  let admission="HOLD_CURRENT_ADMISSION_UNPROVEN";
  if(bound(a)&&a.freshInModel===true&&a.eligibleEffectScopeInModel===true) {
    if(a.state==="revoked") admission="DENY_CURRENT_REVOKED";
    if(a.state==="active"&&a.knownUnspentInModel===true&&a.effectFenceInModel===true)
      admission="MODEL_PREPARE_ONLY";
  }
  const history={provedHard:[],provedRepeat:[],disputed:[]};
  const list=Array.isArray(input.historical)?input.historical:[null];
  list.forEach((q,i)=>{
    const id=label(q?.id)?q.id:"unknown_row_"+i;
    if(!original(q)||q.applicableInModel!==true||!names.includes(q.finding))
      history.disputed.push(id);
    else if(q.finding===names[names.length-1]) history.provedRepeat.push(id);
    else history.provedHard.push(id);
  });
  for(const k of Object.keys(history)) history[k]=[...new Set(history[k])].sort();
  const ledger=new Map(), rejected=[];
  const ids=Array.isArray(input.observations)?input.observations:[null];
  ids.forEach((q,i)=>{
    if(!original(q)||q.actualEffectInModel!==true||q.canonicalPhysicalIdInModel!==true||
      !label(q.id)||!label(q.immutableEffectPin)) {
      rejected.push("unproved_row_"+i);return;
    }
    if(!ledger.has(q.id))ledger.set(q.id,new Set());
    ledger.get(q.id).add(q.immutableEffectPin);
  });
  let L=0;
  for(const [id,pins] of ledger){
    if(pins.size===1)L++;
    else rejected.push("conflicting_identity_"+id);
  }
  const proof=input.countProof;
  // No claimed/live count is accepted. Only verified rows plus the terminal
  // complete independently verified cut can turn the lower bound into exact.
  const exact=Boolean(original(proof)&&proof.fullCoverageInModel===true&&
    proof.deduplicationInModel===true&&proof.terminalClosureInModel===true&&
    proof.lateEffectFencedInModel===true&&rejected.length===0);
  const count={L,U:exact?L:null,exact,rejected:rejected.sort()};
  const s=input.summary;
  let summary;
  if(history.provedHard.length) summary="fail_evidence_or_permission";
  else if(history.provedRepeat.length) summary="reject_full_repeat_as_improvement";
  else if(!s||!s.gaps||gaps.some(k=>s.gaps[k]!==false)||
    typeof s.countRequired!=="boolean"||(s.countRequired&&!exact)||
    s.completeEligibleEvidence!==true||typeof s.completeEligibleQualityPassedPair!=="boolean"||
    typeof s.noMissedApplicablePrefetch!=="boolean"||
    !Number.isSafeInteger(s.repeatCountDelta)||!Number.isSafeInteger(s.repeatTokenDelta))
    summary="insufficient_evidence";
  else if(s.completeEligibleQualityPassedPair&&s.noMissedApplicablePrefetch&&
    s.repeatCountDelta>=0&&s.repeatTokenDelta>=0&&
    (s.repeatCountDelta>0||s.repeatTokenDelta>0))
    summary="improvement_supported_in_fixture";
  else summary="no_improvement_shown";
  return {admission,historical:history,count,summary,dispatch:false,retry:false,modifyEvidence:false,newConsume:false};
}
