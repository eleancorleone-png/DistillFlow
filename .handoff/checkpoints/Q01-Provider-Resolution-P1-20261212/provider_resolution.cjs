'use strict';
// Q01 P1: data-only triage. No credentials, signing, filesystem, environment,
// platform access, symbol loading, linking, native dispatch or authorization.
// Call diagnose(index, observation) on plain JSON projections kept SEPARATE:
// index = independently reviewed, original installer/build and enrollment index;
// observation = symbol inventory + read-only observations of ONE existing attempt.
// Values must be derived off-line from retained originals, not from candidate
// assertions. This code only compares projections. It cannot verify signatures,
// actual role isolation, ABI, native disposition, source bytes or trust.
// Never manufacture a transaction to fill absent observations. Pass null instead.
// Synthetic regression: node provider_resolution.cjs (exit success = tests only).
// Sources: W07-Q01-Q02-pinned-source-addendum-20261212.md @3049623a96af788f093294d0511cd0eebfea2e3c
// W07-Q01-Q03-native-gates-R2-20261212.json @b737e01a1db1c62983ed83010758e6adc73d4114
const PINS = Object.freeze({
  "bundle": "ec03316fd5264b3af7d5fff48db974e0fa5dfae561654a060d71079e532e0e1e",
  "original": "0c502c4066a67d59c52505997e5e747908d6f63494bbd62d4f0282e50d58c362",
  "patch": "6cdc51e06a977058713c00705b69c714ff419411045c25ea12a9457d2df904c0",
  "retirement": "db2098706ca19d729d939c9683c6a55663e96cae7e10b2350c97f72ef7f76fa0",
  "derived": "bb7d2e8af509fac2322d9c59dc5752678a1587d87547073a2037934a154d5564"
});
const OPS = ['borrow','verify','live','retire'].map(k => 'q01_commissioned::' + k);
const obj = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const hash = x => typeof x === 'string' && /^[a-f0-9]{64}$/.test(x) && !/^0+$/.test(x);
const exact = (a, b, keys) => obj(a) && obj(b) && keys.every(k =>
  Object.hasOwn(a,k) && Object.hasOwn(b,k) && hash(a[k]) && a[k] === b[k]);
const binds = ['installer','providerManifest','enrollment','warrant','boot','nonce',
  'attempt','heldDbIdentity','openGeneration','issuer','observer','custodian','candidate'];
function diagnose(index, observation) {
  const gaps = [];
  const x = obj(index) ? index : {};
  const y = obj(observation) ? observation : {};
  const check = (v, tag) => { if (!v) gaps.push(tag); };
  check(exact(x.sources,PINS,Object.keys(PINS)), 'SOURCE_LINEAGE');
  check(y.brokerSource === PINS.derived && exact(x,y,['brokerObject']), 'BROKER_BUILD');
  // Definitions normalized by the independent reader, never just declarations.
  // Multiple artifacts allowed; each definition has an independent artifact + ABI pin.
  const defs = Array.isArray(y.definitions) ? y.definitions : [];
  check(defs.length === OPS.length, 'INVENTORY');
  for (const op of OPS) {
    const hits = defs.filter(d => obj(d) && d.name === op);
    check(hits.length === 1 && obj(x.ops) && Object.hasOwn(x.ops,op)
      && hits[0].kind === 'defined' && exact(x.ops[op],hits[0],['artifact','abi']),
      'BACKEND_' + op.split('::')[1]);
  }
  check(exact(x,y,binds), 'ATTEMPT_BINDING');
  check(new Set([x.candidate,x.issuer,x.observer,x.custodian]).size === 4
    && x.enrollment !== x.warrant && x.installer !== x.candidate, 'ROLE_OR_WARRANT_ALIAS');
  check([x.notBefore,y.consumedAt,x.expires].every(v=>Number.isSafeInteger(v) && v>=0)
    && x.notBefore <= y.consumedAt && y.consumedAt < x.expires,'TIME_WINDOW');
  check(y.revocation === 'clear' && exact(x,y,['revocationReadback']), 'REVOCATION');
  check(y.consumption === 'durable_once' && exact(x,y,['consumptionRecord']), 'CONSUMPTION');
  check(['released','durable_takeover'].includes(y.terminal) && x.terminal === y.terminal
    && y.pending === false && exact(x,y,['terminalRecord']), 'TERMINAL');
  // Ambiguity is sticky: even a second unrelated defect cannot downgrade it.
  return {status:'HOLD_NO_LINK', disposition: gaps.length ? 'HOLD_UNKNOWN' : 'CONSISTENT_CLAIMS_ONLY', gaps,
    link:false, dispatch:false, retry:false, qualified:false, authenticity:'unverified'};
}
function fixture() {
  // Counter labels are synthetic placeholders only; never export as authority.
  let i=0; const tag=()=>(++i).toString(16).padStart(64,'0');
  const x={sources:{...PINS},ops:{},notBefore:10,expires:20,terminal:'released'};
  for(const key of binds.concat(['brokerObject','revocationReadback','consumptionRecord','terminalRecord'])) x[key]=tag();
  const y={definitions:[],pending:false,revocation:'clear',consumption:'durable_once',
    consumedAt:10,brokerSource:PINS.derived,terminal:x.terminal};
  for(const [key,v] of Object.entries(x)) if(hash(v)) y[key]=v;
  for(const name of OPS) {
    x.ops[name]={artifact:tag(),abi:tag()};
    y.definitions.push({name,kind:'defined',...x.ops[name]});
  }
  return [x,y];
}
function selftest(){
  const cases=[];
  function run(id,mutate,expected,disp=expected?'HOLD_UNKNOWN':'CONSISTENT_CLAIMS_ONLY'){
    const pair=fixture(); mutate(...pair);
    const r=diagnose(...pair);
    if(r.status!=='HOLD_NO_LINK'||r.link||r.dispatch||r.retry||r.qualified||
      r.disposition!==disp||(expected?!r.gaps.includes(expected):r.gaps.length!==0)) throw Error(id);
    cases.push(id);
  }
  run('released',()=>{});
  run('durable takeover',(x,y)=>x.terminal=y.terminal='durable_takeover');
  run('wrapper only',(x,y)=>y.definitions=[], 'INVENTORY');
  run('duplicate',(x,y)=>y.definitions[0]=y.definitions[1], 'BACKEND_verify');
  for(const op of OPS) run('undefined '+op,(x,y)=>y.definitions.find(d=>d.name===op).kind='declared','BACKEND_'+op.split('::')[1]);
  run('wrong ABI',(x,y)=>y.definitions[0].abi=x.attempt,'BACKEND_borrow');
  run('wrong object',(x,y)=>y.definitions[2].artifact=x.attempt,'BACKEND_live');
  run('old broker',(x,y)=>y.brokerSource=PINS.original,'BROKER_BUILD');
  run('wrong lineage',x=>x.sources.patch=PINS.original,'SOURCE_LINEAGE');
  for(const key of binds) run('mismatch '+key,(x,y)=>y[key]=PINS.original,'ATTEMPT_BINDING');
  run('numeric DB pointer',(x,y)=>x.heldDbIdentity=y.heldDbIdentity=42,'ATTEMPT_BINDING');
  run('zero root',(x,y)=>x.installer=y.installer='0'.repeat(64),'ATTEMPT_BINDING');
  run('self observation',(x,y)=>x.observer=y.observer=x.candidate,'ROLE_OR_WARRANT_ALIAS');
  run('warrant reused',(x,y)=>x.warrant=y.warrant=x.enrollment,'ROLE_OR_WARRANT_ALIAS');
  run('exclusive deadline',(x,y)=>y.consumedAt=x.expires,'TIME_WINDOW');
  run('before issue',(x,y)=>y.consumedAt=9,'TIME_WINDOW');
  run('revoked',(x,y)=>y.revocation='revoked','REVOCATION');
  run('unknown consume',(x,y)=>y.consumption='unknown','CONSUMPTION');
  run('pending takeover',(x,y)=>{x.terminal=y.terminal='durable_takeover';y.pending=true;},'TERMINAL');
  run('72 is not release',(x,y)=>y.terminal=72,'TERMINAL');
  run('missing original',(x,y)=>delete x.terminalRecord,'TERMINAL');
  run('absent index',(x,y)=>{for(const k of Object.keys(x)) delete x[k];},'SOURCE_LINEAGE');
  const empty=diagnose(null,null);
  if(empty.disposition!=='HOLD_UNKNOWN'||empty.link||empty.dispatch||empty.retry||empty.qualified)throw Error('empty');
  cases.push('empty');
  return {mode:'synthetic_projection_only',passed:cases.length,cases,status:'HOLD_NO_LINK',
    native:'not_run',credentials:'none',independent_review:'not_run',qualified:false};
}
module.exports={diagnose,selftest};
if(require.main===module) console.log(JSON.stringify(selftest()));
