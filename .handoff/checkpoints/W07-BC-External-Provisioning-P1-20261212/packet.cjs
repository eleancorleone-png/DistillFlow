'use strict';
// W07-BC-External-Provisioning-P1. Offline request compiler, NOT an evidence
// parser or approval mechanism. No files, network, signing, native or user effects.
// Call packet(lane,profile,history,controlJSON). Only opaque role-control aliases,
// NOT identities/keys/links or original data. Keep populated inventories private.
// node packet.cjs   -> synthetic contract checks; never provisions anything.
const lanes = ['Q01','Q03_FILE','Q03_RT'];
const roles = ['executor','registrar','issuer','revoker','observer','original','floor'];
const controls = ['admin','write','recovery','restore'];
const profiles = ['personal_local_test','formal'];
const histories = ['unknown','none_confirmed','existing_terminal'];
// Control IDs share ONE namespace, including delegated group members, upstream
// recovery operators and effective backup/restore rights. An empty/unknown list
// cannot be used to infer separation. This metadata can only veto, never qualify.
function conflicts(s) {
  if (typeof s !== 'string' || !s.length || s.length>8192 ||
      !/^[a-z0-9":{},_\[\]]+$/.test(s)) return ['CONTROL_UNKNOWN'];
  let r;
  try { r=JSON.parse(s); } catch { return ['CONTROL_UNKNOWN']; }
  const exact=(obj,names)=>obj && typeof obj==='object' && !Array.isArray(obj)
    && Object.keys(obj).join(',')===names.join(',');
  if (!exact(r,roles) || JSON.stringify(r)!==s) return ['CONTROL_UNKNOWN'];
  const seen=new Map(), overlaps=new Set();
  for(const role of roles) {
    if(!exact(r[role],controls)) return ['CONTROL_UNKNOWN'];
    for(const kind of controls) {
      const ids=r[role][kind];
      if(!Array.isArray(ids) || !ids.length || ids.length>16 ||
        !ids.every(id=>typeof id==='string' && /^p[1-9][0-9]{0,5}$/.test(id)) ||
        new Set(ids).size!==ids.length) return ['CONTROL_UNKNOWN'];
      for(const id of ids) {
        if(!seen.has(id)) seen.set(id,new Set());
        for(const other of seen.get(id)) if(other!==role)
          overlaps.add('SHARED_CONTROL:'+other+':'+role);
        seen.get(id).add(role);
      }
    }
  }
  return [...overlaps];
}
// These are out-of-band reference slots; never require self-digests in a signed body.
const binding=['profile','lane','scope','host','boot','contractDigest','candidateDigest',
 'manifestDigest','rootPin','enrollmentDigest','rootObject','rootGeneration','rolePins',
 'clockDomain','resourcePlanDigest','cleanupDigest'];
const runBinding=['attempt','warrantDigest','nonce','notBefore','expires','uses=1'];
const facts={
 Q01:{
  before:['installer trust root independent of broker','commissioned build and ABI manifest',
   'independently held original database and VFS object, slot, per-open generation, fence',
   'protected clock and uninterrupted store lock across D2 read window'],
  after:['same open and process identity','actual bounded effect observation',
   'terminal original and single-consumption readback','close or quarantine result'],
  otherGate:'D2: real 5 store primitives and native production link still required'},
 Q03_FILE:{
  before:['exclusive Q02/FILE/RT window','session and provider identities',
    'exact reviewed FILE mode and enforced aggregate budget','same-generation STOP authority'],
  after:['authentic STOP.LogBuffersLost positive evidence','unchanged raw flags',
   'sealed held original ETL and independent byte readback','cleanup witness'],
  otherGate:'H1: private FILE proposal is not E2 profile; do not strip flags'},
 Q03_RT:{
  before:['exclusive Q02/FILE/RT window','session and provider identities',
    'separately approved isolated non-private RT scope','ready consumer and bounded STOP/drain'],
  after:['native callback originals','same-generation witnessed STOP','natural drain',
    'independently validated positive RealTimeBuffersLost delta','cleanup witness'],
  otherGate:'H1: private logger cannot substitute for authorized RT route'}
};
const ask=(id,source,required)=>({id,source,required});
function packet(lane,profile='personal_local_test',history='unknown',controlJSON='') {
 const stop={gate:79,status:'HOLD_UNKNOWN',prior_effect:'UNKNOWN',authenticated:false,
    authorized:false,qualified:false,register:false,consume:false,dispatch:false,retry:false,
    external_independence:'unverified',native:'not_run',formal_acceptance:false};
 if(!lanes.includes(lane)||!profiles.includes(profile)||!histories.includes(history))
   return {...stop,blocked:['SCOPE'],requests:[]};
 const ns='DF6/W07/'+profile+'/'+lane+'/P1/';
 const blocked=conflicts(controlJSON);
 const plan={...stop,lane,profile,history_claim_only:history,namespace:ns,
   conflict_flags:blocked,blocked:[...blocked,'UNVERIFIED_PROVENANCE','NO_LIVE_PROVIDER'],
   route:blocked.length ? 'CONTROL_REVIEW_ONLY' : 'INDEPENDENT_CHECK_REQUIRED',
   scope:profile==='formal' ? 'External independent controllers and original contract required':
     'Separated local service identities and protected storage may be assessed only as personal; shared admin blocks external trust',
   controls:{roles:[...roles],dimensions:[...controls],
    format:'Canonical compact JSON in listed order. Each role -> each dimension -> nonempty list of aliases p1..p999999. Resolve all aliases out of band, including nested, delegated or inherited rights. Never treat labels as proof.'},
   isolation:'No pooling of enrollments, warrants, role keys, counters, state or readbacks. No namespace alias across profiles, lanes or generations.',
   binding:[...binding],attempt_adds:[...runBinding],
   policy:'Contract-defined raw bytes only. This namespace indexes requests, never changes signed bytes. Reject ambiguous serialization, stale/forked state, aliases or missing inputs. Verify independent authoritative channels directly, never from candidate claims or fixture pins.',
   requests:[
    ask('root','independent installer/registrar plus separate Owner-approved out-of-band pin source',
      ['original root and delegation scope','independently obtained fingerprints for each role','control and recovery inventory verified against effective rights']),
    ask('history','independent custody reader and separate current reference authority',
      ['exact lane ledger scope and freshness challenge','authoritative complete attempt inventory or retained original attempt',
       'fresh protected monotone head outside all original restore/control domains','independently verified revocation and single-use ledger','if a prior attempt exists: actual outcome requires independent corroboration, not a historical label'])],
   approvals:[
    'Select role/control domains and read-only channels only. No contact, trust installation or host change implied.',
    'Separately approve exact lane, original pins, scope, expiry, revocation source and decommission procedure before enrollment. Revoke at source, verify fresh independent denial, preserve originals.',
    'Separate one-attempt Owner authorization after all original gates. No compile, key use, ETW, service or effect follows from this packet.'],
   native_gate:facts[lane].otherGate};
 if(history==='unknown') {
    plan.next='Read back only; absence in Git, missing provider or any uncertainty is not proof of no attempt.';
 } else if(history==='none_confirmed') {
    plan.next='Require independently authenticated absence or genesis before considering fresh registration. No terminal evidence expected for a first attempt.';
    plan.requests.push(
     ask('genesis','separate authoritative registry and independent floor reader',
       ['signed initial checkpoint and complete scope','fresh absence and anti-rollback proof across recovery']),
     ask('enrollment','independently authorized registrar and protected original reader',
       ['original signed enrollment for exact binding','two fresh same-boot held-root readbacks',...facts[lane].before]),
     ask('one_use','distinct warrant issuer, independent revocation registry and consumption authority',
       ['signed warrant bound to original enrollment and exact attempt','two distinct ordered same-boot challenges and current unrevoked ordinal/head','trusted monotone clock within half-open validity','durable atomic unused-to-consumed procedure with independent readback; no retry on unknown']));
 } else {
    plan.next='Retained originals only. Historical review cannot grant a new attempt, reconstruct, re-sign or resolve an effect by itself.';
    plan.requests.push(
     ask('chain','independent custodian plus separately retained fresh floor reader',
       ['original enrollment, warrant and recorded revocation/consumption evidence bound to same attempt',
        'signed adjacent predecessor and successor with exact raw link and next ordinal, or authenticated genesis predecessor',
        'full signed continuity to independently challenged current tip with monotone sequence and no fork',
        'protected originals and independent post-restart readback']),
     ask('terminal','independent native observer plus separate effect corroborator',
       ['exact operation and outcome tied to same attempt and generation',...facts[lane].after]));
 }
 for(const req of plan.requests) req.id=ns+history+'/'+req.id;
 return plan;
}
function test(){
 let n=0;
 const assert=ok=>{ if(!ok)throw Error('P1 test '+(n+1)); n++; };
 const seed=()=>Object.fromEntries(roles.map((role,i)=>[role,
   Object.fromEntries(controls.map(k=>[k,['p'+(i+1)]]))]));
 const s=JSON.stringify(seed()), ids=new Set();
 for(const lane of lanes) for(const profile of profiles) for(const history of histories){
   const p=packet(lane,profile,history,s);
   assert(!p.authorized&&!p.authenticated&&!p.qualified&&!p.register&&!p.consume&&!p.dispatch&&!p.retry&&p.gate===79&&p.prior_effect==='UNKNOWN'&&p.conflict_flags.length===0);
   assert(p.requests.map(q=>q.id.split('/').pop()).join(',')===({unknown:'root,history',none_confirmed:'root,history,genesis,enrollment,one_use',existing_terminal:'root,history,chain,terminal'})[history]);
   assert(p.requests.every(q=>!ids.has(q.id)&&ids.add(q.id)));
   const x=JSON.stringify(p);
   assert(!lanes.filter(l=>l!==lane).some(l=>x.includes(l))&&
     x.includes('LogBuffersLost')===(lane==='Q03_FILE'&&history==='existing_terminal')&&
     x.includes('RealTimeBuffersLost')===(lane==='Q03_RT'&&history==='existing_terminal'));
 }
 for(const [a,b] of [['executor','original'],['original','floor'],['registrar','original'],['issuer','revoker'],['executor','observer']]){
   const r=seed();r[b].restore.push(r[a].admin[0]);
   const p=packet('Q01','personal_local_test','unknown',JSON.stringify(r));
   assert(p.route==='CONTROL_REVIEW_ONLY'&&p.conflict_flags.includes('SHARED_CONTROL:'+a+':'+b)&&!p.dispatch);
 }
 for(const bad of ['',s.replace('["p1"]','[]'),s.replace('p1','p0'),s.replace('{','{"executor":{},'),'null',s+' ',s+s])
   assert(conflicts(bad)[0]==='CONTROL_UNKNOWN');
 const shared=seed();for(const role of roles) shared[role].admin=['p999'];
 assert(conflicts(JSON.stringify(shared)).length===21);
 assert(packet('Q03').blocked[0]==='SCOPE');
 assert(packet('Q01','mixed').blocked[0]==='SCOPE');
 assert(packet('Q01','formal','success').blocked[0]==='SCOPE');
 return {checks:n,unique_scoped_request_ids:ids.size,native:'not_run',qualified:false};
}
module.exports={packet,test};
if(require.main===module) console.log(JSON.stringify(test()));
