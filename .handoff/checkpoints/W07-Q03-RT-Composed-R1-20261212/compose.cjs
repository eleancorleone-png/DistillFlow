'use strict';
// Direct offline composition: no caller-provided success or terminal counter projection.
function bind(p,pin,slot,acks,prefix,tail,props,records,modules){
 const eqRow=(a,b)=>Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&b.every((v,i)=>Object.hasOwn(a,i)&&a[i]===v);
 const hold=reason=>({reason,decision:'HOLD',native:'not_run',authorize:false,dispatch:false,release:false,retry:false,qualified:false});
 try{
  const {join,f2,drain,terminal}=modules;
  const v=join.join(p,pin,slot,acks,prefix,tail,props,f2,drain);
  if(v.reason!=='JOIN_SHAPE_ONLY')return hold('JOIN_REJECTED');
  const read=log=>{
   const st=log.rows.filter(x=>x[3]==='STOP_OK');
   const sm=log.rows.filter(x=>x[3]==='SEALED');
   return st.length===1&&sm.length===1&&st[0].length===7&&sm[0].length===7?{count:st.length,rtLost:st[0][4],fileLost:st[0][5],stopRow:st[0],sealRow:sm[0]}:null;
  };
  const a=read(tail.collector.stream),b=read(tail.observer.stream);
  if(!a||!b||a.rtLost!==b.rtLost||a.fileLost!==b.fileLost||!eqRow(a.stopRow,b.stopRow)||!eqRow(a.sealRow,b.sealRow))return hold('FULL_LOG_DISAGREEMENT');
  if(!records||Object.keys(records).sort().join(',')!=='observer,retained_index,writer'||
     !records.retained_index||Object.keys(records.retained_index).sort().join(',')!=='scope,sealRecord,sealRow,stopRecord,stopRow')
     return hold('RECORD_INDEX_SHAPE');
  const i=records.retained_index;
  const ks=Object.keys(p.scope);
  if(!i.scope||Object.keys(i.scope).length!==ks.length||!ks.every(k=>Object.hasOwn(i.scope,k)&&i.scope[k]===p.scope[k])||
     !eqRow(i.stopRow,a.stopRow)||!eqRow(i.sealRow,a.sealRow))return hold('RETAINED_INDEX_MISMATCH');
  const r=terminal.check(p.scope,pin.controller,records.writer,records.observer,v,{count:a.count,rtLost:a.rtLost,fileLost:a.fileLost,stopRecord:i.stopRecord,sealRecord:i.sealRecord});
  return r.reason==='TERMINAL_ENVELOPE_SHAPE_ONLY'?hold('COMPOSED_SHAPE_ONLY'):hold(r.reason);
 }catch{return hold('MALFORMED');}
}
function test(h1,f2,interlock,drain,join,terminal){
 const [p,r,empty]=h1.fixture('Q03_RT'),s=p.scope;
 const binding=Object.fromEntries('host boot lane generation lease'.split(' ').map(k=>[k,s[k]]));
 const slot=interlock.apply(empty,{kind:'prepare',binding,history:p.history,intent:'scoped_metadata_only'}).state;
 const pin={controller:'T_CTRL',collector:'T_COL',provider:'T_PROV',challenge:'T_NONCE',process:'T_PROC',context:'T_CTX',issued:0,expires:100};
 const acks=[[pin.collector,'COLLECTOR_ARMED'],[s.observer,'OBSERVER_READBACK'],[pin.controller,'FRESH_RECHECK']].map(([actor,kind],tick)=>({actor,kind,scope:s,pin,tick,effects:0,route:[256,'REAL_TIME','EVENT_RECORD','BUFFER_CONTINUE',null]}));
 function w(actor,original){const stream=JSON.parse(JSON.stringify(original));stream.rows=stream.rows.map(([i,t,...x])=>[i,t+3,...x]);return {actor,handle:'T_HANDLE',stream};}
 const tail={pin,collector:w(pin.collector,r.result.consumer),observer:w(s.observer,r.result.observer)};
 function head(v){return {...v,scope:s,pin,stream:{...v.stream,rows:v.stream.rows.slice(0,7)},marker:[pin.provider,pin.process,pin.context,pin.challenge,'T_M1',64]};}
 const prefix={collector:head(tail.collector),observer:head(tail.observer)},props={requested:{bind:tail.collector.stream.bind,mode:256,LogFileNameOffset:0,fileTarget:null},readback:{bind:tail.observer.stream.bind,mode:256,LogFileNameOffset:0,fileTarget:null}};
 const writer={scope:s,actor:pin.controller,stopCalls:1,status:0,effect:'sealed_once',stopRecord:'T_RAW_STOP',sealRecord:'T_RAW_SEAL',rtLost:1,fileLost:0};
 const observer={...writer,actor:s.observer};
 const origin={p,pin,slot,acks,prefix,tail,props,records:{writer,observer,retained_index:{scope:s,stopRecord:'T_RAW_STOP',sealRecord:'T_RAW_SEAL',stopRow:tail.collector.stream.rows.find(y=>y[3]==='STOP_OK'),sealRow:tail.collector.stream.rows.find(y=>y[3]==='SEALED')}}};let total=0;
 function t(want,fn=()=>{}){
  const x=JSON.parse(JSON.stringify(origin));fn(x);const o=bind(x.p,x.pin,x.slot,x.acks,x.prefix,x.tail,x.props,x.records,{join,f2,drain,terminal});
  if(o.reason!==want||o.decision!=='HOLD'||o.native!=='not_run'||[o.authorize,o.dispatch,o.release,o.retry,o.qualified].some(x=>x!==false))throw Error(want+': '+o.reason);total++;
 }
 t('COMPOSED_SHAPE_ONLY');
 t('JOIN_REJECTED',x=>x.slot.phase='EMPTY');
 t('JOIN_REJECTED',x=>x.acks.pop());
 t('JOIN_REJECTED',x=>x.tail.pin.expires--);
 t('JOIN_REJECTED',x=>x.props.readback.LogFileNameOffset=64);
 for(const side of ['collector','observer']){
  t('JOIN_REJECTED',x=>x.tail[side].stream.rows[0][1]++);
  t('JOIN_REJECTED',x=>x.tail[side].stream.rows.pop());
  t('JOIN_REJECTED',x=>x.tail[side].stream.rows.find(y=>y[3]==='STOP_OK')[4]++);
  t('JOIN_REJECTED',x=>x.tail[side].stream.rows.find(y=>y[3]==='STOP_OK')[3]='STOP_ENTER');
 }
 t('RECORD_INDEX_SHAPE',x=>x.records.retained_index.rtLost=1);
 t('RECORD_INDEX_SHAPE',x=>x.records.joined={reason:'JOIN_SHAPE_ONLY'});
 t('READBACK',x=>x.records.writer.rtLost=x.records.observer.rtLost=2);
 t('RETAINED_INDEX_MISMATCH',x=>x.records.retained_index.stopRow[4]=5);
 t('RETAINED_INDEX_MISMATCH',x=>x.records.retained_index.sealRow[1]++);
 t('RETAINED_INDEX_MISMATCH',x=>x.records.retained_index.scope.generation='T_WRONG');
 t('READBACK',x=>x.records.retained_index.stopRecord='T_WRONG');
 t('READBACK',x=>x.records.retained_index.sealRecord='T_WRONG');
 t('TERMINAL',x=>x.records.writer.stopCalls=2);
 t('BIND',x=>x.records.observer.scope.generation='T_WRONG');
 return {passed:total,total,native:'not_run',decision:'HOLD',qualified:false};
}
module.exports={bind,test};