'use strict';
// B1 | NEW offline transport prefilter, not a replacement for the original
// contract, wire formats, X1 inventory, E1 role/root checks, or P1.
// Primitive canonical ASCII strings ONLY. No normalization of source bytes.
// A future trusted adapter must verify original signatures separately,
// match each projection back to those bytes, and independently supply the
// pins, one-boot clock, two fresh registry challenges and retained head.
// Never accept pin data from a candidate. No trust source is connected here.
// Signature slots are syntax only, NOT checked signatures. No secrets, OS,
// keys, signing, hashing, persistence, retry, authority or side effects.
// Run "node intake.cjs" for synthetic regressions only.
const lanes = ['Q01','Q03_FILE','Q03_RT'];
const id = s => typeof s==='string' && /^[0-9a-f]{64}$/.test(s) && !/^0+$/.test(s);
const tick = n => Number.isSafeInteger(n) && n>=0;
const binding = ['rootPin','issuer','revoker','observer','custodian','executor','host','boot',
  'contract','candidate','manifest','enrollment','rootObject','rootGeneration','resource','cleanup'];
const attempt = ['warrant','attempt','nonce'];
const fresh = ['challengeA','challengeB','head'];
const prefix = ['domain','lane'];
const base = [...prefix,...binding];
const grant = [...base,...attempt,'notBefore','expires'];
const signed = ['signatureHex'];
const pin = [...grant,...fresh,'ordinal','readA','readB'];
const read = [...grant,'challenge','ordinal','head','observed','state','consumed',...signed];
const label = kind => 'DF6/W07/personal_local_test/B1/'+kind;
function parse(s, fields, kind) {
  if (typeof s!=='string' || s.length>4096 || !/^[\x21-\x7e]+$/.test(s)) return null;
  // Flat records only. Reject nesting before JSON.parse (bounded memory).
  if(s[0]!=='{' || s.at(-1)!=='}' || /[{}\[\]\\]/.test(s.slice(1,-1))) return null;
  let v;
  try { v=JSON.parse(s); } catch { return null; }
  const keys=Object.keys(v);
  if (keys.length!==fields.length || !fields.every((key,i)=>keys[i]===key) ||
      JSON.stringify(v)!==s || v.domain!==label(kind)) return null;
  if (kind!=='pins' && !(typeof v.signatureHex==='string' &&
      /^[0-9a-f]{128}$/.test(v.signatureHex) && !/^0+$/.test(v.signatureHex))) return null;
  return v;
}
const hold = reason => Object.freeze({reason,authenticated:false,authorized:false,
  consume:false,effect:false,retry:false,qualified:false});
function inspect(lane, pinWire, enrollmentWire, warrantWire, firstWire, lastWire, now) {
  if (!lanes.includes(lane)) return hold('LANE');
  const p=parse(pinWire,pin,'pins');
  if(!p || p.lane!==lane || ![...binding,...attempt,...fresh].every(k=>id(p[k])) ||
      ![p.ordinal,p.readA,p.readB,p.notBefore,p.expires,now].every(tick))
    return hold('PINS');
  if(new Set([p.issuer,p.revoker,p.observer,p.custodian,p.executor,p.candidate,p.rootPin]).size!==7 ||
      p.enrollment===p.warrant || p.attempt===p.nonce || p.challengeA===p.challengeB)
    return hold('ALIAS');
  const e=parse(enrollmentWire,[...base,...signed],'enrollment');
  const w=parse(warrantWire,[...grant,'uses',...signed],'warrant');
  const a=parse(firstWire,read,'registry');
  const b=parse(lastWire,read,'registry');
  if(!e || !w || !a || !b) return hold('WIRE');
  if(![e,w,a,b].every(x=>x.lane===lane && binding.every(k=>x[k]===p[k])))
    return hold('ENROLLMENT_BINDING');
  if(![w,a,b].every(x=>[...attempt,'notBefore','expires'].every(k=>x[k]===p[k])) || w.uses!==1)
    return hold('WARRANT_BINDING');
  if(new Set([e,w,a,b].map(x=>x.signatureHex)).size!==4) return hold('REUSED_SIGNATURE_SLOT');
  if(a.challenge!==p.challengeA || b.challenge!==p.challengeB ||
      a.observed!==p.readA || b.observed!==p.readB) return hold('CHALLENGE_BINDING');
  if(!(p.notBefore<=p.readA && p.readA<p.readB && p.readB===now && now<p.expires))
    return hold('TIME');
  for (const x of [a,b]) {
    if (x.state!=='current' || x.consumed!==false) return hold('REVOKED_USED_OR_UNKNOWN');
    if (!tick(x.ordinal) || !id(x.head)) return hold('REGISTRY_TYPE');
    if (x.ordinal<p.ordinal) return hold('ROLLBACK');
    if (x.ordinal>p.ordinal) return hold('RECONCILE');
    if (x.head!==p.head) return hold('FORK');
  }
  return hold('HOLD_MISSING_EXTERNAL_VERIFIER');
}
function fixtures(lane) {
  let seq=100*lanes.indexOf(lane);
  const marker = () => (++seq).toString(16).padStart(64,'0');
  const tags = keys => Object.fromEntries(keys.map(k=>[k,marker()]));
  const common={lane,...tags(binding)};
  const active={...common,...tags(attempt),notBefore:10,expires:30};
  const p={domain:label('pins'),...active,...tags(fresh),ordinal:5,readA:11,readB:12};
  // Marker text only; no key, signature generation or positive authentication.
  const e={domain:label('enrollment'),...common,signatureHex:'a'.repeat(128)};
  const w={domain:label('warrant'),...active,uses:1,signatureHex:'b'.repeat(128)};
  const r={domain:label('registry'),...active,challenge:p.challengeA,ordinal:p.ordinal,
    head:p.head,observed:p.readA,state:'current',consumed:false,signatureHex:'c'.repeat(128)};
  return [p,e,w,r,{...r,challenge:p.challengeB,observed:p.readB,signatureHex:'d'.repeat(128)}];
}
function run() {
  const counts={};
  for(const lane of lanes) {
    const original=fixtures(lane);
    const [p,e,w,a,b]=original;
    const wire=original.map(x=>JSON.stringify(x));
    let n=0;
    function test(tag,reason,i=0,value=wire[0],now=12,which=lane) {
      const args=wire.slice();
      args[i]=typeof value==='string'?value:JSON.stringify(value);
      const actual=inspect(which,...args,now);
      if(actual.reason!==reason || ['authenticated','authorized','consume','effect','retry','qualified']
         .some(k=>actual[k]!==false)) throw Error(lane+' '+tag+': '+JSON.stringify(actual));
      ++n;
    }
    test('consistent but untrusted','HOLD_MISSING_EXTERNAL_VERIFIER');
    test('unknown lane','LANE',0,p,12,'Q02');
    test('wrong lane','PINS',0,p,12,lanes[(lanes.indexOf(lane)+1)%3]);
    test('alias','ALIAS',0,{...p,executor:p.issuer});
    test('distinct challenges','ALIAS',0,{...p,challengeA:p.challengeB});
    test('bad root','PINS',0,{...p,rootPin:'0'.repeat(64)});
    test('clock stale','TIME',0,p,13);
    test('clock unsafe','PINS',0,p,2**53);
    test('wrong role domain','WIRE',1,w);
    test('invalid marker','WIRE',2,{...w,signatureHex:'f'.repeat(127)});
    test('copied marker','REUSED_SIGNATURE_SLOT',4,{...b,signatureHex:a.signatureHex});
    test('reuse','WARRANT_BINDING',2,{...w,uses:2});
    test('unsolicited','WIRE',2,{...w,verified:true});
    for(const k of binding) test('enrollment '+k,'ENROLLMENT_BINDING',1,{...e,[k]:p.head});
    for(const k of attempt) test('warrant '+k,'WARRANT_BINDING',2,{...w,[k]:p.head});
    for(let i=0;i<wire.length;i++) {
      const reason=i===0?'PINS':'WIRE', s=wire[i];
      test('missing '+i,reason,i,null);
      test('duplicate '+i,reason,i,s.replace('{','{"lane":"wrong",'));
      test('foreign '+i,i===0?'PINS':'ENROLLMENT_BINDING',i,{...original[i],lane:lanes[(lanes.indexOf(lane)+1)%3]});
      test('escape '+i,reason,i,s.replace('domain','\\u0064omain'));
      test('newline '+i,reason,i,s+'\n');
      test('too long '+i,reason,i,'A'.repeat(4097));
    }
    for(const [i,x] of [[3,a],[4,b]]) {
      test('stale '+i,'ROLLBACK',i,{...x,ordinal:4});
      test('advanced '+i,'RECONCILE',i,{...x,ordinal:6});
      test('fork '+i,'FORK',i,{...x,head:p.nonce});
      test('revoked '+i,'REVOKED_USED_OR_UNKNOWN',i,{...x,state:'revoked'});
      test('consumed '+i,'REVOKED_USED_OR_UNKNOWN',i,{...x,consumed:true});
      test('unknown '+i,'REVOKED_USED_OR_UNKNOWN',i,{...x,consumed:null});
      test('type '+i,'REGISTRY_TYPE',i,{...x,ordinal:'5'});
      test('wrong challenge '+i,'CHALLENGE_BINDING',i,{...x,challenge:p.nonce});
    }
    for(const [k,t] of [['expires',12],['notBefore',12]]) {
      const v=original.map(x=>JSON.stringify(Object.hasOwn(x,k)?{...x,[k]:t}:x));
      if(inspect(lane,...v,12).reason!=='TIME') throw Error(k);
      ++n;
    }
    counts[lane]=n;
  }
  return {counts,total:Object.values(counts).reduce((a,b)=>a+b,0)};
}
module.exports={inspect,run};
if(require.main===module) console.log(JSON.stringify(run()));
