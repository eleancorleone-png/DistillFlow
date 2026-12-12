'use strict';
// Fixed synthetic receipt oracle; never registers or controls a Windows service.
// Positive means a fixture is consistent, not that any status or identity was authenticated.
const scope = 'q04.c1a.identity-only';
const fields = (x, keys) => x && typeof x === 'object' &&
  !Array.isArray(x) && Object.keys(x).length === keys.length &&
  keys.every(k => Object.prototype.hasOwnProperty.call(x,k));
const pid = p => Number.isSafeInteger(p) && p > 0 && p <= 0xffffffff;
const birth = s => typeof s === 'string' && /^[0-9A-F]{16}$/.test(s) && s !== '0000000000000000';
function match(r){
 if(!fields(r,['scope','service','preAbsentCode','startCount','ready','stopCount','end','observerExit','postAbsentCode','elapsedMs','native','write','formal']))return false;
 if(r.scope!==scope || r.service!=='DFW07WitnessC1a' || r.preAbsentCode!==1060 ||
    r.startCount!==1 || r.stopCount!==1 || r.observerExit!==79 || r.postAbsentCode!==1060 ||
    !Number.isSafeInteger(r.elapsedMs)||r.elapsedMs<1||r.elapsedMs>30000 ||
    r.native!==false || r.write!==false || r.formal!==false)return false;
 const a=r.ready,b=r.end;
 if(!fields(a,['event','local_pid','local_birth','gate']) ||
    !fields(b,['gate','reason','bounded_readback','service_sid_in_enabled_groups','held_exit_stop_pair','local_pid','local_birth','cleanup_proven','formal_acceptance']))return false;
 return a.event==='observed_ready' && a.gate===79 && pid(a.local_pid) && birth(a.local_birth) &&
   b.gate===79 && b.reason==='bounded_readback_only' && b.bounded_readback===true &&
   b.service_sid_in_enabled_groups===true && b.held_exit_stop_pair===true &&
   b.local_pid===a.local_pid && b.local_birth===a.local_birth &&
   b.cleanup_proven===false && b.formal_acceptance===false;
}
function fixture(){
 return {scope,service:'DFW07WitnessC1a',preAbsentCode:1060,startCount:1,
 ready:{event:'observed_ready',local_pid:123,local_birth:'01DC000000000001',gate:79},
 stopCount:1,end:{gate:79,reason:'bounded_readback_only',bounded_readback:true,
 service_sid_in_enabled_groups:true,held_exit_stop_pair:true,local_pid:123,
 local_birth:'01DC000000000001',cleanup_proven:false,formal_acceptance:false},
 observerExit:79,postAbsentCode:1060,elapsedMs:3000,native:false,write:false,formal:false};
}
function selftest(){
 const cases=[
   x=>x.service='another', x=>x.preAbsentCode=0,x=>x.startCount=2,x=>x.ready=null,
   x=>x.ready.local_pid=0,x=>x.ready.local_birth='0000000000000000',x=>x.stopCount=0,
   x=>x.end.local_pid=321,x=>x.end.local_birth='01DC000000000002',
   x=>x.end.held_exit_stop_pair=false,x=>x.end.service_sid_in_enabled_groups=false,
   x=>x.end.cleanup_proven=true,x=>x.observerExit=0,x=>x.postAbsentCode=1072,
   x=>x.elapsedMs=30001,x=>x.native=true,x=>x.write=true,x=>x.formal=true,
   x=>x.end.unknown=true
 ];
 if(!match(fixture()))throw Error('expected fixture not accepted');
 for(const mutate of cases){const r=fixture();mutate(r);if(match(r))throw Error('unexpected fixture match')}
 return {passed:1+cases.length,expectedMatch:1,expectedReject:cases.length,gate:79,native:'not_run'};
}
module.exports={match,selftest};
if(require.main===module){console.log(JSON.stringify(selftest()));process.exitCode=79;}
