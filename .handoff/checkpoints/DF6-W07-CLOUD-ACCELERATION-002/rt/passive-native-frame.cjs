'use strict';
// Canonical projections of passive_008 fields. The observer must pair each
// frame with separately bound role/stream/marker and worker-join evidence.
const fields='providerGuid sessionGuid generationU64 eventId eventVersion matchedEvents otherEvents bufferCallbacks overflow'.split(' ');
const obsFields='binding actor streamHandle marker state sampledAt'.split(' ');
const u64=x=>typeof x==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(x)&&BigInt(x)<=0xffffffffffffffffn;
const guid=x=>typeof x==='string'&&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(x)&&x!=='00000000-0000-0000-0000-000000000000';
const uN=(x,max)=>Number.isInteger(x)&&x>=0&&x<=max;
function attachFrame(observation, line) {
 const failure=()=>null;
 try {
  if(typeof line!=='string'||line.length>512||!observation||
     Object.getPrototypeOf(observation)!==Object.prototype||
     Reflect.ownKeys(observation).length!==obsFields.length||
     !obsFields.every(k=>Object.hasOwn(Object.getOwnPropertyDescriptor(observation,k)??{},'value')))
    return failure();
  const x=JSON.parse(line);
  if(!x||!fields.every((k,i)=>Object.keys(x)[i]===k)||
     Object.keys(x).length!==fields.length||JSON.stringify(x)!==line||
     !guid(x.providerGuid)||!guid(x.sessionGuid)||
     !u64(x.generationU64)||x.generationU64==='0'||
     !uN(x.eventId,65535)||!uN(x.eventVersion,255)||
     ![x.matchedEvents,x.otherEvents,x.bufferCallbacks].every(u64)||typeof x.overflow!=='boolean')
    return failure();
  const {providerGuid,sessionGuid,generationU64,eventId,eventVersion,matchedEvents,
         otherEvents,bufferCallbacks,overflow}=x;
  return {...observation,mapping:{providerGuid,sessionGuid,generationU64,eventId,eventVersion},
          matchedEvents,otherEvents,bufferCallbacks,overflow};
 }catch{return failure();}
}
module.exports={attachFrame};
