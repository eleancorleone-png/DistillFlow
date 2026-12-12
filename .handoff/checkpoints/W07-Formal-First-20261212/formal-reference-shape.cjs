'use strict';
// Prospective draft metadata linter. The linter never evaluates trust, signatures or native facts.
const laneSlots=Object.freeze({Q01:['root','history'],Q03_FILE:['root','history'],Q03_RT:['root','history'],Q04:['contract','root','custody','isolation','run_intent']});
const exact=(o,ks)=>o&&Object.getPrototypeOf(o)===Object.prototype&&Object.keys(o).length===ks.length&&ks.every(k=>Object.hasOwn(o,k));
const sha=s=>typeof s==='string'&&/^[a-f0-9]{64}$/.test(s)&&!/^[0]+$/.test(s);
function lint(lane,p){
 const out=(code,missing=[])=>({lane,code,missing,decision:'HOLD',native:'not_run',authorized:false,authenticated:false,register:false,dispatch:false,qualified:false});
 try{
  const s=Object.hasOwn(laneSlots,lane)?laneSlots[lane]:null;
  if(!s||!exact(p,['profile','lane','class','history','refs'])||p.profile!=='formal'||p.lane!==lane||
     p.class!=='prospective_unissued'||p.history!=='unknown'||!exact(p.refs,s))return out('SCOPE');
  const missing=[];
  const ids=new Set();
  for(const k of s){
   const r=p.refs[k];
   if(r===null){missing.push(k);continue;}
   if(!exact(r,['lane','slot','scope','record_ref','sha256'])||r.lane!==lane||r.slot!==k||r.scope!=='original_ref_only'||
      typeof r.record_ref!=='string'||!/^W07[A-Z0-9_-]{3,44}$/.test(r.record_ref)||!sha(r.sha256)||
      ids.has(r.record_ref)||ids.has(r.sha256))return out('REFERENCE');
   ids.add(r.record_ref);ids.add(r.sha256);
  }
  return missing.length?out('MISSING_ORIGINAL_REFERENCES',missing):out('REFERENCES_PRESENT_NOT_VERIFIED');
 }catch{return out('MALFORMED');}
}
function test(){
 let total=0;const ids=[];
 for(const [lane,slots] of Object.entries(laneSlots)){
  const p={profile:'formal',lane,class:'prospective_unissued',history:'unknown',
   refs:Object.fromEntries(slots.map((k,i)=>[k,{lane,slot:k,scope:'original_ref_only',record_ref:'W07_TEST_'+i,sha256:String(i+1).repeat(64)}]))};
  function check(code,mut=()=>{},missing=[]){const q=JSON.parse(JSON.stringify(p));mut(q);const before=JSON.stringify(q);const o=lint(lane,q);
   if(o.code!==code||o.decision!=='HOLD'||JSON.stringify(o.missing)!==JSON.stringify(missing)||
      [o.authorized,o.authenticated,o.register,o.dispatch,o.qualified].some(x=>x!==false)||JSON.stringify(q)!==before)throw Error(lane+':'+code);total++;}
  check('REFERENCES_PRESENT_NOT_VERIFIED');
  check('SCOPE',x=>x.profile='personal_local_test');check('SCOPE',x=>x.history='none_confirmed');
  check('SCOPE',x=>x.class='issued');check('SCOPE',x=>x.extra=true);
  check('MISSING_ORIGINAL_REFERENCES',x=>{for(const k of slots)x.refs[k]=null;},slots);
  for(const k of slots){
   check('MISSING_ORIGINAL_REFERENCES',x=>x.refs[k]=null,[k]);
   check('SCOPE',x=>delete x.refs[k]);
   check('REFERENCE',x=>x.refs[k].lane='Q02');
   check('REFERENCE',x=>x.refs[k].slot='incorrect');
   check('REFERENCE',x=>x.refs[k].scope='personal_local_test');
   check('REFERENCE',x=>x.refs[k].sha256='0'.repeat(64));
   check('REFERENCE',x=>x.refs[k].record_ref='C:\\w07\\private');
   check('REFERENCE',x=>x.refs[k].verified=true);
  }
  check('REFERENCE',x=>x.refs[slots[1]].record_ref=x.refs[slots[0]].record_ref);
  check('REFERENCE',x=>x.refs[slots[1]].sha256=x.refs[slots[0]].sha256);
  ids.push(lane);
 }
 if(lint('Q02',{}).code!=='SCOPE')throw Error('Q02 separate');
 return {total:total+1,passed:total+1,lanes:ids,decision:'HOLD',native:'not_run',formal_acceptance:false};
}
module.exports={lint,test};
