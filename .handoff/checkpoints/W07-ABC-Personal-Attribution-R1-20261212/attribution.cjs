'use strict';
// B/C evidence-attribution regression. Only bounded archive projections, never credentials.
function route(a,b,p1){
 const lanes=['Q01','Q03_FILE','Q03_RT'];
 const valid=a?.scope==='CREATE_NEW_ONLY'&&a.execOwn===1&&a.custOwn===1&&a.execDenied===2&&a.custDenied===2&&a.cleanup===true&&
   b?.classification==='actual_run_read_only'&&b.observations?.accountDisabled===true&&b.observations.status==='HOLD'&&
   b.observations.effectiveRights==='unverified'&&b.observations.hostModified===false&&
   b.observations.allowDirect===false&&b.observations.denyDirect===false&&b.observations.allowBroadSidListed===false;
 const o={gate:79,reason:valid?'DISTINCT_RECEIPTS_NO_IDENTITY_JOIN':'UNRECOGNIZED_PROJECTION',
   prior_effect:'UNKNOWN',effective_service_logon:'unverified',independent_observer:'unverified',custody_obligations:'0/5',
   dispatch:false,register:false,consume:false,retry:false,qualified:false,formal_acceptance:false,plans:[]};
 if(!valid)return o;
 for(const lane of lanes){
   const q=p1.packet(lane,'personal_local_test','unknown');
   if(q.gate!==79||q.prior_effect!=='UNKNOWN'||[q.authorized,q.authenticated,q.dispatch,q.register,q.consume,q.retry,q.qualified,q.formal_acceptance].some(x=>x!==false)||
     q.requests.map(x=>x.id.split('/').at(-1)).join(',')!=='root,history')return {...o,reason:'UNEXPECTED_PLANNER_OUTPUT',plans:[]};
   o.plans.push({lane,requests:q.requests.map(x=>x.id)});
 }
 return o;
}
function test(markdown,policy,p1){
 function take(role){const pattern=new RegExp('^Role='+role+' OwnCreated=(\\d+) Denied=(\\d+) MarkersClean=True$','m');const m=markdown.match(pattern);if(!m)throw Error('missing role');return m.slice(1).map(Number);}
 const [execOwn,execDenied]=take('exec'),[custOwn,custDenied]=take('cust');
 const a={scope:markdown.includes('ActualNativeOutcome=PASS_CREATE_NEW_ONLY')?'CREATE_NEW_ONLY':'UNKNOWN',execOwn,execDenied,custOwn,custDenied,cleanup:markdown.includes('all three test leaves empty')};
 const clone=x=>JSON.parse(JSON.stringify(x));let total=0;
 function t(want,mut=()=>{},p=p1){const x={a:clone(a),b:clone(policy)};mut(x);const z=route(x.a,x.b,p);
   if(z.reason!==want||z.gate!==79||z.prior_effect!=='UNKNOWN'||z.custody_obligations!=='0/5'||
     [z.dispatch,z.register,z.consume,z.retry,z.qualified,z.formal_acceptance].some(v=>v!==false))throw Error(want);
   const ids=z.plans.flatMap(q=>q.requests);
   if(ids.length!==(want==='DISTINCT_RECEIPTS_NO_IDENTITY_JOIN'?6:0)||new Set(ids).size!==ids.length)throw Error('lane collision');
   total++;
 }
 t('DISTINCT_RECEIPTS_NO_IDENTITY_JOIN');
 for(const k of Object.keys(a))t('UNRECOGNIZED_PROJECTION',x=>delete x.a[k]);
 for(const k of ['accountDisabled','allowDirect','allowBroadSidListed','denyDirect','effectiveRights','status','hostModified'])t('UNRECOGNIZED_PROJECTION',x=>delete x.b.observations[k]);
 t('UNRECOGNIZED_PROJECTION',x=>x.b.observations.effectiveRights='granted');
 for(const k of ['authorized','authenticated','dispatch','register','consume','retry','qualified','formal_acceptance'])t('UNEXPECTED_PLANNER_OUTPUT',()=>{},{packet:(...q)=>({...p1.packet(...q),[k]:true})});
 return {total,passed:total,laneRequests:route(a,policy,p1).plans,native:'not_run',decision:'HOLD'};
}
module.exports={route,test};
