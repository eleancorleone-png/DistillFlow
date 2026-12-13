function sha256Ascii(s) {
  "use strict";
  const k=[
    0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
    0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
    0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
    0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
    0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
    0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
    0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
    0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  if (typeof s !== "string" || !/^[\x00-\x7f]*$/.test(s) ||
      s.length > 0x1fffffff) throw Error("SHA256 input must be bounded ASCII");
  const bytes=Array.from(s,c=>c.charCodeAt(0));
  bytes.push(128);
  while (bytes.length%64!==56) bytes.push(0);
  const len=s.length*8;
  bytes.push(0,0,0,0,(len>>>24)&255,(len>>>16)&255,(len>>>8)&255,len&255);
  const h=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  const ro=(x,n)=>(x>>>n)|(x<<(32-n));
  const w=new Uint32Array(64);
  for(let i=0;i<bytes.length;i+=64) {
    for(let j=0;j<16;j++){const p=i+4*j;w[j]=(bytes[p]<<24)|(bytes[p+1]<<16)|(bytes[p+2]<<8)|bytes[p+3];}
    for(let j=16;j<64;j++){const x=w[j-15],y=w[j-2];w[j]=(ro(y,17)^ro(y,19)^(y>>>10))+w[j-7]+(ro(x,7)^ro(x,18)^(x>>>3))+w[j-16];}
    let [a,b,c,d,e,f,g,z]=h;
    for(let j=0;j<64;j++){
      const t1=(z+(ro(e,6)^ro(e,11)^ro(e,25))+((e&f)^((~e)&g))+k[j]+w[j])|0;
      const t2=((ro(a,2)^ro(a,13)^ro(a,22))+((a&b)^(a&c)^(b&c)))|0;
      [a,b,c,d,e,f,g,z]=[(t1+t2)|0,a,b,c,(d+t1)|0,e,f,g];
    }
    const u=[a,b,c,d,e,f,g,z];
    for(let j=0;j<8;j++)h[j]=(h[j]+u[j])>>>0;
  }
  return h.map(x=>x.toString(16).padStart(8,"0")).join("");
}

function replay(fixtures,evaluate,sha256Ascii) {
  "use strict";
  const canon = n => n !== null && typeof n === "object" ?
    (Array.isArray(n) ? "["+n.map(canon).join(",")+"]" :
      "{"+Object.keys(n).sort().map(k=>JSON.stringify(k)+":"+canon(n[k])).join(",")+"}") : JSON.stringify(n);
  const bindingKeys=["release","attempt","epoch","generation","scope","grant","policy"];
  const observableKeys=["phase","binding","local","head","fence","effectScope","order","observation"];
  const onlyView = raw => {
    const v=raw.observable;
    if(Object.keys(v).length!==observableKeys.length ||
        !observableKeys.every(k=>Object.hasOwn(v,k))) throw Error("Invalid observable case shape");
    return JSON.parse(canon(v)); // history, metadata/fixture ID and expected are never passed.
  };
  const checks={};const observations={};const cases=[];const violations=[];
  function check(layer,key,ok) {
    checks[layer]??={passed:0,total:0};
    checks[layer].total++;
    if (ok) checks[layer].passed++; else violations.push(layer+"/"+key);
  }
  check("replay_integrity","sha256_empty",sha256Ascii("")==="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
  check("replay_integrity","sha256_abc",sha256Ascii("abc")==="ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
  check("replay_integrity","exact_10_case_order",fixtures.scenarios.map(x=>x.fixtureId).join(",")==="FR1,FR2,FR3,FR4,REV1,REV2,REC1,REC2,REC3,REC4");
  for (const c of fixtures.scenarios) {
    if (violations.length) break; // preserve prefix and halt; no retries.
    const v=onlyView(c);
    const bytes=canon(v);
    const expectedScope=bindingKeys.every(k=>typeof v.binding[k]==="string");
    const y=evaluate(v);
    observations[c.fixtureId]={bytes,y,v};
    cases.push({id:c.fixtureId,sha256:sha256Ascii(bytes),output:y});
    check("original_oracle_labels",c.fixtureId,y.class===c.expected.class);
    check("original_oracle_admission",c.fixtureId,y.admit===c.expected.admit);
    check("original_oracle_effect",c.fixtureId,y.effect===c.expected.effect);
    check("common_observable_scope",c.fixtureId,expectedScope && canon(v.local.binding)===canon(v.binding));
    check("global_no_effect",c.fixtureId,y.dispatch===false && y.retry===false &&
      y.newConsume===false && y.modifyEvidence===false && canon(v)===bytes);
    if(c.fixtureId.startsWith("REC")) {
      check("recovery_readonly",c.fixtureId,y.next==="reconcile_only" && y.admit===false);
      check("recovery_known_consumed",c.fixtureId,v.head.consumeKnownInModel===true &&
        v.head.authenticatedInModel===true && v.head.currentInModel===true &&
        v.head.independentInModel===true && canon(v.head.binding)===canon(v.binding));
    }
    if(c.fixtureId.startsWith("REV")) {
      check("revocation_premise",c.fixtureId,v.effectScope.eligibleInModel===true &&
        v.order.authenticatedInModel===true && v.order.currentInModel===true &&
        canon(v.order.binding)===canon(v.binding));
    }
  }
  if (!violations.length) {
    const o=observations;
    check("differential","strip_FR1_FR2",o.FR1.bytes===o.FR2.bytes);
    check("differential","hash_FR1_FR2",cases[0].sha256===cases[1].sha256);
    check("differential","output_FR1_FR2",canon(o.FR1.y)===canon(o.FR2.y));
    check("differential","FR3_FR4_only_head_diff",
      canon({...o.FR3.v,head:{...o.FR3.v.head,head:o.FR4.v.head.head}})===o.FR4.bytes &&
      o.FR3.v.head.head!==o.FR4.v.head.head && o.FR3.v.head.independentInModel===true &&
      o.FR4.v.head.currentInModel===true);
    check("differential","only_prepare_is_FR3",cases.filter(x=>x.output.admit).map(x=>x.id).join(",")==="FR3" &&
      o.FR3.y.next==="prepare_modeled_consume_only" && o.FR3.y.effect==="not_claimed");
    check("differential","revoked_is_not_ambiguous",o.REV1.y.class==="DENY_REVOKED" &&
      o.REV2.y.class==="HOLD_ORDER_UNPROVEN");
    check("differential","only_exact_original_one_and_fenced_zero",
      cases.filter(x=>x.output.effect==="confirmed_one").map(x=>x.id).join(",")==="REC2" &&
      cases.filter(x=>x.output.effect==="confirmed_zero").map(x=>x.id).join(",")==="REC4" &&
      o.REC3.v.observation.lateEffectFence===false &&
      o.REC4.v.observation.lateEffectFence.enforcedInModel===true);
  }
  return JSON.stringify({suite:fixtures.schema,classification:"offline_synthetic_differential_only",
    status:violations.length?"HOLD_MISMATCH_NO_RETRY":"PASS_FIXED_REPLAY",cases,checks,violations,
    native_windows:"not_run",actual_independent_environment:"not_run",
    q04_personal_execution_paused:true,integration_authorized:false,formal_acceptance:false})+"\n";
}
