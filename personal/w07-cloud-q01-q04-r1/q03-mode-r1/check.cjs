'use strict';
// node check.cjs [pinned join.cjs]; no ETW, network, file writes or eligibility.
// Immutable input: two historical Windows job marker excerpts only. The stub
// prefix intentionally isolates the *next* gate; never a witnessed callback.
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const hash=(b,algo='sha256')=>require('node:crypto').createHash(algo).update(b).digest('hex');
const gitBlob='9178c9646d574f439f2e18abb0d515c656375435';
const filename=path.resolve(process.argv[2]||path.join(__dirname,'join.cjs'));
const source=fs.readFileSync(filename);
assert.equal(hash(Buffer.concat([Buffer.from('blob '+source.length+'\0'),source]),'sha1'),gitBlob);
const {join}=require(filename);
const raw=[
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
const RT=0x100, hybrid=0x400000;
const bind={attempt:'T_A',boot:'T_B',generation:'T_G',lane:'Q03_RT',root:'T_R',session:'T_S'};
const prop=(mode,offset,target)=>({bind,mode,LogFileNameOffset:offset,fileTarget:target});
function gate(readback){
 const props={requested:prop(RT,0,null),readback};
 const result=join({},null,null,null,{collector:{stream:{bind}}},null,props,
   {prefix:()=>({reason:'CALLBACK_PREFIX_ONLY'})},null);
 assert.equal(result.decision,'HOLD');
 assert.equal(result.qualified,false);
 return result.reason;
}
const cases=[
 ['observed_mode_even_with_ideal_target',prop(RT+hybrid,0,null),'FILE_TARGET'],
 ['projected_missing_offset',prop(RT,null,null),'FILE_TARGET'],
 ['projected_offset_absent',{bind,mode:RT,fileTarget:null},'FILE_TARGET'],
 ['projected_target_absent',{bind,mode:RT,LogFileNameOffset:0},'FILE_TARGET'],
 ['projected_target_unknown',prop(RT,0,undefined),'FILE_TARGET'],
 ['projected_scratch_offset',prop(RT,128,null),'FILE_TARGET'],
 ['projected_nonempty_target',prop(RT,0,'test.etl'),'FILE_TARGET'],
 ['unknown_flag',prop(RT+0x800000,0,null),'FILE_TARGET'],
 ['ideal_projection_without_timeline',prop(RT,0,null),'WINDOW']
];
const results=cases.map(([name,v,expected])=>{const got=gate(v);assert.equal(got,expected);return {name,got};});
const runs=raw.map(({marker,job,run},i)=>{
 const d=JSON.parse(marker.slice(marker.indexOf(' ')+1));
 assert.equal(d.run,String(run));assert.equal(d.qualified,false);
 const field=k=>{
   const matches=d.diagnostics.flatMap(l=>l.split(' ')).filter(t=>t.startsWith(k+'='));
   assert.equal(matches.length,1);const s=matches[0].split('=')[1];
   assert.match(s,/^(0|[1-9][0-9]*)$/);assert.ok(Number.isSafeInteger(+s));return +s;
 };
 for(const k of ['mode','stop_mode'])assert.equal(field(k),RT+hybrid);
 for(const k of ['baseline_rt_lost','rt_lost','process','query','stop','wait','close'])assert.equal(field(k),0);
 for(const k of ['LogFileNameOffset','fileTarget','event_out','buffer_out'])
   assert.ok(d.diagnostics.every(x=>!x.includes(k+'=')));
 const times=['qpc_callback','qpc_stop_begin','qpc_stop_end','qpc_return'].map(field);
 const [c,s,t,r]=times;assert.ok(c<s&&s<t&&s<r&&t!==r);
 assert.equal(Number(r>t),field('return_after_stop_ack'));
 assert.equal(gate({bind,mode:field('mode')}),'FILE_TARGET');
 return {job,run,commit:d.sha,source_sha256:d.source_sha256,excerpt_sha256:hash(marker),
  workflow:'.github/workflows/df-personal-q03-rt-'+(i?'loss':'cloud')+'-r1.yml',
  requested_by_source:'0x00000100',query:field('mode'),stop:field('stop_mode'),raw_hex:'0x00400100',
  readback_offset:null,readback_file_target_status:'NOT_RECORDED',null_offset_means:'unknown_not_zero',
  callback_qpc:c,stop_enter:s,stop_return:t,process_return:r,observed_order:r<t?'during_stop':'after_stop',
  callback_exit_order:'not_recorded',independent_witness:'unverified',rt_delta:0,
  strict_unprojected_gate:'FILE_TARGET',decision:'HOLD'};
});
console.log(JSON.stringify({id:'DF6-W07-Q03-RT-MODE-DISCREPANCY-R1',scope:'offline_excerpts_and_isolated_fixture_gate',
 reference:{commit:'44d42bdb4715061fc2e6781b1be38fd371aca6a0',path:'.handoff/checkpoints/W07-Q03-RT-Joined-Shape-R1-20261212/join.cjs',git_blob:gitBlob,
 sdk:'microsoft/win32metadata:generation/WinSDK/RecompiledIdlHeaders/shared/evntrace.h:610',sdk_git_blob:'d41fbbfa8cb7a14ddb954feaeea0c12c25cef04c',
 extra_bit:'0x00400000 EVENT_TRACE_STOP_ON_HYBRID_SHUTDOWN',bit_origin:'not independently established'},
 runs,tests:results,passed:results.length,semantic_projection_authorized:false,
 caveat:'No actual prefix supplied. WINDOW means the isolated target gate no longer rejected an ideal fixture; no tail, no release. Existing strict contract unchanged.',
 native:'not_run_this_review',qualified:false,decision:'HOLD'},null,2));

