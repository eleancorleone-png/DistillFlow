'use strict';
// Scoped synthetic FILE proof-shape routing. No decoding, filesystem, ETW, or authorization.
const fields=(x,s)=>x&&Object.getPrototypeOf(x)===Object.prototype&&Object.keys(x).length===s.split(' ').length&&s.split(' ').every(k=>Object.hasOwn(x,k));
const bind='attempt host boot generation lease session object original path';
const label=v=>typeof v==='string'&&/^T_[A-Z0-9_]{1,32}$/.test(v);
const uint=v=>Number.isInteger(v)&&v>=0&&v<=0xffffffff;
const eq=(a,b,s)=>fields(a,s)&&fields(b,s)&&s.split(' ').every(k=>a[k]===b[k]);
const hold=(reason,next='NO_EFFECT')=>({reason,next,decision:'HOLD',native:'not_run',authorize:false,acquire:false,release:false,retry:false,qualified:false});
function route(plan,first,second){
 try{
  if(!fields(plan,'lane profile binding controller observer')||plan.lane!=='Q03_FILE'||
     !fields(plan.binding,bind)||!Object.values(plan.binding).every(label)||
     new Set(Object.values(plan.binding)).size!==9||
     !label(plan.controller)||!label(plan.observer)||plan.controller===plan.observer||
     Object.values(plan.binding).some(x=>x===plan.controller||x===plan.observer))return hold('SCOPE');
  const spec=plan.profile==='SEQUENTIAL_E2'?['E2',1]:plan.profile==='PRIVATE_E3'?['E3',0x20801]:null;
  if(!spec)return hold('PROFILE');
  if(first===second)return hold('ROLE');
  for(const [r,role] of [[first,plan.controller],[second,plan.observer]]){
   if(!fields(r,'binding actor adapter stopCalls status modes LogBuffersLost RealTimeBuffersLost EventsLost headerFileLost')||
      !eq(r.binding,plan.binding,bind)||r.actor!==role)return hold('READBACK','ORIGINAL_READBACK_ONLY');
   if(r.stopCalls!==1||r.status!==0)return hold('STOP_UNKNOWN','ORIGINAL_READBACK_ONLY');
   if(r.adapter!==spec[0]||!Array.isArray(r.modes)||r.modes.length!==3||
      [0,1,2].some(i=>r.modes[i]!==spec[1]))return hold('ROUTE');
   if(!uint(r.LogBuffersLost)||!uint(r.EventsLost)||!uint(r.headerFileLost)||
      r.RealTimeBuffersLost!==0||r.headerFileLost!==r.LogBuffersLost)return hold('COUNTERS');
  }
  if(first.EventsLost!==second.EventsLost||
     first.LogBuffersLost!==second.LogBuffersLost)return hold('DIVERGENCE','ORIGINAL_READBACK_ONLY');
  if(first.LogBuffersLost===0)return hold('NO_FILE_LOSS');
  return hold(spec[0]==='E2'?'E2_SHAPE_ONLY':'E3_SHAPE_ONLY');
 }catch{return hold('MALFORMED');}
}
function test(){
 let count=0;
 for(const [profile,adapter,mode] of [['SEQUENTIAL_E2','E2',1],['PRIVATE_E3','E3',0x20801]]){
  const binding=Object.fromEntries(bind.split(' ').map(k=>[k,'T_'+k.toUpperCase()]));
  const plan={lane:'Q03_FILE',profile,binding,controller:'T_CTRL',observer:'T_OBS'};
  const a={binding,actor:plan.controller,adapter,stopCalls:1,status:0,modes:[mode,mode,mode],LogBuffersLost:2,RealTimeBuffersLost:0,EventsLost:3,headerFileLost:2};
  const b={...a,actor:plan.observer};
  function check(reason,m=()=>{}){const x=JSON.parse(JSON.stringify({p:plan,a,b}));m(x);const before=JSON.stringify(x);const o=route(x.p,x.a,x.b);if(o.reason!==reason||o.decision!=='HOLD'||[o.authorize,o.acquire,o.release,o.retry,o.qualified].some(x=>x!==false)||before!==JSON.stringify(x))throw Error(reason+':'+o.reason);++count;}
  check(adapter+'_SHAPE_ONLY');
  check('SCOPE',x=>x.p.lane='Q03_RT');
  check('PROFILE',x=>x.p.profile='UNKNOWN');
  check('ROLE',x=>x.b=x.a);
  check('ROUTE',x=>x.b.adapter=adapter==='E2'?'E3':'E2');
  for(const side of ['a','b']){
   for(const k of bind.split(' '))check('READBACK',x=>x[side].binding[k]='T_OTHER');
   check('READBACK',x=>x[side].actor='T_OTHER');
   for(let i=0;i<3;i++)for(const v of [mode===1?0x20801:1,0x100,mode|0x100])check('ROUTE',x=>x[side].modes[i]=v);
   for(const status of [234,2401,5,null])check('STOP_UNKNOWN',x=>x[side].status=status);
   check('STOP_UNKNOWN',x=>x[side].stopCalls=2);
   check('COUNTERS',x=>x[side].RealTimeBuffersLost=1);
   check('COUNTERS',x=>x[side].headerFileLost=0);
   check('COUNTERS',x=>x[side].EventsLost=-1);
  }
  check('DIVERGENCE',x=>x.b.EventsLost++);
  check('DIVERGENCE',x=>{x.b.LogBuffersLost--;x.b.headerFileLost--;});
  check('NO_FILE_LOSS',x=>{for(const y of [x.a,x.b]){y.LogBuffersLost=0;y.headerFileLost=0;}});
 }
 return {passed:count,total:count,native:'not_run',decision:'HOLD',qualified:false};
}
module.exports={route,test};
