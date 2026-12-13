'use strict';
// Node 18+, no network. Two pinned Actions marker excerpts. These are not full
// logs or original preserved ETLs. No actual session, seal, or witness is minted.
// node gate.cjs [path to pinned q03_join.cjs]
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const hash=(s,algo='sha256')=>require('node:crypto').createHash(algo).update(s).digest('hex');
const ref=path.resolve(process.argv[2]||path.join(__dirname,'q03_join.cjs'));
const src=fs.readFileSync(ref),blob=hash(Buffer.concat([Buffer.from('blob '+src.length+'\0'),src]),'sha1');
assert.equal(blob,'3094feb7e01fc0df4b58baf4b0e04f13845d0bea');
const veto=require(ref);
const sources=JSON.parse(fs.readFileSync(path.join(__dirname,'excerpts.json'),'utf8'));
const pins=[
 [49154173703,151207713869,'5a0e0b76b8fcc9beee0c95a3a1fde4d5db8bf1efdb2a7f04a7f5bedcfa67c87f','DF_Q03_FILE_HELD_RESULT'],
 [49153529835,151205671766,'21956ee5d79ca51cf143dd4bf3d3295ca341c31d3725eeb7eab3c170ce72acd5','DF_Q03_RT_ORDER_RESULT']
];
function decode(x,i){
 const [r,j,h,tag]=pins[i];
 assert.equal(x.run,r);assert.equal(x.job,j);assert.equal(hash(x.marker),h);
 assert.ok(x.marker.startsWith(tag+' '));
 const d=JSON.parse(x.marker.slice(tag.length+1));
 assert.equal(d.run,String(r));assert.equal(d.code,0);assert.equal(d.qualified,false);
 assert.equal(d.original_join,'HOLD');assert.equal(d.observer,'unverified');
 return d;
}
function parse(s){
 const o=Object.create(null);
 for(const kv of s.split(' ')){
  if(!kv.includes('='))continue;
  const [k,v]=kv.split('=');
  assert.ok(!Object.hasOwn(o,k));
  o[k]=/^(0|[1-9][0-9]*)$/.test(v)?Number(v):v;
 }
 return o;
}
const uint=n=>Number.isInteger(n)&&n>=0&&n<=0xffffffff;
function check(lane,d){
 const file=lane==='FILE';
 if(d.scope!==(file?'windows_cloud_private_file_held_counter_fixture':'windows_cloud_rt_raw_order_fixture'))return 'PROFILE';
 const [a,b]=file?['baseline ','terminal ']:['query ','stop_props '];
 const row=p=>{const rows=d.diagnostics.filter(l=>l.startsWith(p));assert.equal(rows.length,1);return parse(rows[0]);};
 const x=row(a),y=row(b),z=row('stop_mode=');
 if((file?x.status:x.code)!==0||(file?y.status:y.code)!==0||row('stop=').stop!==0)return 'CONTROL';
 for(const k of ['events_lost','file_lost','rt_lost']){
   if(!uint(x[k])||!uint(y[k])||y[k]<x[k])return 'RANGE_OR_WRAP';
   if(z[k]!==y[k])return 'STOP_SPLIT';
 }
 if(file){
   const h=row('process='),hold=row('post_stop_pin='),delta=row('delta_file=');
   if(!(x.qpc_begin<=x.qpc_end && x.qpc_end<y.qpc_begin && y.qpc_begin<y.qpc_end))return 'WINDOW';
   if(x.mode!==0x20801||x.mode!==y.mode||z.stop_mode!==x.mode||h.header_mode!==x.mode||
      x.offset!==2170||y.offset!==2170)return 'FILE_PROFILE';
   if(h.header_buffers_lost!==y.file_lost||h.header_events_lost!==y.events_lost||
      y.rt_lost!==0 || h.header_buffers!==y.buffers || z.buffers!==y.buffers)return 'HEADER_SPLIT';
   if(delta.delta_file!==y.file_lost-x.file_lost||delta.delta_events!==y.events_lost-x.events_lost||
      delta.delta_rt!==y.rt_lost-x.rt_lost)return 'DELTA_SPLIT';
   if(hold.post_stop_pin!==1||hold.checks_eof!==5||hold.same_file_id!==1||hold.sha256_stable!==1||
      hold.reopened_before_during_after!==3||hold.handles_closed!==1||!(hold.bytes>0&&hold.bytes<=2097152))return 'POST_HOLD';
 } else {
   const req=row('request_mode=');
   if(req.request_mode!==256||req.request_offset!==0||z.stop_mode!==0x400100)return 'RT_PROFILE';
   for(const v of [x,y])if(v.out_mode!==0x400100||v.out_offset!==2170||v.in_offset!==2170||
      v.target!=='empty_slot'||v.abi_slot!=='empty_slot'||v.strict_fields!==0)return 'RT_RAW_DRIFT';
   const ticks=d.diagnostics.filter(l=>l.startsWith('ordinal=')).map(parse);
   const order='PROCESS_ENTER EVENT_IN EVENT_OUT BUFFER_IN BUFFER_OUT STOP_ENTER PROCESS_RETURN STOP_RETURN CLOSE_RETURN';
   // This receipt only. Not an assertion that ProcessTrace must return before STOP ACK.
   if(ticks.map(t=>t.phase).join(' ')!==order||ticks.some((t,i)=>t.ordinal!==i+1||t.local_status!==0||
      !Number.isSafeInteger(t.qpc)||t.qpc<=(i?ticks[i-1].qpc:0)))return 'TIMELINE';
   const q=row('qpc_callback=');
   if(!(ticks[1].qpc<=q.qpc_callback && q.qpc_callback<=ticks[2].qpc &&
       ticks[5].qpc<=q.qpc_stop_begin && q.qpc_stop_begin<q.qpc_return &&
       q.qpc_return<=ticks[6].qpc && ticks[6].qpc<=q.qpc_stop_end && q.qpc_stop_end<=ticks[7].qpc))return 'CLOCK_SPLIT';
   if(row('rt_delta=').rt_delta!==y.rt_lost-x.rt_lost)return 'DELTA_SPLIT';
 }
 return 'EXCERPT_CHECKS_ONLY';
}
assert.equal(sources.length,2);
const checked=sources.map(decode);assert.notEqual(checked[0].run,checked[1].run);
const outcomes=checked.map((d,i)=>{
 const lane=i?'RT':'FILE';assert.equal(check(lane,d),'EXCERPT_CHECKS_ONLY');
 const k=i?'rt_lost':'file_lost',r=p=>parse(d.diagnostics.find(l=>l.startsWith(p)));
 const base=r(i?'query ':'baseline '),stop=r(i?'stop_props ':'terminal ');
 assert.equal(base[k],0);assert.equal(stop[k],0);
 return {lane,run:d.run,job:pins[i][1],commit:d.sha,source_sha256:d.source_sha256,marker_sha256:pins[i][2],
   counter:i?'RealTimeBuffersLost':'LogBuffersLost',pair:[base[k],stop[k]],
   limitation:i?{requested_mode:256,returned_mode:stop.out_mode,returned_offset:stop.out_offset,target:stop.target,
     legacy_exact_match:false,timing:'consumer_local_only_return_during_stop',independent_timeline:'not_recorded'}:
     {post_stop_eof_checks:r('post_stop_pin=').checks_eof,escrow_before_stop:'not_proven',open_trace:'path_not_held_handle'},
   independent_custody:false,positive_loss:false,decision:'HOLD'};
});
// Only edited synthetic copies below, never feed these to the evidence gate.
const tests=[];
for(const [i,prefix,before,after,reason] of [
 [0,'baseline ','file_lost=0','file_lost=4294967295','RANGE_OR_WRAP'],
 [1,'query ','rt_lost=0','rt_lost=4294967295','RANGE_OR_WRAP'],
 [0,'terminal ','file_lost=0','file_lost=4294967296','RANGE_OR_WRAP'],
 [1,'stop_props ','rt_lost=0','rt_lost=-1','RANGE_OR_WRAP'],
 [0,'stop_mode=','file_lost=0','file_lost=1','STOP_SPLIT'],
 [1,'stop_mode=','rt_lost=0','rt_lost=1','STOP_SPLIT'],
 [0,'process=','header_buffers_lost=0','header_buffers_lost=1','HEADER_SPLIT'],
 [0,'delta_file=','delta_file=0','delta_file=1','DELTA_SPLIT'],
 [0,'post_stop_pin=','checks_eof=5','checks_eof=4','POST_HOLD'],
 [0,'post_stop_pin=','post_stop_pin=1','post_stop_pin=0','POST_HOLD'],
 [0,'terminal ','offset=2170','offset=0','FILE_PROFILE'],
 [1,'query ','out_mode=4194560','out_mode=256','RT_RAW_DRIFT'],
 [1,'stop_props ','out_offset=2170','out_offset=0','RT_RAW_DRIFT'],
 [1,'stop_props ','target=empty_slot','target=zero_offset','RT_RAW_DRIFT'],
 [1,'ordinal=5 ','BUFFER_OUT','STOP_ENTER','TIMELINE'],
 [1,'qpc_callback=','qpc_return=1541186358','qpc_return=1541187000','CLOCK_SPLIT']
]){
 const d=structuredClone(checked[i]);
 const n=d.diagnostics.findIndex(l=>l.startsWith(prefix));assert.ok(n>=0&&d.diagnostics[n].includes(before));
 d.diagnostics[n]=d.diagnostics[n].replace(before,after);
 assert.equal(check(i?'RT':'FILE',d),reason);tests.push([i?'RT':'FILE',prefix,before,after,reason]);
}
for(const i of [0,1]){
 assert.throws(()=>decode(sources[1-i],i),assert.AssertionError);
 tests.push([i,'wrong_job_rejected']);
 // Exercise the archived oracle only on separate synthetic controls. Never
 // invent production identity/boot/observer fields for the captured markers.
 const lane=i?'Q03_RT':'Q03_FILE', h=x=>hash('control:'+lane+x);
 const pin={lane,profile:'personal_local_test',attempt:h('a'),boot:h('b'),session:h('s'),generation:h('g')};
 const row={...pin,stopDigest:h('d'),[i?'drainedCallbackLog':'sealedETL']:h('o')};
 for(const pair of [[4294967295,0],[4294967294,4294967295],[0,4294967296]]){
  const v=veto(lane,pin,{...row,role:'stop',status:0,[outcomes[i].counter]:pair},{...row,role:'seal'},{...row,role:'readback'});
  assert.equal(v.qualified,false);assert.equal(v.decision,'HOLD');
  assert.equal(v.reason,pair[0]===4294967294?'CONSISTENT_PROJECTION_ONLY':'NO_POSITIVE_DELTA');
  tests.push([lane,'oracle',pair,v.reason]);
 }
}
console.log(JSON.stringify({id:'Q03_SPLIT_INPUT_R1',scope:'offline_exact_marker_excerpts_not_original_artifacts',
  outcomes,oracle_blob:blob,controls_passed:tests.length,synthetic_controls:tests,cross_run_join:false,
  new_etw_capture:false,qualified:false,decision:'HOLD'},null,2));
