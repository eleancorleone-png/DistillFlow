"use strict";
// Documentary control graph for defensive feasibility only. No network, effects,
// credentials, native probes, authorization, or formal qualification.
// An edge says a principal already controlling *all* requirements can change a
// target directly or through its effective admin/recovery/restore processes.
const CRITICAL = ['issuer','revocation','observer_origin','custody',
                  'current_head','root_recovery','verification'];
const OWNER_STACK = ['owner','administrator','system','candidate'];
const ID = /^[a-z][a-z0-9_]{0,63}$/;
const ALLOWED = new Set(['admin','recovery','restore','runtime','quorum']);
function uniqueIds(xs) {
  return Array.isArray(xs) && xs.length <= 128 &&
    xs.every(x=>typeof x==='string'&&ID.test(x)) && new Set(xs).size===xs.length;
}
function assess(m) {
  const never={formal_acceptance:false, authorizes_native_effect:false,
               independent_review_qualified:false};
  const hold=(why)=>({...never,status:why, owner_unilateral_control_blocked:false});
  if(!m||!uniqueIds(m.nodes)||!Array.isArray(m.rules)||m.rules.length>256 ||
      typeof m.complete!=='boolean'||typeof m.control_evidence_verified!=='boolean') return hold('INVALID_INPUT');
  const ns=new Set(m.nodes);
  if([...CRITICAL,...OWNER_STACK].some(x=>!ns.has(x))) return hold('INVALID_INPUT');
  if(m.rules.some(r=>!r||!uniqueIds(r.all)||r.all.length===0||
       r.all.some(x=>!ns.has(x))||!ns.has(r.target)||!ALLOWED.has(r.kind))) return hold('INVALID_INPUT');
  function closure(seeds) {
    const out=new Set(seeds);
    let more=true;
    while(more) {
      more=false;
      for(const r of m.rules) if(!out.has(r.target)&&r.all.every(n=>out.has(n))){
        out.add(r.target); more=true;
      }
    }
    return CRITICAL.filter(x=>out.has(x));
  }
  const owner=closure(['owner']);
  const stack=closure(OWNER_STACK);
  const result={...never,owner_can_control:owner,same_host_stack_can_control:stack,
                owner_unilateral_control_blocked:false};
  if(owner.length||stack.length) return {...result,status:'BLOCKED_COMMON_CONTROL'};
  const missing = CRITICAL.filter(node=>!m.rules.some(rule=>rule.target===node));
  if(!m.complete||!m.control_evidence_verified||missing.length)
    return {...result,status:'UNVERIFIED_CONTROL_OR_RECOVERY',missing_documentary_targets:missing};
  // Omitted controller routes and self-reported evidence booleans never prove
  // real independence. Identify potential conflicts for normative role review.
  const common_actual_verification_required = m.nodes.filter(n=>!CRITICAL.includes(n))
    .map(n=>[n,closure([n])]).filter(([,targets])=>targets.length>1);
  if(common_actual_verification_required.length)
    return {...result,status:'SHARED_CONTROL_REQUIRES_ROLE_REVIEW',common_actual_verification_required};
  return {...result,status:'DOCUMENTARY_GRAPH_NO_KNOWN_COMMON_OWNER_PATH',
          real_control_boundaries_verified_by_program:false};
}
module.exports={assess,CRITICAL,OWNER_STACK};
