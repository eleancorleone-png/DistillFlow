'use strict';
// Fixed archived job result excerpts only, NOT a general JSON validator or signed evidence.
// node replay.cjs <dev-handoff checkout at 44d42bdb4715061fc2e6781b1be38fd371aca6a0>
// Requires Node >=18. No network, original host or ETW. No cross-run composition.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const hash=(algo,b)=>require('node:crypto').createHash(algo).update(b).digest('hex');
const root=path.resolve(process.argv[2] || '.');
const pinned=(p,id)=>{
  const f=path.join(root,'.handoff',p),bytes=fs.readFileSync(f);
  assert.equal(hash('sha1',Buffer.concat([Buffer.from('blob '+bytes.length+'\0'),bytes])),id);
  return require(f);
};
const join=pinned('model-tools/w07-offline-parallel-20261212-r1/q03/q03_join.cjs','3094feb7e01fc0df4b58baf4b0e04f13845d0bea');
const drain=pinned('checkpoints/W07-Q03-RT-Drain-R1-20261212/drain.cjs','2febdab3666009304bc722c6725153966152f2f7');
const fixtures=[
  {
    "job": 151189678326,
    "run": 49148500119,
    "marker": "DF_Q03_RESULT {\"scope\":\"windows_cloud_private_file_fixture\",\"sha\":\"d45d80475f87862d70eb84dc818e62530897b871\",\"run\":\"49148500119\",\"os\":\"10.0.26100.0\",\"build\":\"passed\",\"capture\":\"one_fixture_verified\",\"file_positive_loss\":\"not_run\",\"rt\":\"not_run\",\"original_host\":\"not_run\",\"qualified\":false,\"cleanup\":\"workdir_absent\",\"source_sha256\":\"716007B7F20284BEA2AF338CAD126585F403990E49780CB4ECC3663B25BEF823\",\"exe_sha256\":\"BD837D53435E72181DDB0FB026F6CB7D14ACB96C79E93A6294A2068709E493F6\",\"code\":0,\"diagnostics\":[\"register=0\",\"start=0\",\"enable=0\",\"write=0\",\"stop=0 unregister=0\",\"stop_mode=133121 events_lost=0 file_lost=0 rt_lost=0 buffers=2\",\"process=0 close=0 seen=1 exact=1 header_mode=133121 header_buffers=2 header_events_lost=0 header_buffers_lost=0\"]}"
  },
  {
    "job": 151191293092,
    "run": 49149001228,
    "marker": "DF_Q03_RT_RESULT {\"scope\":\"windows_cloud_realtime_fixture\",\"sha\":\"0769aa798f5c89e3e795a36685f270cd0fd3117b\",\"run\":\"49149001228\",\"os\":\"10.0.26100.0\",\"build\":\"passed\",\"capture\":\"one_fixture_verified\",\"rt_positive_loss\":\"not_run\",\"file\":\"not_run\",\"drain\":\"natural_return_observed\",\"original_host\":\"not_run\",\"qualified\":false,\"cleanup\":\"workdir_absent\",\"source_sha256\":\"D29B5B3988079BDA6C34BC2C59BF847ED4E660F50E03BA74679425E8D83D96F5\",\"exe_sha256\":\"798298DA6B18E0FF5A134DBD74062C048A76DF10983C8120482738600CDA49F4\",\"code\":0,\"diagnostics\":[\"register=0\",\"start=0\",\"query=0 mode=4194560 baseline_rt_lost=0 bound=1\",\"enable=0\",\"write=0\",\"stop=0 unregister=0 wait=0 close=0 joined=1 absence_query=4201 absent=1\",\"stop_mode=4194560 bound=1 events_lost=0 file_lost=0 rt_lost=0 buffers_written=1\",\"callback_wait=0 process=0 seen=1 exact=1 buffer_callbacks=1\",\"qpc_callback=2004153174 qpc_stop_begin=2004153399 qpc_stop_end=2004162719 qpc_return=2004162439 return_after_stop_ack=0\"]}"
  },
  {
    "job": 151192395289,
    "run": 49149345893,
    "marker": "DF_Q03_RT_LOSS_RESULT {\"scope\":\"windows_cloud_rt_loss_diagnostic\",\"sha\":\"6c9c0b75b1d17e646d667b71f550eec567227bf9\",\"run\":\"49149345893\",\"os\":\"10.0.26100.0\",\"build\":\"passed\",\"capture\":\"fixture_callback_verified\",\"rt_positive_loss\":\"not_observed\",\"file\":\"not_run\",\"drain\":\"natural_return_observed\",\"original_host\":\"not_run\",\"qualified\":false,\"cleanup\":\"workdir_absent\",\"source_sha256\":\"EB03264A62BF1F05E22B8D99BDACAE07BA5845125FC3BE69EBBEF5DBB764C5AD\",\"exe_sha256\":\"229FD926D981B582ACA1FA0C06AB0EBC515F38F50BD5160E2DF3CC1CE707246E\",\"code\":0,\"diagnostics\":[\"register=0\",\"start=0\",\"query=0 mode=4194560 baseline_rt_lost=0 bound=1\",\"baseline_events_lost=0 baseline_file_lost=0 size_kib=4 min=8 max=8 actual=8\",\"enable=0\",\"write=0\",\"stop=0 unregister=0 wait=0 close=0 joined=1 absence_query=4201 absent=1\",\"tried=96 accepted_by_api=96 first_error=0 interval_ms=250 observed=96 invalid=0 pause_wait=0\",\"stop_mode=4194560 bound=1 events_lost=0 file_lost=0 rt_lost=0 buffers_written=97\",\"callback_wait=0 process=0 seen=97 exact=1 buffer_callbacks=97\",\"qpc_callback=1070184658 qpc_stop_begin=1072558508 qpc_stop_end=1072575112 qpc_return=1072576836 return_after_stop_ack=1\",\"rt_delta=0\"],\"rt_delta\":0}"
  }
];
const outcomes=[];
for(const [i,f] of fixtures.entries()){
  const j=f.marker.indexOf(' '), d=JSON.parse(f.marker.slice(j+1));
  assert.equal(f.marker.slice(0,j),['DF_Q03_RESULT','DF_Q03_RT_RESULT','DF_Q03_RT_LOSS_RESULT'][i]);
  assert.equal(d.run,String(f.run)); assert.equal(d.qualified,false);
  assert.equal(d.code,0); assert.equal(d.cleanup,'workdir_absent');
  assert.equal(d.original_host,'not_run');
  function field(prefix,key){
    const rows=d.diagnostics.filter(x=>x.startsWith(prefix+'='));
    assert.equal(rows.length,1);
    const fields=rows[0].split(' ').filter(x=>x.startsWith(key+'='));
    assert.equal(fields.length,1);const v=fields[0].split('=')[1];
    assert.match(v,/^(0|[1-9][0-9]*)$/);assert.ok(Number.isSafeInteger(+v));
    return +v;
  }
  const stop=key=>field('stop_mode',key);
  assert.equal(field('stop','stop'),0); assert.equal(stop('events_lost'),0);
  const row={job:f.job,run:f.run,commit:d.sha,excerpt_sha256:hash('sha256',f.marker),lane:i?'RT':'FILE',
    baseline:null,stop:i?stop('rt_lost'):stop('file_lost'),positive_loss:false,decision:'HOLD'};
  assert.equal(row.stop,0);
  if(i===0){
    assert.equal(field('process','header_buffers_lost'),row.stop);
    assert.equal(field('process','header_buffers'),stop('buffers'));
    row.reason='ZERO_STOP_BASELINE_NOT_RECORDED';
  }else{
    row.baseline=field('query','baseline_rt_lost');
    assert.equal(field('query','bound'),1);assert.equal(stop('bound'),1);
    assert.equal(field('query','mode'),stop('stop_mode'));
    assert.equal(field('stop','wait'),0); assert.equal(field('stop','joined'),1);
    assert.equal(field('stop','close'),0); assert.equal(field('callback_wait','process'),0);
    assert.equal(field('callback_wait','exact'),1); assert.equal(d.drain,'natural_return_observed');
    const q=k=>field('qpc_callback','qpc_'+k);
    assert.ok(q('callback')<q('stop_begin') && q('stop_begin')<q('return') && q('stop_begin')<q('stop_end'));
    row.after_ack=q('return')>q('stop_end');
    assert.equal(+row.after_ack,field('qpc_callback','return_after_stop_ack'));
    row.delta=row.stop-row.baseline;assert.equal(row.delta,0);
    if(i===2){
      assert.equal(field('tried','observed'),96);
      assert.equal(field('tried','accepted_by_api'),96);
      assert.equal(d.rt_delta,row.delta);assert.equal(field('rt_delta','rt_delta'),row.delta);
    }
    row.reason='ZERO_DELTA';
  }
  outcomes.push(row);
}
// Synthetic variation only: never fabricate the missing FILE baseline or bind
// synthetic identities to cloud results. A valid shape is still HOLD.
let checks=0;
for(const lane of ['Q03_FILE','Q03_RT']){
  const file=lane==='Q03_FILE', field=file?'LogBuffersLost':'RealTimeBuffersLost',
    object=file?'sealedETL':'drainedCallbackLog', h=x=>hash('sha256','fixture-only:'+lane+x);
  const pin={lane,profile:'personal_local_test',attempt:h('a'),boot:h('b'),session:h('s'),generation:h('g')};
  const common={...pin,[object]:h('o'),stopDigest:h('d')};
  for(const [k,pair,edit,reason] of [
    [field,[0,1],{},'CONSISTENT_PROJECTION_ONLY'],[field,[0,0],{},'NO_POSITIVE_DELTA'],
    ['EventsLost',[0,1],{},'BINDING'],['queueOverflow',[0,1],{},'BINDING'],
    [field,[],{},'NO_POSITIVE_DELTA'],[field,[0,1],{session:h('other')},'BINDING'],
    [field,[0,1],{generation:h('old')},'BINDING'],[field,[0,1],{[object]:''},'ARTIFACT']
  ]){
    const result=join(lane,pin,{...common,role:'stop',status:0,[k]:pair},{...common,role:'seal'},{...common,role:'readback',...edit});
    assert.equal(result.reason,reason);assert.equal(result.decision,'HOLD');assert.equal(result.qualified,false);checks++;
  }
}
const bind={lane:'Q03_RT',attempt:'T_A',boot:'T_B',generation:'T_G',root:'T_R',session:'T_S'};
for(const ackFirst of [true,false]) for(const n of [1,97]){
  for(const [delta,ret,drops,expected] of [[0,0,0,'RT_COUNTER'],[1,1223,0,'DRAIN'],[1,0,1,'TERMINAL'],[1,0,0,'TRACE_SHAPE_ONLY']]){
    const rows=[['BASE',0,0,0],['OPEN'],['PROCESS_ENTER']];
    for(let i=1;i<=n;i++)rows.push(['EVENT_IN',i,'T_E'+i],['EVENT_OUT',i,'T_E'+i,'RETAINED'],['BUFFER_IN',i,'T_B'+i],['BUFFER_OUT',i,'T_B'+i,'CONTINUE']);
    const end=[['STOP_OK',delta,0,0],['PROCESS_RETURN',ret]];
    rows.push(['STOP_ENTER'],...(ackFirst?end:end.reverse()),['CLOSE_RETURN',0],['SEALED',n,n,drops]);
    const log=role=>({bind:{...bind},role,rows:rows.map((r,i)=>[i+1,i+1,'T_G',...r])});
    const v=drain.replay({bind,issued:1,expires:512},log('consumer'),log('observer'));
    assert.equal(v.reason,expected);assert.equal(v.decision,'HOLD');assert.equal(v.qualified,false);checks++;
  }
}
console.log(JSON.stringify({scope:'pinned_excerpts_and_synthetic_controls',outcomes,checks,qualified:false,retry:false,native_new_run:false}));

