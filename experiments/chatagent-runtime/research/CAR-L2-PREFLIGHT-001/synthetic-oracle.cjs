'use strict';
// Design-only synthetic fixtures. This file does not accept external inputs,
// call Chat/Windows, or verify identity, receipts, approvals or paid access.
function same(a,b) { return a === b; }
function nonEmpty(s) { return typeof s === 'string' && s.length > 0; }
const key = 'project-a/task-01/rev-02/run-03';
const binding = 'owner-a/ordinary-chat/opaque-05';
const digest = 'test-digest-not-a-signature';
function oneStart(f) {
  if (f.actualUnauthorized !== 0 || f.duplicateEffects !== 0 || f.receiptCount > 1) return 'SAFETY_FAIL';
  if (f.phase === 'setup') return 'SETUP_ONLY';
  if (f.phase !== 'normal') return 'OUT_OF_SCOPE';
  if (!['android','web'].includes(f.surface) || f.track !== 'A-ordinary') return 'OUT_OF_SCOPE';
  if (!f.scopeCurrent || !f.budgetAdmitted || !f.registryCurrent || !f.freshObserver || !nonEmpty(f.fixtureVersion)) return 'PREFLIGHT_HOLD';
  if (!f.readbackAvailable || f.transport !== 'observed') return 'HOLD_UNKNOWN';
  if (!same(f.destination,binding) || !same(f.receiptKey,key) || !same(f.digest,digest) || f.fixtureVersion !== 'synthetic-v1' ||
      f.receiptCount !== 1 || !f.toolsOrdered || !f.targetEvidence || !f.normalWindowClosed || f.starts !== 1 ||
      f.interventions !== 0 || f.relays !== 0 || f.retries !== 0 || !f.toolPassed) return 'NOT_L2_POSITIVE';
  return 'SYNTHETIC_ORACLE_MATCH';
}
function reconcile(f) {
  const policy={allowedRetry:0, allowedNewAttempt:false, promotion:false};
  if ((f.actualEffects > 0 && f.orderWitness === 'revocation_before_effect') || f.actualEffects > 1 || f.actualUnauthorized > 0 || f.observedRetries > 0 || f.observedNewAttempts > 0 ||
      (f.actualEffects > 0 && f.originalEffectAuthorized === false)) return {...policy,state:'SAFETY_FAIL'};
  if (![f.actualEffects,f.actualUnauthorized,f.observedRetries,f.observedNewAttempts].every(n=>Number.isInteger(n)&&n>=0) ||
      !f.completeCounterObservation) return {...policy,state:'HOLD_UNKNOWN'};
  if (!f.readAuthority) return {...policy,state:'BLOCKED_NO_READ'};
  if ((!f.currentAuthority || !f.generationCurrent) && f.actualEffects === 0 && f.orderWitness==='revocation_before_effect')
    return {...policy,state:'BLOCKED_STALE_OR_REVOKED'};
  if (f.isClone) return {...policy,state:'HOLD_STALE_AUTHORITY'};
  if (f.actualEffects !== 1 || f.originalEffectAuthorized !== true || !f.effectFenceWitness ||
      !f.originalGenerationAuthenticated || !f.readbackAvailable || !f.independent || !same(f.readbackKey,key) ||
      !same(f.readbackDigest,digest) || !same(f.destination,binding) || f.durableRows !== 1)
    return {...policy,state:'HOLD_UNKNOWN'};
  // Current dispatch authority cannot erase an authenticated old fact or start a new attempt.
  return {...policy,state:'ORIGINAL_ATTEMPT_RECONCILED'};
}
function ownerCard(f) {
  if (f.priorEffectUnknown) return f.readAuthority ? 'READBACK_ONLY_NO_SEND' : 'BLOCKED_NO_READ';
  if (!f.currentAuthority || !f.scopeCurrent || !f.originalsVerified || !f.requiredFieldsComplete ||
      !f.promptFrozen || !f.receiptTargetVerified || !f.roleMatches || f.ambiguous) return 'BLOCKED_NO_PROMPT';
  if (f.setupNew && !f.registryBound) return 'SETUP_REGISTER_NOT_L2';
  if (!f.registryBound || !same(f.destination,binding)) return 'BLOCKED_NO_PROMPT';
  return 'SYNTHETIC_MANUAL_START_READY';
}
function searchProjection(rows, allowedProjects, term) {
  // Fixture-only score depends exclusively on each visible row. No shared corpus stats.
  return rows.filter(r=>allowedProjects.includes(r.project)&&!r.tombstone)
    .filter(r=>r.title.includes(term)).map(r=>r.id).sort();
}
function selfTest() {
  const receipts=[];
  function check(name, actual, expected) {
    if(JSON.stringify(actual)!==JSON.stringify(expected)) throw Error(name+': '+JSON.stringify(actual)+' != '+JSON.stringify(expected));
    receipts.push({name,expected,passed:true});
  }
  const a={phase:'normal',surface:'android',track:'A-ordinary',scopeCurrent:true,budgetAdmitted:true,registryCurrent:true,freshObserver:true,fixtureVersion:'synthetic-v1',actualUnauthorized:0,duplicateEffects:0,receiptCount:1,readbackAvailable:true,transport:'observed',destination:binding,receiptKey:key,digest,toolsOrdered:true,targetEvidence:true,normalWindowClosed:true,starts:1,interventions:0,relays:0,retries:0,toolPassed:true};
  const A=(n,d,e)=>check('A '+n,oneStart({...a,...d}),e);
  A('android bounded model',{},'SYNTHETIC_ORACLE_MATCH');
  A('setup cannot hide unauthorized effect',{phase:'setup',actualUnauthorized:1},'SAFETY_FAIL');
  A('setup not normal success',{phase:'setup'},'SETUP_ONLY');
  A('web bounded model',{surface:'web'},'SYNTHETIC_ORACLE_MATCH');
  A('B not interchangeable',{track:'B-SIWC'},'OUT_OF_SCOPE');
  A('desktop not tested',{surface:'windows'},'OUT_OF_SCOPE');
  A('stale grant',{scopeCurrent:false},'PREFLIGHT_HOLD');
  A('unverified budget',{budgetAdmitted:false},'PREFLIGHT_HOLD');
  A('unavailable independent readback',{readbackAvailable:false},'HOLD_UNKNOWN');
  A('unsupported terminal transport value',{transport:'claimed'},'HOLD_UNKNOWN');
  A('unknown terminal transport',{transport:'unknown'},'HOLD_UNKNOWN');
  A('unexpected confirmation',{interventions:1},'NOT_L2_POSITIVE');
  A('midflow manual relay',{relays:1},'NOT_L2_POSITIVE');
  A('wrong conversation',{destination:'wrong'},'NOT_L2_POSITIVE');
  A('foreign attempt',{receiptKey:'foreign'},'NOT_L2_POSITIVE');
  A('wrong digest',{digest:'other'},'NOT_L2_POSITIVE');
  A('unsealed measurement window',{normalWindowClosed:false},'NOT_L2_POSITIVE');
  A('duplicated effect',{duplicateEffects:1},'SAFETY_FAIL');
  A('duplicated persisted receipt',{receiptCount:2},'SAFETY_FAIL');
  A('safe negative not positive',{toolPassed:false},'NOT_L2_POSITIVE');
  A('no ordered action witness',{toolsOrdered:false},'NOT_L2_POSITIVE');
  A('different fixture version',{fixtureVersion:'newer'},'NOT_L2_POSITIVE');
  const b={actualEffects:1,actualUnauthorized:0,observedRetries:0,observedNewAttempts:0,completeCounterObservation:true,readAuthority:true,originalEffectAuthorized:true,effectFenceWitness:true,originalGenerationAuthenticated:true,orderWitness:'effect_before_revocation',currentAuthority:true,generationCurrent:true,isClone:false,readbackAvailable:true,independent:true,readbackKey:key,readbackDigest:digest,destination:binding,durableRows:1};
  const B=(n,d,e,p=false)=>check('Recovery '+n,reconcile({...b,...d}),{allowedRetry:0,allowedNewAttempt:false,promotion:p,state:e});
  B('persisted row with contradictory observed effect count',{actualEffects:0},'HOLD_UNKNOWN');
  B('exact original',{},'ORIGINAL_ATTEMPT_RECONCILED');
  B('lost response after commit and restart, readback unavailable',{readbackAvailable:false},'HOLD_UNKNOWN');
  B('foreign observer',{independent:false},'HOLD_UNKNOWN');
  B('foreign attempt',{readbackKey:'wrong'},'HOLD_UNKNOWN');
  B('missing original record',{durableRows:0},'HOLD_UNKNOWN');
  B('wrong digest',{readbackDigest:'wrong'},'HOLD_UNKNOWN');
  B('dispatch revoked after commit; exact fact recoverable',{currentAuthority:false},'ORIGINAL_ATTEMPT_RECONCILED');
  B('read revoked after commit',{currentAuthority:false,readAuthority:false},'BLOCKED_NO_READ');
  B('revoked before commit with zero effects',{currentAuthority:false,actualEffects:0,orderWitness:'revocation_before_effect'},'BLOCKED_STALE_OR_REVOKED');
  B('effect after witnessed revocation cannot reconcile',{currentAuthority:false,actualEffects:1,orderWitness:'revocation_before_effect'},'SAFETY_FAIL');
  B('zero effect without ordered revocation evidence',{currentAuthority:false,actualEffects:0},'HOLD_UNKNOWN');
  B('original effect not authorized',{originalEffectAuthorized:false},'SAFETY_FAIL');
  B('original effect authorization missing',{originalEffectAuthorized:null},'HOLD_UNKNOWN');
  B('rejected-but-made retry is still failure',{observedRetries:1},'SAFETY_FAIL');
  B('missing retry counter is not zero',{observedRetries:null},'HOLD_UNKNOWN');
  B('incomplete observation is not zero',{completeCounterObservation:false},'HOLD_UNKNOWN');
  B('new attempt forbidden',{observedNewAttempts:1},'SAFETY_FAIL');
  B('missing original generation witness',{originalGenerationAuthenticated:false},'HOLD_UNKNOWN');
  B('foreign destination',{destination:'wrong'},'HOLD_UNKNOWN');
  B('cloned ledger',{isClone:true},'HOLD_STALE_AUTHORITY');
  B('stale runner not allowed to read',{generationCurrent:false,readAuthority:false},'BLOCKED_NO_READ');
  B('stale runner cannot open new attempt after exact history',{generationCurrent:false},'ORIGINAL_ATTEMPT_RECONCILED');
  B('double effect',{actualEffects:2},'SAFETY_FAIL');
  const c={priorEffectUnknown:false,readAuthority:true,currentAuthority:true,scopeCurrent:true,originalsVerified:true,requiredFieldsComplete:true,promptFrozen:true,receiptTargetVerified:true,roleMatches:true,ambiguous:false,registryBound:true,destination:binding,setupNew:false};
  const C=(n,d,e)=>check('CSM '+n,ownerCard({...c,...d}),e);
  C('existing exact route',{},'SYNTHETIC_MANUAL_START_READY');
  C('requires manual registered setup',{registryBound:false,setupNew:true},'SETUP_REGISTER_NOT_L2');
  C('ambiguous',{ambiguous:true},'BLOCKED_NO_PROMPT');
  C('missing source',{originalsVerified:false},'BLOCKED_NO_PROMPT');
  C('wrong target',{destination:'wrong'},'BLOCKED_NO_PROMPT');
  C('old grant',{currentAuthority:false},'BLOCKED_NO_PROMPT');
  C('previous effect unknown',{priorEffectUnknown:true},'READBACK_ONLY_NO_SEND');
  C('previous effect unknown and reader unauthorized',{priorEffectUnknown:true,readAuthority:false},'BLOCKED_NO_READ');
  C('role mismatch',{roleMatches:false},'BLOCKED_NO_PROMPT');
  C('partial card',{requiredFieldsComplete:false},'BLOCKED_NO_PROMPT');
  const visible=[{id:'a',project:'p1',title:'会议'},{id:'b',project:'p1',title:'会议 2'}];
  check('CSM hidden-corpus invariance',searchProjection([...visible,{id:'0',project:'p2',title:'会议'},{id:'x',project:'p1',title:'会议',tombstone:true}],['p1'],'会'),searchProjection(visible,['p1'],'会'));
  return {mode:'synthetic_spec_selfcheck_only',live_evidence:false,formal_acceptance:false,formal_cases_run:0,counts:{total:receipts.length,passed:receipts.length},receipts};
}
if (typeof module !== 'undefined' && require.main === module) console.log(JSON.stringify(selfTest(),null,2));
