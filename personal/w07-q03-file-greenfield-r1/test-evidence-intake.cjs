'use strict';
const assert=require('node:assert/strict');
const {evaluate}=require('./evidence-intake.cjs');
const h='1'.repeat(64),j='2'.repeat(64),k='3'.repeat(64);
const scope={lane:'Q03_FILE',host:'test-host',boot:'boot',lease:'lease',generation:'gen',attempt:'attempt',session:'session',clock:'qpc'};
const t={scope,controller:'controller',stop_result:0,raw_stop_sha256:h,win64_prefix_bytes:120,mode_raw:1,
	log_buffers_lost:4,loss_at_start:2,start_tick:10,stop_begin_tick:20,stop_end_tick:21,etl_sha256:j,header_sha256:k,volume:'vol',file_id:'file'};
const o={scope,reader:'observer',volume:'vol',file_id:'file',etl_sha256:j,raw_stop_sha256:h,header_sha256:k,header_mode:1,header_buffers_lost:4,read_tick:25};
const seed={scope,intake:{scope},terminal:t,observer:o};
const good=()=>true; // explicit synthetic fixture, never a deployable verifier
let count=0;
function check(data,why,verify=good){const r=evaluate(data,verify);assert.equal(r.why,why);assert.equal(r.can_dispatch,false);assert.equal(r.can_release_slot,false);assert.equal(r.accepted,false);count++;}
check(seed,'POSITIVE_STOP_METADATA_ONLY');
const noVerifier=evaluate(seed,null);assert.equal(noVerifier.why,'NO_TRUSTED_READER');count++;
check({...seed,scope:{...scope,lane:'Q03_RT'}},'WRONG_OR_MISSING_LANE');
check(seed,'E1_UNVERIFIED',()=>false);
check({...seed,terminal:{...t,stop_result:5}},'STOP_UNVERIFIED');
check({...seed,terminal:{...t,scope:{...scope,boot:'other'}}},'STOP_UNVERIFIED');
check({...seed,terminal:{...t,mode_raw:0x400001}},'E2_RAW_PROFILE_OR_WINDOW');
check({...seed,terminal:{...t,stop_end_tick:19}},'E2_RAW_PROFILE_OR_WINDOW');
check({...seed,terminal:{...t,raw_stop_sha256:'0'.repeat(64)}},'STOP_UNVERIFIED');
check({...seed,terminal:{...t,win64_prefix_bytes:121}},'E2_RAW_PROFILE_OR_WINDOW');
check({...seed,observer:{...o,reader:'controller'}},'INDEPENDENT_E2_READBACK_UNVERIFIED');
check({...seed,observer:{...o,file_id:'other'}},'INDEPENDENT_E2_READBACK_UNVERIFIED');
check({...seed,observer:{...o,header_buffers_lost:100}},'INDEPENDENT_E2_READBACK_UNVERIFIED');
check({...seed,observer:{...o,read_tick:20}},'INDEPENDENT_E2_READBACK_UNVERIFIED');
check({...seed,observer:{...o,raw_stop_sha256:j}},'INDEPENDENT_E2_READBACK_UNVERIFIED');
check({...seed,observer:undefined},'INDEPENDENT_E2_READBACK_UNVERIFIED');
check({...seed,terminal:{...t,loss_at_start:4}},'POSITIVE_STOP_METADATA_ONLY');
check({...seed,terminal:{...t,log_buffers_lost:0},observer:{...o,header_buffers_lost:0}},'NO_POSITIVE_FILE_LOSS');
check(seed,'E1_UNVERIFIED',()=>Promise.resolve(true));
check(seed,'E1_UNVERIFIED',()=>({verified:true}));
check(seed,'E1_UNVERIFIED',()=> 'true');
check({...seed,intake:Object.defineProperty({},'scope',{get(){throw Error('must not execute');}})},'INVALID_EVIDENCE_SHAPE');
check(seed,'EVIDENCE_PROVIDER_FAILED',(kind,envelope)=>{envelope.raw_stop_sha256=j;return true;});
check(seed,'EVIDENCE_PROVIDER_FAILED',()=>{throw new Error('source offline');});
console.log(JSON.stringify({passed:count,synthetic:true,native_etw:false,acceptance:false,release:false}));
