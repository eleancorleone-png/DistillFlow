'use strict';
// E/F-H1: inert single-attempt replay on scoped synthetic JSON, never a dispatcher.
// Caller injects the pinned Shared-ETW-Interlock-R1 and RT-Drain-R1 modules.
// FILE E2's result here is a *projection*, not execution of a Windows reader.
// No input is a credential, lease or loss record. All outcomes hold, even matches.
const FILE='Q03_FILE', RT='Q03_RT';
const lanes=[FILE,RT];
const common='host boot lane generation lease attempt root session enrollment warrant seal observer';
const names=k=>k.split(' ');
const exact=(x,k)=>x && Object.getPrototypeOf(x)===Object.prototype &&
  Object.keys(x).length===names(k).length && names(k).every(i=>Object.hasOwn(x,i));
const label=x=>typeof x==='string' && /^T_[A-Z0-9]{1,32}$/.test(x);
const same=(x,y,k)=>exact(x,k)&&exact(y,k)&&names(k).every(i=>x[i]===y[i]);
const uint=n=>Number.isSafeInteger(n)&&n>=0&&n<=0xffffffff;
const binding=p=>Object.fromEntries(names('host boot lane generation lease').map(k=>[k,p[k]]));
const caps=Object.freeze({attempts:1,stopCalls:1,markers:2,bytesPerMarker:64,
  payloadBytes:128,callbacksAndTransitions:64,fixtureTicks:100,retries:0});
// Bounds apply to the proposed fixture only, not OS memory, elapsed time or disk.
function hold(lane,reason) {
  return {lane:lanes.includes(lane)?lane:null,reason,decision:'HOLD',scope:'fixture_only',
    launch:false,release:false,retry:false,qualified:false,native:'not_run',
    next:['UNKNOWN','INTERLOCK','MALFORMED','NO_RECEIPT','FILE_SEAL_OR_COUNTER','RT_ROWS_OR_COUNTER','RT_DRAIN_OR_COUNTER'].includes(reason)?'ORIGINAL_READBACK_ONLY':'NO_EFFECT'};
}
function assess(p,r,slot,interlock,drain) {
  const out=reason=>hold(p?.scope?.lane,reason);
  try {
    if(!exact(p,'scope mode markers bytes stopCalls attempts ticks provider history') ||
       !exact(p.scope,common)) return out('PLAN');
    const s=p.scope, lane=s.lane, file=lane===FILE;
    if(!lanes.includes(lane)||!names(common).every(k=>k==='lane'||label(s[k]))||
       new Set(Object.values(s)).size!==names(common).length) return out('SCOPE');
    if(p.history!=='none_confirmed'||!exact(slot,'phase lease')||
       slot.phase!=='EMPTY'||slot.lease!==null) return out('BUSY_OR_UNCERTAIN');
    if(p.attempts!==caps.attempts || p.stopCalls!==caps.stopCalls ||
       p.markers!==caps.markers || p.bytes!==caps.bytesPerMarker ||
       p.markers*p.bytes>caps.payloadBytes || p.ticks!==caps.fixtureTicks ||
       p.provider!=='OWN_SYNTHETIC_ONLY') return out('CAP_OR_PROVIDER');
    if(!uint(p.mode)) return out('MODE');
    if(!file&&(p.mode&0x800))return out('PRIVATE_RT_UNSUPPORTED');
    if(file&&(p.mode&0x800))return out('PRIVATE_FILE_E2_MODE_MISMATCH');
    if(p.mode!==(file?1:0x100))return out('MODE');
    const b=binding(s);
    const prep=interlock.apply(slot,{kind:'prepare',binding:b,history:p.history,intent:'scoped_metadata_only'});
    if(prep.reason!=='RESERVATION_FIXTURE_ONLY'||prep.etw_start!==false||
       prep.state.phase!=='RESERVED'||!same(b,prep.state.lease,'host boot lane generation lease'))
      return out('INTERLOCK');
    if(!r) return out('NO_RECEIPT');
    if(!exact(r,'scope effect status stopCalls result')||!same(s,r.scope,common)||
       r.effect!=='sealed_once'||r.status!==0||r.stopCalls!==1){
      const u=interlock.apply(prep.state,{kind:'uncertain',binding:b});
      return out(u.state.phase==='UNKNOWN'?'UNKNOWN':'INTERLOCK');
    }
    const f=r.result;
    if(file){
      if(!exact(f,'e2 object readbackObject original readback LogBuffersLost RealTimeBuffersLost')||
         !label(f.object)||f.readbackObject!==f.object||Object.values(s).includes(f.object)||
         !label(f.original)||f.original===f.object||Object.values(s).includes(f.original)||
         f.readback!==f.original||f.e2!=='positive_counter_consistency_only'||
         !uint(f.LogBuffersLost)||f.LogBuffersLost===0||f.RealTimeBuffersLost!==0)
        return out('FILE_SEAL_OR_COUNTER');
    }else{
      if(!exact(f,'consumer observer RealTimeBuffersLost LogBuffersLost')||
         ![f.consumer,f.observer].every(x=>Array.isArray(x?.rows)&&
           x.rows.length>0&&x.rows.length<=caps.callbacksAndTransitions)||
         !uint(f.RealTimeBuffersLost)||f.RealTimeBuffersLost===0||f.LogBuffersLost!==0)
        return out('RT_ROWS_OR_COUNTER');
      const bind=Object.fromEntries(names('attempt boot generation lane root session').map(k=>[k,s[k]]));
      const v=drain.replay({bind,issued:0,expires:p.ticks},f.consumer,f.observer);
      const stop=f.consumer.rows.find(row=>row[3]==='STOP_OK');
      if(!v.fixtureMatch||!v.counts?.rtDelta||v.counts.events>p.markers||stop?.[4]!==f.RealTimeBuffersLost)
        return out('RT_DRAIN_OR_COUNTER');
    }
    // Inject only a synthetic terminal projection, not an asserted native STOP.
    const z=interlock.apply(prep.state,{kind:'terminal',binding:b,original_controller:true,
      independent_reader:true,controller_is_reader:false,stop_semantics:'confirmed_same_generation',
      original_effect_unknown:false,drain:file?'not_applicable':'natural',protected_readback:true});
    if(z.reason!=='RELEASE_FIXTURE_ONLY'||z.state.phase!=='EMPTY'||z.retry!==false||
       z.etw_start!==false) return out('INTERLOCK');
    return out(file?'FILE_SHAPE_ONLY':'RT_SHAPE_ONLY');
  } catch (_) {return out('MALFORMED');}
}
function fixture(lane) {
  const tag=lane===FILE?'F':'R';
  const scope={lane,host:'T_HOST',boot:'T_BOOT'};
  for(const k of names(common).slice(3))scope[k]='T_'+tag+k.toUpperCase();
  const plan={scope,mode:lane===FILE?1:256,markers:2,bytes:64,attempts:1,
    stopCalls:1,ticks:100,provider:'OWN_SYNTHETIC_ONLY',history:'none_confirmed'};
  const receipt={scope:{...scope},effect:'sealed_once',status:0,stopCalls:1,result:null};
  if(lane===FILE)receipt.result={e2:'positive_counter_consistency_only',object:'T_FOBJ',readbackObject:'T_FOBJ',
    original:'T_FETL',readback:'T_FETL',LogBuffersLost:1,RealTimeBuffersLost:0};
  else {
    function rows(role) {
      const bind=Object.fromEntries(names('attempt boot generation lane root session').map(k=>[k,scope[k]]));
      const ops=[['BASE',0,0,0],['OPEN'],['PROCESS_ENTER'],['EVENT_IN',1,'T_M1'],
        ['EVENT_OUT',1,'T_M1','RETAINED'],['BUFFER_IN',1,'T_BUF1'],
        ['BUFFER_OUT',1,'T_BUF1','CONTINUE'],['STOP_ENTER'],['STOP_OK',1,0,0],
        ['PROCESS_RETURN',0],['CLOSE_RETURN',0],['SEALED',1,1,0]];
      return {bind,role,rows:ops.map((op,i)=>[i+1,i+1,scope.generation,...op])};
    }
    receipt.result={consumer:rows('consumer'),observer:rows('observer'),RealTimeBuffersLost:1,LogBuffersLost:0};
  }
  return [plan,receipt,{phase:'EMPTY',lease:null}];
}
function run(interlock,drain){
  const results=[];
  for(const lane of lanes){
    const file=lane===FILE, cases={};
    function test(want,mutate=()=>{}){
      const args=fixture(lane); mutate(...args);
      const z=assess(...args,interlock,drain);
      if(z.reason!==want||z.launch||z.retry||z.release||z.qualified||z.decision!=='HOLD')throw Error(want+':'+z.reason);
      cases[want]=(cases[want]||0)+1;
    }
    test(file?'FILE_SHAPE_ONLY':'RT_SHAPE_ONLY');
    for(const other of ['Q02',FILE,RT])for(const phase of ['RESERVED','UNKNOWN','DRAIN_REQUIRED'])
      test('BUSY_OR_UNCERTAIN',(p,r,s)=>{s.phase=phase;s.lease={...binding(p.scope),lane:other};});
    test('BUSY_OR_UNCERTAIN',p=>p.history='unknown');
    for(const field of names(common))test('UNKNOWN',(p,r)=>r.scope[field]='T_WRONG');
    test('UNKNOWN',(p,r)=>r.effect='uncertain');
    for(const status of [234,2401,5])test('UNKNOWN',(p,r)=>r.status=status);
    test('UNKNOWN',(p,r)=>r.stopCalls=2);
    for(const field of ['attempts','markers','bytes','ticks','stopCalls'])test('CAP_OR_PROVIDER',p=>p[field]++);
    test('CAP_OR_PROVIDER',p=>p.provider='KERNEL');
    test('MODE',p=>p.mode=257);
    test(file?'PRIVATE_FILE_E2_MODE_MISMATCH':'PRIVATE_RT_UNSUPPORTED',p=>p.mode|=0x20800);
    if(file){
      for(const patch of [{LogBuffersLost:0},{RealTimeBuffersLost:1},{readback:'T_OTHER'},
        {LogBuffersLost:1.5},{e2:'zero_file_loss'}, {EventsLost:1},{readbackObject:'T_NEW'}])
        test('FILE_SEAL_OR_COUNTER',(p,r)=>Object.assign(r.result,patch));
    }else{
      test('RT_ROWS_OR_COUNTER',(p,r)=>r.result.LogBuffersLost=1);
      test('RT_ROWS_OR_COUNTER',(p,r)=>r.result.observer.rows.length=65);
      test('RT_DRAIN_OR_COUNTER',(p,r)=>r.result.RealTimeBuffersLost=2);
      test('RT_DRAIN_OR_COUNTER',(p,r)=>r.result.observer.bind.generation='T_OLD');
      for(const op of ['CLOSE_RETURN','CANCEL'])test('RT_DRAIN_OR_COUNTER',(p,r)=>{
        for(const log of [r.result.observer,r.result.consumer]) log.rows[9][3]=op;
      });
    }
    results.push({lane,cases,total:Object.values(cases).reduce((a,b)=>a+b),native:'not_run',qualified:false});
  }
  return results;
}
module.exports={assess,fixture,run,caps};
