'use strict';
// Offline RT evidence-shape join. Never reserves a slot or authorizes a native effect.
const keys=x=>x.split(' ');
const exact=(o,s)=>o&&Object.getPrototypeOf(o)===Object.prototype&&Object.keys(o).length===keys(s).length&&keys(s).every(k=>Object.hasOwn(o,k));
const eq=(a,b,s)=>exact(a,s)&&exact(b,s)&&keys(s).every(k=>a[k]===b[k]);
const bindFields='attempt boot generation lane root session';
const pinFields='controller collector provider challenge process context issued expires';
const tuple=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&a.every((v,i)=>Object.hasOwn(a,i)&&Object.hasOwn(b,i)&&v===b[i]);
const hold=reason=>({reason,decision:'HOLD',native:'not_run',authorized:false,dispatch:false,release:false,retry:false,qualified:false});
function join(p,pin,slot,acks,prefix,tail,props,f2,drain){
 try{
  if(f2.prefix(p,pin,slot,acks,prefix).reason!=='CALLBACK_PREFIX_ONLY')return hold('PREFIX');
  if(!exact(props,'requested readback'))return hold('FILE_TARGET');
  for(const v of [props.requested,props.readback]){
   if(!exact(v,'bind mode LogFileNameOffset fileTarget')||
      !eq(v.bind,prefix.collector.stream.bind,bindFields)||v.mode!==0x100||
      v.LogFileNameOffset!==0||v.fileTarget!==null)return hold('FILE_TARGET');
  }
  if(!exact(tail,'pin collector observer')||!eq(tail.pin,pin,pinFields))return hold('WINDOW');
  for(const key of ['collector','observer']){
    const a=prefix[key],z=tail[key];
    if(!exact(z,'actor handle stream')||z.actor!==a.actor||z.handle!==a.handle||
       !exact(z.stream,'bind role rows')||!eq(z.stream.bind,a.stream.bind,bindFields)||
       z.stream.role!==a.stream.role||!Array.isArray(z.stream.rows)||
       z.stream.rows.length<8||z.stream.rows.length>64||
       !a.stream.rows.every((row,i)=>tuple(row,z.stream.rows[i])))return hold('CONTINUITY');
  }
  const r=drain.replay({bind:tail.collector.stream.bind,issued:pin.issued,expires:pin.expires},tail.collector.stream,tail.observer.stream);
  if(r.fixtureMatch!==true||!Number.isSafeInteger(r.counts?.rtDelta)||r.counts.rtDelta<=0||
     !Number.isSafeInteger(r.counts?.events)||r.counts.events>p.markers)return hold('DRAIN');
  return hold('JOIN_SHAPE_ONLY');
 }catch{return hold('MALFORMED');}
}
function run(h1,f2,interlock,drain){
 const clone=x=>JSON.parse(JSON.stringify(x));
 const [p,r,empty]=h1.fixture('Q03_RT'),s=p.scope;
 const binding=Object.fromEntries(keys('host boot lane generation lease').map(k=>[k,s[k]]));
 const slot=interlock.apply(empty,{kind:'prepare',binding,history:p.history,intent:'scoped_metadata_only'}).state;
 const pin={controller:'T_CTRL',collector:'T_COL',provider:'T_PROV',challenge:'T_NONCE',process:'T_PROC',context:'T_CTX',issued:0,expires:100};
 const acks=[[pin.collector,'COLLECTOR_ARMED'],[s.observer,'OBSERVER_READBACK'],[pin.controller,'FRESH_RECHECK']].map(([actor,kind],tick)=>({actor,kind,scope:s,pin,tick,effects:0,route:[256,'REAL_TIME','EVENT_RECORD','BUFFER_CONTINUE',null]}));
 function w(actor,original){const stream=clone(original);stream.rows=stream.rows.map(([i,t,...x])=>[i,t+3,...x]);return {actor,handle:'T_HANDLE',stream};}
 const tail={pin,collector:w(pin.collector,r.result.consumer),observer:w(s.observer,r.result.observer)};
 function head(v){return {...v,scope:s,pin,stream:{...v.stream,rows:v.stream.rows.slice(0,7)},marker:[pin.provider,pin.process,pin.context,pin.challenge,'T_M1',64]};}
 const prefix={collector:head(tail.collector),observer:head(tail.observer)}, props={requested:{bind:tail.collector.stream.bind,mode:256,LogFileNameOffset:0,fileTarget:null},readback:{bind:tail.observer.stream.bind,mode:256,LogFileNameOffset:0,fileTarget:null}};
 const origin={p,pin,slot,acks,prefix,tail,props};let total=0;
 function test(reason,change=()=>{}){const x=clone(origin);change(x);const before=JSON.stringify(x);const o=join(x.p,x.pin,x.slot,x.acks,x.prefix,x.tail,x.props,f2,drain);if(o.reason!==reason||o.decision!=='HOLD'||o.native!=='not_run'||[o.authorized,o.dispatch,o.release,o.retry,o.qualified].some(v=>v!==false)||before!==JSON.stringify(x))throw Error(reason+': '+o.reason);total++;}
 test('JOIN_SHAPE_ONLY');
 for(const phase of ['EMPTY','UNKNOWN','DRAIN_REQUIRED'])test('PREFIX',x=>x.slot.phase=phase);
 test('PREFIX',x=>x.acks.pop());
 for(const side of ['requested','readback']){
  for(const value of [1,32,false,null,'0'])test('FILE_TARGET',x=>x.props[side].LogFileNameOffset=value);
  test('FILE_TARGET',x=>delete x.props[side].LogFileNameOffset);
  test('FILE_TARGET',x=>x.props[side].fileTarget='fixture.etl');
  test('FILE_TARGET',x=>x.props[side].bind.generation='T_OLD');
  test('FILE_TARGET',x=>x.props[side].mode=1);
 }
 for(const k of keys(pinFields))test('WINDOW',x=>x.tail.pin[k]='T_OLD');
 for(const side of ['collector','observer']){
  for(const k of keys(bindFields))test('CONTINUITY',x=>x.tail[side].stream.bind[k]='T_OLD');
  for(const k of ['actor','handle'])test('CONTINUITY',x=>x.tail[side][k]='T_OLD');
  test('CONTINUITY',x=>x.tail[side].stream.role='other');
  for(let i=0;i<7;i++)test('CONTINUITY',x=>x.tail[side].stream.rows[i][1]++);
  test('CONTINUITY',x=>x.tail[side].stream.rows.pop()&& (x.tail[side].stream.rows.length=7));
  test('DRAIN',x=>x.tail[side].stream.rows[7][1]=8);
  test('DRAIN',x=>x.tail[side].stream.rows.pop());
 }
 test('DRAIN',x=>{for(const o of [x.pin,x.tail.pin,x.prefix.collector.pin,x.prefix.observer.pin,...x.acks.map(a=>a.pin)])o.expires=15;});
 return {total,passed:total,native:'not_run',qualified:false,decision:'HOLD'};
}
module.exports={join,run};
