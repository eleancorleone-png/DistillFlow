'use strict';
// RT terminal envelope synthetic proof shape. Does not operate or grant tracing.
const exact=(o,s)=>o&&Object.getPrototypeOf(o)===Object.prototype&&Object.keys(o).length===s.split(' ').length&&s.split(' ').every(k=>Object.hasOwn(o,k));
const fields='host boot lane generation lease attempt root session enrollment warrant seal observer';
const match=(a,b)=>exact(a,fields)&&exact(b,fields)&&fields.split(' ').every(k=>a[k]===b[k]);
const key=x=>typeof x==='string'&&/^T_[A-Z0-9_]{1,32}$/.test(x);
const u32=x=>Number.isInteger(x)&&x>=0&&x<=0xffffffff;
function check(scope,controller,writer,witness,joined,stopRowsReadback){
 const hold=reason=>({reason,decision:'HOLD',native:'not_run',authorize:false,dispatch:false,release:false,retry:false,qualified:false});
 try{
  if(!exact(scope,fields)||scope.lane!=='Q03_RT'||!key(controller)||controller===scope.observer||
     !Object.values(scope).filter(x=>x!=='Q03_RT').every(key)||new Set(Object.values(scope)).size!==12||
     Object.values(scope).includes(controller))return hold('SCOPE');
  if(!exact(joined,'reason decision native authorized dispatch release retry qualified')||joined.reason!=='JOIN_SHAPE_ONLY'||joined.decision!=='HOLD'||joined.native!=='not_run'||
     [joined.authorized,joined.dispatch,joined.release,joined.retry,joined.qualified].some(x=>x!==false))return hold('JOIN');
  if(writer===witness)return hold('ROLES');
  for(const [a,actor] of [[writer,controller],[witness,scope.observer]]){
   if(!exact(a,'scope actor stopCalls status effect stopRecord sealRecord rtLost fileLost')||!match(a.scope,scope)||a.actor!==actor)return hold('BIND');
   if(a.stopCalls!==1||a.status!==0||a.effect!=='sealed_once')return hold('TERMINAL');
   if(!key(a.stopRecord)||!key(a.sealRecord)||a.stopRecord===a.sealRecord||
      Object.values(scope).includes(a.stopRecord)||Object.values(scope).includes(a.sealRecord)||
      [a.stopRecord,a.sealRecord].includes(controller))return hold('ORIGIN');
   if(!u32(a.rtLost)||a.rtLost===0||a.fileLost!==0)return hold('COUNTER');
  }
  if(!exact(stopRowsReadback,'count rtLost fileLost stopRecord sealRecord')||stopRowsReadback.count!==1||
     ['rtLost','fileLost','stopRecord','sealRecord'].some(k=>writer[k]!==witness[k]||witness[k]!==stopRowsReadback[k]))return hold('READBACK');
  return hold('TERMINAL_ENVELOPE_SHAPE_ONLY');
 }catch{return hold('MALFORMED');}
}
function test(){
 const scope=Object.fromEntries(fields.split(' ').map(k=>[k,'T_'+k.toUpperCase()]));scope.lane='Q03_RT';
 const a={scope,actor:'T_CTRL',stopCalls:1,status:0,effect:'sealed_once',stopRecord:'T_RAW_STOP',sealRecord:'T_RAW_SEAL',rtLost:5,fileLost:0};
 const b={...a,actor:scope.observer};
 const j={reason:'JOIN_SHAPE_ONLY',decision:'HOLD',native:'not_run',authorized:false,dispatch:false,release:false,retry:false,qualified:false};
 const r={count:1,rtLost:5,fileLost:0,stopRecord:a.stopRecord,sealRecord:a.sealRecord};let count=0;
 function t(want,m=()=>{}){const x=JSON.parse(JSON.stringify({scope,a,b,j,r,ctrl:'T_CTRL'}));m(x);const before=JSON.stringify(x),o=check(x.scope,x.ctrl,x.a,x.b,x.j,x.r);if(o.reason!==want||o.decision!=='HOLD'||o.native!=='not_run'||[o.authorize,o.dispatch,o.release,o.retry,o.qualified].some(x=>x!==false)||JSON.stringify(x)!==before)throw Error(want+':'+o.reason);count++;}
 t('TERMINAL_ENVELOPE_SHAPE_ONLY');
 t('SCOPE',x=>x.scope.lane='Q03_FILE');t('SCOPE',x=>x.ctrl=x.scope.observer);
 for(const k of ['authorized','dispatch','release','retry','qualified'])t('JOIN',x=>x.j[k]=true);
 t('ROLES',x=>x.b=x.a);
 for(const side of ['a','b']){
  for(const k of fields.split(' '))t('BIND',x=>x[side].scope[k]='T_OLD');
  t('BIND',x=>x[side].actor='T_OLD');
  for(const status of [234,2401,null])t('TERMINAL',x=>x[side].status=status);
  t('TERMINAL',x=>x[side].stopCalls=2);t('TERMINAL',x=>x[side].effect='unknown');
  t('ORIGIN',x=>x[side].sealRecord=x[side].stopRecord);
  t('COUNTER',x=>x[side].rtLost=0);t('COUNTER',x=>x[side].fileLost=1);
 }
 for(const k of ['count','rtLost','fileLost','stopRecord','sealRecord'])t('READBACK',x=>delete x.r[k]);
 t('READBACK',x=>x.r.count=2);t('READBACK',x=>x.b.stopRecord='T_OTHER');
 t('READBACK',x=>x.b.rtLost=2);
 return {total:count,passed:count,decision:'HOLD',native:'not_run',qualified:false};
}
module.exports={check,test};