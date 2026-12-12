'use strict';
// Q01 D1 link-readiness routing only; does not parse native symbols or authenticate claims.
// Inputs are metadata from separately authenticated inventories; no paths, keys or execution.
const outer=['borrow','verify','live','retire'];
const store=['acquire','consume','read_current','terminal','finish'];
const exact=(x,list)=>Array.isArray(x)&&x.length===list.length&&new Set(x).size===list.length&&list.every(k=>x.includes(k));
const pin=x=>typeof x==='string'&&/^[0-9a-f]{64}$/.test(x)&&!/^0+$/.test(x);
const sourcePin='7cdeeb0bd368e37b4f0245666af09744c921eb5a7239dfe99a3d46dc5e91f7a5';
const brokerPin='bb7d2e8af509fac2322d9c59dc5752678a1587d87547073a2037934a154d5564';
const result=(reason,missing=[])=>({gate:79,reason,missing,link:false,dispatch:false,qualified:false});
function plan(x) {
 if(!x||x.lane!=='Q01'||x.abi!=='Windows-x64-pinned'||
    x.d1!==sourcePin||x.broker!==brokerPin||!exact(x.outer,outer))return result('SOURCE_OR_ABI_HOLD');
 if(x.priorEffect!=='none_confirmed'&&x.priorEffect!=='existing_terminal')return result('READ_ONLY_RECONCILE');
 if(!exact(x.sealed,store))return result('STORE_SYMBOLS_HOLD',store.filter(k=>!Array.isArray(x.sealed)||!x.sealed.includes(k)));
 if(!pin(x.installation)||!pin(x.issuer)||!pin(x.observer)||!pin(x.custodian)||
    new Set([x.issuer,x.observer,x.custodian]).size!==3)return result('PROVENANCE_HOLD');
 if(!Number.isSafeInteger(x.generation)||x.generation<1||!Number.isSafeInteger(x.fence)||x.fence<1)return result('GENERATION_HOLD');
 return result('REQUIRES_INDEPENDENT_AUTHENTICATION_AND_EXACT_LINK_APPROVAL');
}
function run(){
 const bas={lane:'Q01',abi:'Windows-x64-pinned',d1:sourcePin,broker:brokerPin,outer,
   priorEffect:'none_confirmed',sealed:store,installation:'1'.repeat(64),issuer:'2'.repeat(64),observer:'3'.repeat(64),custodian:'4'.repeat(64),generation:1,fence:1};
 const suite=[
 [bas,'REQUIRES_INDEPENDENT_AUTHENTICATION_AND_EXACT_LINK_APPROVAL'],
 [{...bas,priorEffect:'existing_terminal'},'REQUIRES_INDEPENDENT_AUTHENTICATION_AND_EXACT_LINK_APPROVAL'],
 [{...bas,lane:'Q03_FILE'},'SOURCE_OR_ABI_HOLD'],
 [{...bas,abi:'Linux-x64'},'SOURCE_OR_ABI_HOLD'],
 [{...bas,d1:'a'.repeat(64)},'SOURCE_OR_ABI_HOLD'],
 [{...bas,broker:'b'.repeat(64)},'SOURCE_OR_ABI_HOLD'],
 [{...bas,outer:['borrow','verify','live','live']},'SOURCE_OR_ABI_HOLD'],
 [{...bas,priorEffect:'unknown'},'READ_ONLY_RECONCILE'],
 [{...bas,priorEffect:null},'READ_ONLY_RECONCILE'],
 [{...bas,sealed:[]},'STORE_SYMBOLS_HOLD'],
 [{...bas,sealed:['acquire','consume','read_current','terminal','terminal']},'STORE_SYMBOLS_HOLD'],
 [{...bas,observer:bas.issuer},'PROVENANCE_HOLD'],
 [{...bas,custodian:'0'.repeat(64)},'PROVENANCE_HOLD'],
 [{...bas,installation:'f'},'PROVENANCE_HOLD'],
 [{...bas,generation:0},'GENERATION_HOLD'],
 [{...bas,fence:true},'GENERATION_HOLD']
 ];
 for(const [x,w] of suite){const r=plan(x);if(r.reason!==w||r.gate!==79||r.link||r.dispatch||r.qualified)throw Error('unexpected '+w);}
 return {passed:suite.length,native:'not_run',scope:'fixture_only'};
}
module.exports={plan,run};
if(require.main===module){console.log(JSON.stringify(run()));process.exitCode=79;}
