'use strict';
// Offline RT projection only. It does not call ETW, issue admission, release
// a lease or infer STOP, drain, custody or independence from callback totals.
const compose=require('../../W07-Q03-RT-Composed-R1-20261212/compose.cjs');
const modules={
 join:require('../../W07-Q03-RT-Joined-Shape-R1-20261212/join.cjs'),
 f2:require('../../W07-Q03-RT-Ready-F2-20261212/ready.cjs'),
 drain:require('../../W07-Q03-RT-Drain-R1-20261212/drain.cjs'),
 terminal:require('../../W07-Q03-RT-Terminal-Envelope-R1-20261212/terminal.cjs'),
};
const roles=['collector','observer'];
const scopeFields='attempt boot generation lane root session';
const mappingFields='providerGuid sessionGuid generationU64 eventId eventVersion';
const markerFields='provider process context challenge';
const pinFields='binding actor streamHandle marker mapping';
const sampleFields=pinFields+' state sampledAt matchedEvents otherEvents bufferCallbacks overflow';
const exact=(x,keys)=>x!==null&&typeof x==='object'&&Object.getPrototypeOf(x)===Object.prototype &&
  Reflect.ownKeys(x).length===keys.split(' ').length &&
  keys.split(' ').every(k=>Object.hasOwn(Object.getOwnPropertyDescriptor(x,k)??{},'value'));
const same=(x,y,keys)=>exact(x,keys)&&exact(y,keys)&&keys.split(' ').every(k=>x[k]===y[k]);
const u64=x=>typeof x==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(x)&&BigInt(x)<=0xffffffffffffffffn;
const guid=x=>typeof x==='string'&&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(x)&&x!=='00000000-0000-0000-0000-000000000000';
const inRange=(x,max)=>Number.isSafeInteger(x)&&0<=x&&x<=max;
const hold=(reason,counts=null)=>Object.freeze({
 reason,scope:'synthetic',decision:'HOLD',native:'not_run',authorize:false,dispatch:false,
 release:false,retry:false,qualified:false,counts
});

function comparePassiveSnapshots(flow,pins,samples) {
 try {
  const {p,pin,slot,acks,prefix,tail,props,records}=flow;
  if(compose.bind(p,pin,slot,acks,prefix,tail,props,records,modules).reason!=='COMPOSED_SHAPE_ONLY')
    return hold('UPSTREAM_R1_REJECTED');
  if(!exact(pins,'collector observer')||!exact(samples,'collector observer')||
     pins.collector===pins.observer||samples.collector===samples.observer)
    return hold('DISTINCT_ROLE_INPUTS_REQUIRED');
  const metrics={};
  for(const role of roles) {
   const observed=tail[role], expected=pins[role], sample=samples[role], rows=observed.stream.rows;
   if(!exact(expected,pinFields)||!exact(sample,sampleFields)||
      !same(expected.binding,observed.stream.bind,scopeFields)||
      !same(sample.binding,expected.binding,scopeFields)||
      expected.actor!==observed.actor||sample.actor!==expected.actor||
      expected.streamHandle!==observed.handle||sample.streamHandle!==expected.streamHandle)
     return hold('ROLE_OR_STREAM_MISMATCH');
   if(!same(expected.marker,sample.marker,markerFields)||
      !markerFields.split(' ').every(k=>expected.marker[k]===pin[k]))
     return hold('MARKER_CONTEXT_MISMATCH');
   const m=expected.mapping;
   if(!same(m,sample.mapping,mappingFields)||!guid(m.providerGuid)||!guid(m.sessionGuid)||
      !u64(m.generationU64)||m.generationU64==='0'||!inRange(m.eventId,0xffff)||
      !inRange(m.eventVersion,0xff))
     return hold('NATIVE_MAPPING_MISMATCH');
   if(sample.state!=='WORKER_JOINED'||
      !inRange(sample.sampledAt,0xffffffff)||sample.sampledAt<rows.at(-1)[1]||sample.sampledAt>=pin.expires)
     return hold('SNAPSHOT_OUTSIDE_JOINED_WINDOW');
   if(sample.overflow!==false||
      ![sample.matchedEvents,sample.otherEvents,sample.bufferCallbacks].every(u64))
     return hold('CALLBACK_COUNTER_INVALID');
   const events=rows.filter(r=>r[3]==='EVENT_OUT').length;
   const buffers=rows.filter(r=>r[3]==='BUFFER_OUT').length;
   if(sample.matchedEvents!==String(events)||sample.bufferCallbacks!==String(buffers))
     return hold('CALLBACK_JOURNAL_DISAGREEMENT');
   // Match completed callbacks only. The R1 STOP/BASE path owns ETW loss.
   metrics[role]=Object.freeze({matchedEvents:events,bufferCallbacks:buffers});
  }
  if(!same(pins.collector.mapping,pins.observer.mapping,mappingFields))
    return hold('NATIVE_MAPPING_MISMATCH');
  return hold('PASSIVE_CALLBACK_CONSISTENCY_ONLY',Object.freeze(metrics));
 }catch{return hold('MALFORMED');}
}
module.exports={comparePassiveSnapshots};
