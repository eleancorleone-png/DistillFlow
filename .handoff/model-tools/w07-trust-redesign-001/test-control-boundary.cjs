"use strict";
const {assess,CRITICAL,OWNER_STACK}=require('./control-boundary.cjs');
function test() {
 const edge=(all,target,kind='admin')=>({all,target,kind});
 const domainNames=CRITICAL.map(x=>'external_'+x);
 const goals=CRITICAL.map((target,i)=>edge([domainNames[i]],target));
 const nodes=[...CRITICAL,...OWNER_STACK,...domainNames,'backup','outsider','owner_cloud','fresh_backup'];
 const spec=(rules=[],extra={})=>({nodes,rules:[...goals,...rules],complete:true,control_evidence_verified:true,...extra});
 let cases=0;
 const expect=(label,m,status,check=()=>true)=>{const a=assess(m);
   if(a.status!==status||a.formal_acceptance!==false||a.authorizes_native_effect!==false||!check(a))
     throw Error(label+': '+JSON.stringify(a));
   cases++;
 };
 for (const target of CRITICAL) {
   expect('direct '+target,spec([edge(['owner'],target)]),'BLOCKED_COMMON_CONTROL',a=>a.owner_can_control.includes(target));
   expect('restore '+target,spec([edge(['owner'],'backup','recovery'),edge(['backup'],target,'restore')]),'BLOCKED_COMMON_CONTROL');
   expect('threshold '+target,spec([edge(['owner','outsider'],target,'quorum')]),'DOCUMENTARY_GRAPH_NO_KNOWN_COMMON_OWNER_PATH',a=>a.owner_unilateral_control_blocked===false);
 }
 expect('stack only',spec([edge(['system'],'observer_origin','runtime')]),'BLOCKED_COMMON_CONTROL',
        a=>a.owner_can_control.length===0&&a.same_host_stack_can_control.includes('observer_origin'));
 expect('two aliases under owner',spec([edge(['owner'],'owner_cloud'),edge(['owner','owner_cloud'],'current_head','quorum')]),'BLOCKED_COMMON_CONTROL');
 expect('same restore admin path',spec([edge(['administrator'],'root_recovery','recovery')]),'BLOCKED_COMMON_CONTROL');
 expect('cache-only inventory',spec([], {complete:false}),'UNVERIFIED_CONTROL_OR_RECOVERY');
 expect('no effective rights evidence',spec([], {control_evidence_verified:false}),'UNVERIFIED_CONTROL_OR_RECOVERY');
 expect('known negative survives incomplete inventory',spec([edge(['owner'],'custody')],{complete:false}),'BLOCKED_COMMON_CONTROL');
 expect('edge referencing unknown principal',spec([edge(['elsewhere'],'custody')]),'INVALID_INPUT');
 expect('invalid claimed boolean',spec([], {complete:1}),'INVALID_INPUT');
 expect('duplicate nodes',spec([], {nodes:[...nodes,'owner']}),'INVALID_INPUT');
 expect('no unbound ambient grant',spec([edge([],'current_head','quorum')]),'INVALID_INPUT');
 expect('self-reported true without role edges',spec([],{rules:[]}),'UNVERIFIED_CONTROL_OR_RECOVERY');
 expect('single external controller of all authorities',spec(CRITICAL.map(x=>edge(['outsider'],x))),
        'SHARED_CONTROL_REQUIRES_ROLE_REVIEW',a=>a.owner_unilateral_control_blocked===false);
 expect('clean graph maximum promotion',spec(),'DOCUMENTARY_GRAPH_NO_KNOWN_COMMON_OWNER_PATH',
        a=>a.real_control_boundaries_verified_by_program===false&&!a.owner_unilateral_control_blocked);
 return {cases,scope:'synthetic documentary controls only',native:'not_run',formal_acceptance:false};
}
if(require.main===module)console.log(JSON.stringify(test()));
module.exports={test};
