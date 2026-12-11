'use strict';
// Pure deterministic oracle over constructed observations. No capture, verifier, clock or network.
const assert=require('node:assert/strict');
const plan={target:'tab-A/thread-A',case:'prearm-case-A',readSlot:'slot-A',attempt:'attempt-A',
  pre:'public-marker-A',window:10,deadline:80};
const envelope={mode:'ordinary-web',target:plan.target,case:plan.case,ability:'independent-live-read-only',
  continuous:true,visiblePrompts:true,fullInputCoverage:true,custody:'accepted-current'};
const base=[['start',0],['prestart',1,plan.pre],['send',2],['terminal',18,'commit-marker-Z'],['end',29]];
const event=(data)=>data.map(([kind,t,mark],i)=>({kind,t,mark,n:i+1,target:plan.target,case:plan.case}));
const origin={slot:plan.readSlot,attempt:plan.attempt,readMode:'independent-whole-slot',
  readAfterEnd:true,receipt:1,effect:1,otherAttempts:0,postCommitOnly:true,terminalMarker:'commit-marker-Z',sourceComplete:true};
const hist={target:plan.target,case:plan.case,pre:plan.pre,final:'commit-marker-Z',exact:true,isWork:false};
function assess(m,ev,authority,h){
 if(!m||m.ability!=='independent-live-read-only'||m.mode!=='ordinary-web'||m.custody!=='accepted-current'||
     m.target!==plan.target||m.case!==plan.case||m.continuous!==true||m.visiblePrompts!==true||m.fullInputCoverage!==true)return 'HOLD_WITNESS';
 if(!Array.isArray(ev)||ev.length!==5||ev.some((e,i)=>e?.n!==i+1||!Number.isSafeInteger(e?.t)||e.t<0||(i&&e.t<=ev[i-1].t)||
     e.target!==plan.target||e.case!==plan.case||e.kind!==['start','prestart','send','terminal','end'][i]))return 'HOLD_TRACE';
 if(ev[1].mark!==plan.pre||typeof ev[3].mark!=='string'||!ev[3].mark||ev[3].mark===plan.pre)return 'HOLD_MARKER';
 if(ev[3].t>plan.deadline||ev[4].t-ev[3].t<plan.window)return 'HOLD_WINDOW';
 if(authority?.readMode!=='independent-whole-slot'||authority.slot!==plan.readSlot||authority.attempt!==plan.attempt||
    authority.readAfterEnd!==true||authority.receipt!==1||authority.effect!==1||authority.otherAttempts!==0||
    authority.postCommitOnly!==true||authority.sourceComplete!==true||authority.terminalMarker!==ev[3].mark)return 'HOLD_RECEIPT';
 if(!h||h.isWork!==false||h.exact!==true||h.target!==plan.target||h.case!==plan.case||h.pre!==plan.pre||h.final!==ev[3].mark)return 'HOLD_HISTORY';
 return 'SYNTHETIC_WINDOW_MATCH';
}
const add=(kind,t)=>event([...base,[kind,t]].sort((a,b)=>a[1]-b[1]));
const e=event(base),cases=[
 ['clean','SYNTHETIC_WINDOW_MATCH'],
 ['operator-submitted clip alone','HOLD_WITNESS',{...envelope,ability:'manual-clip'}],
 ['official history alone','HOLD_WITNESS',{...envelope,ability:'official-history'}],
 ['input monitor cannot see prompts','HOLD_WITNESS',{...envelope,visiblePrompts:false}],
 ['can operate target','HOLD_WITNESS',{...envelope,ability:'writer'}],
 ['missing prestart','HOLD_TRACE',envelope,event(base.filter(x=>x[0]!=='prestart'))],
 ['unbound prestart','HOLD_MARKER',envelope,e.map(x=>x.kind==='prestart'?{...x,mark:'wrong'}:x)],
 ['second send','HOLD_TRACE',envelope,add('send',5)],
 ['unanswered popup','HOLD_TRACE',envelope,add('prompt',8)],
 ['late confirmation after terminal','HOLD_TRACE',envelope,add('prompt',24)],
 ['late send after terminal','HOLD_TRACE',envelope,add('send',26)],
 ['visibility lost briefly','HOLD_TRACE',envelope,add('visibility-gap',23)],
 ['same URL different stable tab','HOLD_TRACE',envelope,e.map(x=>x.kind==='terminal'?{...x,target:'tab-B/thread-A'}:x)],
 ['terminal only repeats public premarker','HOLD_MARKER',envelope,e.map(x=>x.kind==='terminal'?{...x,mark:plan.pre}:x)],
 ['stopped capture at terminal','HOLD_WINDOW',envelope,e.map(x=>x.kind==='end'?{...x,t:19}:x)],
 ['post-terminal ledger not queried','HOLD_RECEIPT',envelope,e,{...origin,readAfterEnd:false}],
 ['excess late effect','HOLD_RECEIPT',envelope,e,{...origin,effect:2}],
 ['extra unmatched attempt','HOLD_RECEIPT',envelope,e,{...origin,otherAttempts:1}],
 ['actual original receipt differs','HOLD_RECEIPT',envelope,e,{...origin,terminalMarker:'other'}],
 ['terminal saved anchor truncated without exact marker','HOLD_HISTORY',envelope,e,origin,{...hist,exact:false}],
 ['Web versus Work not resolved','HOLD_HISTORY',envelope,e,origin,{...hist,isWork:null}],
];
for(const [name,want,m=envelope,ev=e,a=origin,h=hist] of cases)assert.equal(assess(m,ev,a,h),want,name);
console.log(JSON.stringify({scope:'offline_fixed_witness_cases',passed:cases.length,live:false,allowedToLaunch:false}));
