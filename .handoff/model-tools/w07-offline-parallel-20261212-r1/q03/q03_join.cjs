'use strict';
// Q03 offline terminal join R1, c7990a3. Internal JSON projections only.
// Each lane uses independently supplied pins. No decoding or native decisions.
function veto(lane, pin, stop, seal, read) {
  const out = reason => ({reason, decision:'HOLD', native:'not_run', authorize:false,
    dispatch:false, retry:false, qualified:false});
  const exact = (o, keys) => !!o && Object.getPrototypeOf(o) === Object.prototype &&
    Object.keys(o).length === keys.length && keys.every(k => Object.hasOwn(o,k));
  const core = 'lane profile attempt boot session generation'.split(' ');
  const digest = s => typeof s==='string' && s.length===64 && /^[a-f0-9]+$/.test(s) && !/^0+$/.test(s);
  if (!['Q03_FILE','Q03_RT'].includes(lane) || !exact(pin, core) ||
      pin.lane!==lane || pin.profile!=='personal_local_test' ||
      !core.slice(2).every(k=>digest(pin[k]))) return out('PIN');
  const file = lane==='Q03_FILE';
  const counter = file?'LogBuffersLost':'RealTimeBuffersLost';
  const object = file?'sealedETL':'drainedCallbackLog';
  for (const [row,role] of [[stop,'stop'],[seal,'seal'],[read,'readback']]) {
    if (!exact(row, [...core,'role','stopDigest',object,...(row===stop?['status',counter]:[])]) ||
        row.role!==role || !core.every(k=>row[k]===pin[k])) return out('BINDING');
    if (![object,'stopDigest'].every(k=>digest(row[k]) && row[k]===stop[k]) ||
        row[object]===row.stopDigest) return out('ARTIFACT');
  }
  if (stop.status!==0) return out('STOP_INCOMPLETE');
  const pair=stop[counter];
  if(!Array.isArray(pair)||pair.length!==2||
      ![0,1].every(i=>Object.hasOwn(pair,i)&&Number.isInteger(pair[i])&&pair[i]>=0&&pair[i]<=0xffffffff)||
      pair[1]<=pair[0]) return out('NO_POSITIVE_DELTA');
  return out('CONSISTENT_PROJECTION_ONLY');
}
module.exports=veto;
if (require.main===module) {
  const assert=require('node:assert/strict');
  for(const lane of ['Q03_FILE','Q03_RT']){
    const file=lane==='Q03_FILE',other=file?'Q03_RT':'Q03_FILE';
    const key=file?'LogBuffersLost':'RealTimeBuffersLost',wrong=file?'RealTimeBuffersLost':'LogBuffersLost';
    const object=file?'sealedETL':'drainedCallbackLog';
    const pin={lane,profile:'personal_local_test',attempt:'1'.repeat(64),boot:'2'.repeat(64),session:'3'.repeat(64),generation:'4'.repeat(64)};
    const refs={...pin,stopDigest:'a'.repeat(64),[object]:'b'.repeat(64)};
    let n=0;
    function check(reason,mutate=()=>{}){
      const rows=[{...pin},{...refs,role:'stop',status:0,[key]:[1,2]},{...refs,role:'seal'},{...refs,role:'readback'}];
      mutate(rows);
      assert.deepEqual(veto(lane,...rows),{reason,decision:'HOLD',native:'not_run',authorize:false,dispatch:false,retry:false,qualified:false});
      n++;
    }
    check('CONSISTENT_PROJECTION_ONLY');
    for(const i of [0,1,2,3]){
      for(const k of Object.keys(pin))check(i===0&&['lane','profile'].includes(k)?'PIN':'BINDING',r=>r[i][k]=k==='lane'?other:'f'.repeat(64));
      check(i?'BINDING':'PIN',r=>r[i]=null);
      if(i){
        for(const k of ['stopDigest',object])check('ARTIFACT',r=>r[i][k]='c'.repeat(64));
        check('BINDING',r=>r[i].role='unknown');
      }
    }
    check('PIN',r=>r.forEach(t=>t.lane=other));
    check('ARTIFACT',r=>r.slice(1).forEach(t=>t[object]=t.stopDigest));
    for(const st of [234,1,'0',null])check('STOP_INCOMPLETE',r=>r[1].status=st);
    for(const k of [wrong,'EventsLost','queueOverflow'])check('BINDING',r=>{delete r[1][key];r[1][k]=[1,2];});
    for(const p of [[0,0],[1,1],[4,2],[0xffffffff,0],[-1,1],[0,4294967296],[0,1.1],[0,'1'],null,[],[1],[0,1,2]])check('NO_POSITIVE_DELTA',r=>r[1][key]=p);
    console.log(JSON.stringify({lane,checks:n,scope:'synthetic projections',native:'not_run',qualified:false}));
  }
}
