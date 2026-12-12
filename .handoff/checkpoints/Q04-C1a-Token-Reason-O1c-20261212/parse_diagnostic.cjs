'use strict';
// O1c diagnostic output parser, never starts or admits a service.
// All inputs are bounded local strings; do not archive raw PID/birth.
const rk=['event','local_pid','local_birth','gate'];
const tk=['gate','reason','bounded_readback','service_sid_in_enabled_groups','held_exit_stop_pair','local_pid','local_birth','pin_diagnostic','ordinary_reason','ordinary_matches','ordinary_mask_if_unique','restricted_matches','restricted_mask_if_unique','cleanup_proven','formal_acceptance'];
const uint=x=>Number.isSafeInteger(x)&&x>=0&&x<=0xffffffff;
const hold=(reason,diagnostic=null)=>({gate:79,reason,diagnostic,admit:false,dispatch:false,retry:false});
function parseLine(line,keys){
 if(typeof line!=='string'||line.length>2048||/[\r\n]/.test(line))throw Error('line');
 const o=JSON.parse(line);
 if(!o||typeof o!=='object'||Array.isArray(o)||JSON.stringify(o)!==line||
    Object.keys(o).length!==keys.length||Object.keys(o).some((k,i)=>k!==keys[i]))throw Error('shape');
 return o;
}
function derive(n,m){
 if(n===0)return 'absent';
 if(n!==1)return 'duplicate';
 if(m&16)return m&4?'inconsistent':'deny_only';
 if(m&4)return 'enabled_non_deny';
 return m&2?'default_not_enabled':'disabled';
}
function assess(ready,terminal,observerExit){
 let a,b;
 try{a=parseLine(ready,rk);b=parseLine(terminal,tk)}catch{return hold('malformed')}
 if(observerExit!==79||a.gate!==79||b.gate!==79||a.event!=='observed_ready'||
    !uint(a.local_pid)||a.local_pid===0||typeof a.local_birth!=='string'||!(/^[0-9A-F]{16}$/).test(a.local_birth)||a.local_birth==='0000000000000000'||
    b.local_pid!==a.local_pid||b.local_birth!==a.local_birth||b.pin_diagnostic!=='O1c'||
    b.bounded_readback!==true||b.held_exit_stop_pair!==true||b.reason!=='bounded_readback_only'||
    b.cleanup_proven!==false||b.formal_acceptance!==false||typeof b.service_sid_in_enabled_groups!=='boolean')return hold('binding_or_incomplete');
 const n=b.ordinary_matches,m=b.ordinary_mask_if_unique,r=b.restricted_matches,f=b.restricted_mask_if_unique;
 if(![n,m,r,f].every(uint)||(n!==1&&m!==0)||(r!==1&&f!==0))return hold('mask');
 const klass=derive(n,m);
 if(b.ordinary_reason!==klass||b.service_sid_in_enabled_groups!==(klass==='enabled_non_deny'&&r===1))return hold('contradiction');
 if(klass==='duplicate'||klass==='inconsistent'||r!==1)return hold('non_qualifying_ambiguity',klass);
 return hold('diagnostic_only',klass);
}
function run(){
 const a={event:'observed_ready',local_pid:12,local_birth:'000000000000000A',gate:79};
 const base={gate:79,reason:'bounded_readback_only',bounded_readback:true,service_sid_in_enabled_groups:true,held_exit_stop_pair:true,local_pid:12,local_birth:a.local_birth,pin_diagnostic:'O1c',ordinary_reason:'enabled_non_deny',ordinary_matches:1,ordinary_mask_if_unique:4,restricted_matches:1,restricted_mask_if_unique:0,cleanup_proven:false,formal_acceptance:false};
 const table=[[1,4,'enabled_non_deny'],[0,0,'absent'],[1,16,'deny_only'],[1,2,'default_not_enabled'],[1,0,'disabled']];
 let count=0;
 function test(x,y,e,w,d){
  const z=assess(x,y,e);
  if(z.gate!==79||z.admit||z.dispatch||z.retry||z.reason!==w||(d!==undefined&&z.diagnostic!==d))throw Error('bad case '+count);
  count++;
 }
 const j=JSON.stringify;
 for(const [n,m,k] of table)test(j(a),j({...base,ordinary_matches:n,ordinary_mask_if_unique:m,ordinary_reason:k,service_sid_in_enabled_groups:k==='enabled_non_deny'}),79,'diagnostic_only',k);
 test(j(a),j({...base,ordinary_matches:2,ordinary_mask_if_unique:0,ordinary_reason:'duplicate',service_sid_in_enabled_groups:false}),79,'non_qualifying_ambiguity');
 test(j(a),j({...base,ordinary_mask_if_unique:20,ordinary_reason:'inconsistent',service_sid_in_enabled_groups:false}),79,'non_qualifying_ambiguity');
 test(j(a),j({...base,restricted_matches:2,service_sid_in_enabled_groups:false}),79,'non_qualifying_ambiguity');
 test(j(a),j({...base,ordinary_reason:'absent'}),79,'contradiction');
 test(j(a),j({...base,ordinary_matches:0}),79,'mask');
 test(j(a),j({...base,local_pid:13}),79,'binding_or_incomplete');
 test(j(a),j({...base,held_exit_stop_pair:false}),79,'binding_or_incomplete');
 test(j(a),j(base),0,'binding_or_incomplete');
 test(j(a),j(base)+'\n'+j(base),79,'malformed');
 test(j(a),j(base).replace('"gate":79','"gate":79,"gate":79'),79,'malformed');
 test(j(a),j({...base,extra:true}),79,'malformed');
 return {passed:count,scope:'synthetic_diagnostic_only',native:'not_run'};
}
module.exports={assess,run};
if(require.main===module){console.log(JSON.stringify(run()));process.exitCode=79;}
