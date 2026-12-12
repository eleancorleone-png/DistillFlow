'use strict';
// W07 terminal disposition router, synthetic metadata only. It authenticates nothing.
const lanes=['Q01','Q03_FILE','Q03_RT'], terminals=['RECORDED','FAILED','UNKNOWN'];
const keys=['lane','domain','boot','attempt','object','generation','sourceWire'];
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x)&&!/^0+$/.test(x);
const seq=x=>Number.isSafeInteger(x)&&x>0;
const tok=x=>typeof x==='string'&&/^[a-z0-9_.:-]{1,96}$/.test(x);
function binding(x){return x&&lanes.includes(x.lane)&&tok(x.domain)&&tok(x.boot)&&tok(x.attempt)&&hex(x.object)&&hex(x.generation)&&hex(x.sourceWire);}
function same(a,b){return binding(a)&&binding(b)&&keys.every(k=>a[k]===b[k]);}
function result(reason,historical=null){return {reason,historical,actual_effect:'UNKNOWN',gate:79,execute:false,retry:false,qualified:false};}
function route(x){
 if(!x||!binding(x.binding))return result('BINDING_HOLD');
 if(!x.historical||!terminals.includes(x.historical.kind)||!same(x.binding,x.historical.binding))return result('HISTORY_UNKNOWN');
 const v=x.historical.kind;
 const a=x.prior,b=x.witness;
 if(!a||!b||!same(x.binding,a.binding)||!same(x.binding,b.binding)||
   !hex(a.head)||!hex(b.head)||!hex(b.previous)||!seq(a.seq)||!seq(b.seq)||
   !tok(a.reader)||!tok(b.reader)||a.reader!==b.reader||b.reader===x.writer||
   !terminals.includes(b.kind))return result('UNVERIFIED_EXTERNAL_ANCHOR',v);
 if(b.seq<a.seq)return result('STALE_EXTERNAL_REFERENCE',v);
 if(b.seq===a.seq&&(b.head!==a.head||b.kind!==a.kind))return result('CONFLICT_HOLD',v);
 if(b.seq>a.seq&&(b.seq!==a.seq+1||b.previous!==a.head))return result('CONTINUITY_HOLD',v);
 if(b.kind!==v)return result('CONFLICT_HOLD',v);
 if(v==='UNKNOWN')return result('READ_ONLY_RECONCILE',v);
 if(!x.effect||!same(x.binding,x.effect.binding)||x.effect.witness_head!==b.head||
   !tok(x.effect.reader)||x.effect.reader===x.writer||x.effect.reader===b.reader||
   x.effect.kind!==v)return result('HISTORY_ONLY',v);
 return result('FIXTURE_AGREEMENT_ONLY',v);
}
function run(){
 const cases=[];
 for(const lane of lanes){
  const p={lane,domain:'fixture:local',boot:'fixture:boot1',attempt:'fixture:a1',object:'1'.repeat(64),generation:'2'.repeat(64),sourceWire:'3'.repeat(64)};
  const before='4'.repeat(64),after='5'.repeat(64);
  const base={binding:p,writer:'fixture:writer',historical:{kind:'RECORDED',binding:p},prior:{kind:'UNKNOWN',binding:p,head:before,seq:1,reader:'fixture:witness'},
    witness:{kind:'RECORDED',binding:p,head:after,previous:before,seq:2,reader:'fixture:witness'},
    effect:{kind:'RECORDED',binding:p,witness_head:after,reader:'fixture:observer'}};
  cases.push([base,'FIXTURE_AGREEMENT_ONLY'],[{...base,effect:null},'HISTORY_ONLY'],
    [{...base,historical:{kind:'FAILED',binding:p}},'CONFLICT_HOLD'],
    [{...base,witness:null},'UNVERIFIED_EXTERNAL_ANCHOR'],
    [{...base,witness:{...base.witness,reader:base.writer}},'UNVERIFIED_EXTERNAL_ANCHOR'],
    [{...base,witness:{...base.witness,seq:1}},'CONFLICT_HOLD'],
    [{...base,witness:{...base.witness,seq:3}},'CONTINUITY_HOLD'],
    [{...base,witness:{...base.witness,previous:'7'.repeat(64)}},'CONTINUITY_HOLD'],
    [{...base,witness:{...base.witness,binding:{...p,lane:lanes.find(z=>z!==lane)}}},'UNVERIFIED_EXTERNAL_ANCHOR'],
    [{...base,effect:{...base.effect,reader:base.witness.reader}},'HISTORY_ONLY'],
    [{...base,historical:{...base.historical,kind:'UNKNOWN'},witness:{...base.witness,kind:'UNKNOWN'}},'READ_ONLY_RECONCILE'],
    [{...base,historical:{...base.historical,kind:'FAILED'},witness:{...base.witness,kind:'FAILED'},effect:{...base.effect,kind:'FAILED'}},'FIXTURE_AGREEMENT_ONLY']);
 }
 for(const [x,w] of cases){const y=route(x);if(y.reason!==w||y.actual_effect!=='UNKNOWN'||y.gate!==79||y.execute||y.retry||y.qualified)throw Error(w);}
 return {passed:cases.length,native:'not_run',scope:'synthetic_metadata_only'};
}
module.exports={route,run};
if(require.main===module){console.log(JSON.stringify(run()));process.exitCode=79;}
