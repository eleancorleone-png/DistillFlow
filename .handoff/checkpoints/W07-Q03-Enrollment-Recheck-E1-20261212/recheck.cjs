'use strict';
// Q03 E1: pure, synthetic continuity oracle after pre-registration, not a validator of real evidence.
// Admitted inventory never arms, issues, reads OS state or reserves anything. All labels fictitious.
// Baselines: b737e01a1db1c62983ed83010758e6adc73d4114 Q03 and 431914a6478329bebc516b08834051bcaf939384.
// Prior input-only preregistration oracle: SHA256 82ef41adc13b51ca0ce3606841cb1979819b64330e4cafbd4d879d52f1401a87.
// Input: JSON-decoded snapshots and a synthetic current tick in a single fixed test clock.
// No real key, signature verification, freshness guarantee or effective identity assertion.
const lanes = ['Q03_FILE','Q03_RT'];
function pins(lane) {
  return {lane,host:'fixture-host',boot:'fixture-boot',contract:'fixture-contract',
    candidate:lane+'-image',manifest:lane+'-manifest',original:lane+'-record',trustPin:'fixture-pin',
    issuer:'issuer-A',controller:lane+'-controller',observer:'observer-B',custodian:'custodian-C',
    revoker:'registry-D',nonce:lane+'-ticket',expires:150,
    rootVolume:'volume-Z',rootObject:lane+'-directory',rootGeneration:12,aclEpoch:5,
    readbackBy:'observer-B',readbackVolume:'volume-Z',readbackObject:lane+'-directory',
    readbackGeneration:12,resource:'shared-trace-slot',cleanup:lane+'-cleanup'};
}
function sample(lane,tick) {
  return {...pins(lane),ordinal:7,head:'fixture-head-7',state:'current',consumed:false,
    conflict:false,retained:true,tick};
}
const hold = reason => ({reason,armed:false,effect:false,retry:false,qualified:false});
const integer = n => Number.isSafeInteger(n) && n >= 0;
function check(lane,before,after,now) {
  if(!lanes.includes(lane)) return hold('LANE');
  const p=pins(lane), keys=Object.keys(sample(lane,0));
  for (const r of [before,after]) {
    if (!r || typeof r !== 'object' || Array.isArray(r) ||
        Object.keys(r).length!==keys.length || !keys.every(k=>Object.hasOwn(r,k))) return hold('SHAPE');
    if(!Object.keys(p).every(k=>r[k]===p[k])) return hold('PIN_CHANGED');
    if(r.retained!==true || r.conflict!==false || r.consumed!==false) return hold('HANDOFF_UNSAFE');
    if(r.state!=='current') return hold('REVOKED_OR_UNKNOWN');
    if(!integer(r.ordinal)||!integer(r.tick)||typeof r.head!=='string') return hold('TYPE');
  }
  if(!integer(now)||before.tick<100||after.tick<=before.tick||after.tick!==now||now>=p.expires)
    return hold('TIME_OR_STALE');
  if(before.ordinal!==7||before.head!=='fixture-head-7') return hold('BASE_HEAD');
  if(after.ordinal<before.ordinal) return hold('ROLLBACK');
  if(after.ordinal>before.ordinal) return hold('NEW_HEAD_RECONCILE');
  if(after.head!==before.head) return hold('HEAD_CONFLICT');
  return hold('SYNTHETIC_CONTINUITY_ONLY_NOT_ARMED');
}
function run() {
  const counts={};
  for(const lane of lanes) {
    const a=sample(lane,101), b=sample(lane,110);
    let n=0;
    function expect(tag,reason,left=a,right=b,now=110) {
      const v=check(lane,left,right,now);
      if (v.reason!==reason || v.armed!==false || v.effect!==false || v.retry!==false || v.qualified!==false)
        throw new Error(lane+':'+tag+':'+JSON.stringify(v));
      n++;
    }
    expect('synthetic','SYNTHETIC_CONTINUITY_ONLY_NOT_ARMED');
    expect('cross-lane','PIN_CHANGED',a,sample(lanes.find(l=>l!==lane),110));
    for(const k of Object.keys(pins(lane))) {
      const flip=r=>({...r,[k]:typeof r[k]==='number'? r[k]+1 : r[k]+'-other'});
      expect('changed:'+k,'PIN_CHANGED',a,flip(b));
      expect('both:'+k,'PIN_CHANGED',flip(a),flip(b));
    }
    for (const [delta,reason] of [
      [{state:'revoked',ordinal:8},'REVOKED_OR_UNKNOWN'],[{state:'unknown'},'REVOKED_OR_UNKNOWN'],
      [{consumed:true},'HANDOFF_UNSAFE'],[{retained:false},'HANDOFF_UNSAFE'],[{conflict:true},'HANDOFF_UNSAFE'],
      [{ordinal:6},'ROLLBACK'],[{ordinal:8,head:'fixture-head-8'},'NEW_HEAD_RECONCILE'],
      [{head:'fixture-head-7b'},'HEAD_CONFLICT'],[{ordinal:'7'},'TYPE'],[{ordinal:2**53},'TYPE'],
      [{tick:101},'TIME_OR_STALE'],[{tick:109},'TIME_OR_STALE'],[{tick:111},'TIME_OR_STALE'],
      [{extra:true},'SHAPE'],[{consumed:0},'HANDOFF_UNSAFE'] ])
      expect(JSON.stringify(delta),reason,a,{...b,...delta});
    expect('late','TIME_OR_STALE',a,{...b,tick:150},150);
    expect('stale initial','TIME_OR_STALE',{...a,tick:99});
    expect('formerly revoked','REVOKED_OR_UNKNOWN',{...a,state:'revoked'});
    expect('paired rollback','BASE_HEAD',{...a,ordinal:6},{...b,ordinal:6});
    expect('lost readback','SHAPE',a,null);
    expect('mutual replacement','PIN_CHANGED',a,{...b,rootObject:'other',readbackObject:'other'});
    counts[lane]={total:n,successful_shape_only:1,rejected:n-1};
  }
  return counts;
}
module.exports={check,run};
if(require.main===module) console.log(JSON.stringify(run()));
