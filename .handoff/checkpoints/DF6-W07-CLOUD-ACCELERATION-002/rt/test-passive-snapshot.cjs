'use strict';
const assert=require('node:assert/strict');
const {comparePassiveSnapshots}=require('./passive-snapshot.cjs');
const {attachFrame}=require('./passive-native-frame.cjs');
const h1=require('../../W07-Q03-EF-Single-Run-H1-20261212/readiness.cjs');
const interlock=require('../../W07-Shared-ETW-Interlock-R1-20261212/interlock.cjs');
const f2=require('../../W07-Q03-RT-Ready-F2-20261212/ready.cjs');
const drain=require('../../W07-Q03-RT-Drain-R1-20261212/drain.cjs');
const join=require('../../W07-Q03-RT-Joined-Shape-R1-20261212/join.cjs');
const terminal=require('../../W07-Q03-RT-Terminal-Envelope-R1-20261212/terminal.cjs');
const compose=require('../../W07-Q03-RT-Composed-R1-20261212/compose.cjs');

function fixture() {
 const [p,r,empty]=h1.fixture('Q03_RT'),s=p.scope;
 const binding=Object.fromEntries('host boot lane generation lease'.split(' ').map(k=>[k,s[k]]));
 const slot=interlock.apply(empty,{kind:'prepare',binding,history:p.history,intent:'scoped_metadata_only'}).state;
 const pin={controller:'T_CTRL',collector:'T_COL',provider:'T_PROV',challenge:'T_NONCE',process:'T_PROC',context:'T_CTX',issued:0,expires:100};
 const acks=[[pin.collector,'COLLECTOR_ARMED'],[s.observer,'OBSERVER_READBACK'],[pin.controller,'FRESH_RECHECK']].map(([actor,kind],tick)=>({actor,kind,scope:s,pin,tick,effects:0,route:[256,'REAL_TIME','EVENT_RECORD','BUFFER_CONTINUE',null]}));
 function report(actor,original) {
  const stream=structuredClone(original);
  stream.rows=stream.rows.map(([i,t,...x])=>[i,t+3,...x]);
  return {actor,handle:'T_HANDLE',stream};
 }
 const tail={pin,collector:report(pin.collector,r.result.consumer),observer:report(s.observer,r.result.observer)};
 const head=v=>({...v,scope:s,pin,stream:{...v.stream,rows:v.stream.rows.slice(0,7)},marker:[pin.provider,pin.process,pin.context,pin.challenge,'T_M1',64]});
 const prefix={collector:head(tail.collector),observer:head(tail.observer)};
 const prop=x=>({bind:x.stream.bind,mode:256,LogFileNameOffset:0,fileTarget:null});
 const props={requested:prop(tail.collector),readback:prop(tail.observer)};
 const writer={scope:s,actor:pin.controller,stopCalls:1,status:0,effect:'sealed_once',stopRecord:'T_RAW_STOP',sealRecord:'T_RAW_SEAL',rtLost:1,fileLost:0};
 const records={writer,observer:{...writer,actor:s.observer},retained_index:{
  scope:s,stopRecord:writer.stopRecord,sealRecord:writer.sealRecord,
  stopRow:tail.collector.stream.rows.find(y=>y[3]==='STOP_OK'),
  sealRow:tail.collector.stream.rows.find(y=>y[3]==='SEALED'),
 }};
 const mapping={providerGuid:'12345678-1234-1234-1234-123456789abc',sessionGuid:'22345678-1234-1234-1234-123456789abc',
  generationU64:'18446744073709551615',eventId:1,eventVersion:1};
 const marker={provider:pin.provider,process:pin.process,context:pin.context,challenge:pin.challenge};
 const rolePin=x=>({actor:x.actor,binding:x.stream.bind,streamHandle:x.handle,marker:{...marker},mapping:{...mapping}});
 const pins={collector:rolePin(tail.collector),observer:rolePin(tail.observer)};
 function snap(role) {
  const x=tail[role], rows=x.stream.rows;
  return {...structuredClone(pins[role]),state:'WORKER_JOINED',sampledAt:rows.at(-1)[1],
   matchedEvents:String(rows.filter(y=>y[3]==='EVENT_OUT').length),otherEvents:'0',
   bufferCallbacks:String(rows.filter(y=>y[3]==='BUFFER_OUT').length),overflow:false};
 }
 return {flow:{p,pin,slot,acks,prefix,tail,props,records},pins,samples:{collector:snap('collector'),observer:snap('observer')}};
}
let passed=0;
function check(reason,change=()=>{}) {
 const x=fixture();
 change(x);
 const before=JSON.stringify(x);
 const o=comparePassiveSnapshots(x.flow,x.pins,x.samples);
 assert.equal(o.reason,reason);
 assert.equal(o.native,'not_run');
 assert.equal(o.decision,'HOLD');
 for(const key of ['authorize','dispatch','release','retry','qualified']) assert.equal(o[key],false);
 assert.equal(JSON.stringify(x),before);
 if(reason==='PASSIVE_CALLBACK_CONSISTENCY_ONLY') {
  assert.deepEqual(Object.keys(o.counts.collector),['matchedEvents','bufferCallbacks']);
 }else assert.equal(o.counts,null);
 passed++;
}
check('PASSIVE_CALLBACK_CONSISTENCY_ONLY');
check('PASSIVE_CALLBACK_CONSISTENCY_ONLY',x=>{x.samples.observer.otherEvents='18446744073709551615';});
check('DISTINCT_ROLE_INPUTS_REQUIRED',x=>{x.samples.observer=x.samples.collector;});
check('DISTINCT_ROLE_INPUTS_REQUIRED',x=>{delete x.samples.observer;});
check('UPSTREAM_R1_REJECTED',x=>{x.flow.slot.phase='EMPTY';});
check('UPSTREAM_R1_REJECTED',x=>{x.flow.props.readback.fileTarget='synthetic.etl';});
check('UPSTREAM_R1_REJECTED',x=>{x.flow.records.writer.rtLost=0;});
check('UPSTREAM_R1_REJECTED',x=>{x.flow.records.observer.scope={...x.flow.records.observer.scope,attempt:'T_WRONG'};});
check('NATIVE_MAPPING_MISMATCH',x=>{x.pins.observer.mapping.eventId=x.samples.observer.mapping.eventId=2;});
for(const role of ['collector','observer']) {
 check('ROLE_OR_STREAM_MISMATCH',x=>{x.samples[role].actor='T_WRONG';});
 check('ROLE_OR_STREAM_MISMATCH',x=>{x.samples[role].streamHandle='T_OTHER';});
 check('ROLE_OR_STREAM_MISMATCH',x=>{x.samples[role].binding.generation='T_WRONG';});
 check('MARKER_CONTEXT_MISMATCH',x=>{x.samples[role].marker.challenge='T_WRONG';});
 check('MARKER_CONTEXT_MISMATCH',x=>{x.pins[role].marker.provider=x.samples[role].marker.provider='T_WRONG';});
 check('NATIVE_MAPPING_MISMATCH',x=>{x.samples[role].mapping.sessionGuid='00000000-0000-0000-0000-000000000000';});
 check('SNAPSHOT_OUTSIDE_JOINED_WINDOW',x=>{x.samples[role].state='RUNNING';});
 check('SNAPSHOT_OUTSIDE_JOINED_WINDOW',x=>{x.samples[role].sampledAt--;});
 check('SNAPSHOT_OUTSIDE_JOINED_WINDOW',x=>{x.samples[role].sampledAt=x.flow.pin.expires;});
 check('CALLBACK_COUNTER_INVALID',x=>{x.samples[role].overflow=true;});
 check('CALLBACK_COUNTER_INVALID',x=>{x.samples[role].matchedEvents=1;});
 check('CALLBACK_COUNTER_INVALID',x=>{x.samples[role].otherEvents='18446744073709551616';});
 check('CALLBACK_COUNTER_INVALID',x=>{x.samples[role].otherEvents='00';});
 check('CALLBACK_JOURNAL_DISAGREEMENT',x=>{x.samples[role].matchedEvents='0';});
 check('CALLBACK_JOURNAL_DISAGREEMENT',x=>{x.samples[role].bufferCallbacks='0';});
}
const fixtureFrame=JSON.stringify({providerGuid:'12345678-1234-1234-1234-123456789abc',
 sessionGuid:'22345678-1234-1234-1234-123456789abc',generationU64:'18446744073709551615',
 eventId:1,eventVersion:1,matchedEvents:'1',otherEvents:'18446744073709551615',bufferCallbacks:'1',overflow:false});
const args=process.argv.slice(2);
const crossLanguage=args.length!==0;
if(crossLanguage) {
 assert.deepEqual(args,['--compiled-frame']);
 // Optional developer-only comparison with stdout of the synthetic C++ probe.
 assert.equal(require('node:fs').readFileSync(0,'utf8'),fixtureFrame);
}
const observation=({mapping,matchedEvents,otherEvents,bufferCallbacks,overflow,...o})=>o;
check('PASSIVE_CALLBACK_CONSISTENCY_ONLY',x=>{
 for(const role of ['collector','observer']) {
  x.samples[role]=attachFrame(observation(x.samples[role]),fixtureFrame);
  assert.equal(x.samples[role]?.otherEvents,'18446744073709551615');
 }
});
check('NATIVE_MAPPING_MISMATCH',x=>{
 const f=fixtureFrame.replace('22345678','33345678');
 x.samples.observer=attachFrame(observation(x.samples.observer),f);
});
check('CALLBACK_COUNTER_INVALID',x=>{
 const f=fixtureFrame.replace('false','true');
 x.samples.observer=attachFrame(observation(x.samples.observer),f);
});
for(const malformed of [fixtureFrame+String.fromCharCode(10),fixtureFrame+'{}',
 fixtureFrame.replace('18446744073709551615','18446744073709551616'),
 fixtureFrame.replace('"matchedEvents":"1"','"matchedEvents":1'),
 fixtureFrame.replace('"eventId":1','"eventId":65536'),
 fixtureFrame.replace('"eventId":1','"eventId":1,"eventId":1'),
 fixtureFrame.replace('"eventVersion":1','"state":"WORKER_JOINED","eventVersion":1')]) {
 const {samples:{collector}}=fixture();
 assert.equal(attachFrame(observation(collector),malformed),null);
 passed++;
}
{
 const {samples:{collector}}=fixture();
 const o=observation(collector); delete o.state;
 assert.equal(attachFrame(o,fixtureFrame),null);
 passed++;
}
const regressions={
 composition:compose.test(h1,f2,interlock,drain,join,terminal),
 joined:join.run(h1,f2,interlock,drain), drain:drain.run(), terminal:terminal.test(),
};
console.log(JSON.stringify({passed,scope:'synthetic',decision:'HOLD',qualified:false,native:'not_run',crossLanguage,regressions}));
