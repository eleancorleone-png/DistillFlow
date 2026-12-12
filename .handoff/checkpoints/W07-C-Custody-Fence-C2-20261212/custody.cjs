'use strict';
// W07 C2: executable custody fence, synthetic fixtures ONLY. No real inputs.
// One trusted setup per attempt. Symbols stand for already-held identities,
// not names, hashes, signed evidence, ACLs, or capabilities across processes.
// Export tests only: no route that can accept an externally supplied terminal.
const lanes=['Q01','Q03_FILE','Q03_RT'];
const frozen=Object.freeze;
const id=()=>Symbol('fixture');
const fields=['lane','boot','generation','original','attempt','warrant','epoch','head'];
const vector=lane=>frozen({lane,boot:id(),generation:id(),original:id(),
  attempt:id(),warrant:id(),epoch:id(),head:id()});
function fixture(lane) {
  if (!lanes.includes(lane)) throw Error('lane');
  const pin=vector(lane);
  const initial=frozen({pin,kind:'RESERVED',prev:null});
  let held=initial, independent=initial, fenced=false, attempts=0;
  const matches=v=>fields.every(k=>v[k]===pin[k]);
  // Synthetic, single-threaded compare-and-set. Native implementation must
  // atomically persist intent BEFORE effect and separately protect the witness.
  function begin(v) {
    if (fenced||held!==initial||independent!==initial||!matches(v))return false;
    held=frozen({pin,kind:'UNCERTAIN',prev:initial});
    independent=held;
    attempts++;
    return true;
  }
  const retained=new WeakMap();
  // Only private observer can originate a terminal tied to the exact intent.
  function observe(v,result) {
    if (fenced||held.kind!=='UNCERTAIN'||held!==independent||!matches(v)||
        !['RECORDED','FAILED'].includes(result))return null;
    const ticket=frozen({});
    retained.set(ticket,frozen({pin,kind:result,prev:held}));
    return ticket;
  }
  function append(ticket) {
    const row=retained.get(ticket);
    if (fenced||!row||row.pin!==pin)return false;
    if (held!==independent) {fenced=true;return false;}
    if (row===held)return false; // duplicate; never mutate, never issue another attempt
    if (row.prev!==held||held.kind!=='UNCERTAIN') {fenced=true;return false;}
    held=row;
    // Simulated witness commitment is separate from sending an acknowledgment.
    return true;
  }
  function witness(ticket) {
    const row=retained.get(ticket);
    if (fenced||!row||row!==held||row.prev!==independent)return false;
    independent=row;
    return true;
  }
  function read(v) {
    const exact=!fenced&&matches(v)&&held===independent&&held.pin===pin&&
      (held.kind==='RECORDED'||held.kind==='FAILED')&&held.prev.kind==='UNCERTAIN'&&
      held.prev.pin===pin&&held.prev.prev===initial;
    return frozen({history:exact?'existing_terminal':'unknown',
      terminal:exact?held.kind:null,status:'HOLD',retry:false,dispatch:false,qualified:false});
  }
  return frozen({pin,begin,observe,append,witness,read,count:()=>attempts,
    // Fault injection private to the test driver, never exported.
    rollback:()=>{held=initial;},snapshot:()=>held});
}
function run(){
  let passed=0;
  function check(ok,label){if(!ok)throw Error(label);passed++;}
  function expect(r,end,label) {
    check(r.history===(end?'existing_terminal':'unknown')&&r.terminal===end&&
      r.status==='HOLD'&&!r.retry&&!r.dispatch&&!r.qualified,label);
  }
  for (const lane of lanes) {
    const a=fixture(lane), p=a.pin;
    expect(a.read(p),null,'absence is not no-effect');
    for (const k of fields) {
      const bad=frozen({...p,[k]:k==='lane'?lanes[(lanes.indexOf(lane)+1)%3]:id()});
      check(!a.begin(bad),'intent '+k);
    }
    check(a.begin(p),'one intent');
    check(!a.begin(p)&&a.count()===1,'interrupted before terminal');
    expect(a.read(p),null,'unknown outcome');
    for (const k of fields)check(!a.observe({...p,[k]:id()},'RECORDED'),'observation '+k);
    check(!a.observe(p,'PENDING'),'nonterminal');
    const t=a.observe(p,'RECORDED'), conflict=a.observe(p,'FAILED');
    check(!a.append({...t}),'copied token');
    for (const other of lanes) {
      const b=fixture(other);
      b.begin(b.pin);
      check(!b.append(t)&&!b.witness(t),'foreign capability '+other);
      check(!a.append(b.observe(b.pin,'RECORDED')),'foreign record '+other);
    }
    check(a.append(t),'seal');
    expect(a.read(p),null,'separate witness missing');
    check(!a.begin(p),'no reissue after partial seal');
    check(!a.witness(conflict),'different witness');
    check(a.witness(t),'existing exact witness');
    expect(a.read(p),'RECORDED','lost acknowledgment resolved by read only');
    for (const k of fields)expect(a.read({...p,[k]:id()}),null,'reader '+k);
    const sealed=a.snapshot();
    check(!a.append(t)&&!a.witness(t)&&a.snapshot()===sealed,'replay unchanged');
    expect(a.read(p),'RECORDED','immutable read');
    check(!a.append(conflict)&&a.snapshot()===sealed,'conflict preserves original');
    expect(a.read(p),null,'conflicting terminals quarantined');
    check(!a.begin(p)&&a.count()===1,'no retry after conflict');
    const b=fixture(lane), q=b.pin;
    b.begin(q);
    const f=b.observe(q,'FAILED');
    check(b.append(f)&&b.witness(f),'failure retained');
    expect(b.read(q),'FAILED','failure is not success');
    b.rollback();
    expect(b.read(q),null,'witness detects rollback');
    check(!b.begin(q)&&!b.append(f)&&b.count()===1,'no second effect after rollback');
  }
  return {passed,scope:'synthetic_in_memory',native:'not_run',authenticity:'unverified',
    status:'HOLD',dispatch:false,qualified:false};
}
module.exports={run};
if(require.main===module){console.log(JSON.stringify(run()));process.exitCode=79;}
