function replayP1(bundle,evaluateP1) {
  "use strict";
  const canonical=x=>x!==null&&typeof x==="object"?
    (Array.isArray(x)?"["+x.map(canonical).join(",")+"]":
      "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}"):
    JSON.stringify(x);
  const rows=[],failures=[];
  const checks={fixed_set:{passed:0,total:0},current:{passed:0,total:0},historical:{passed:0,total:0},
    count:{passed:0,total:0},r3_precedence:{passed:0,total:0},no_effect_and_pure:{passed:0,total:0}};
  const check=(category,id,ok)=>{
    checks[category].total++;
    if(ok)checks[category].passed++;else failures.push(category+"/"+id);
  };
  check("fixed_set","exact_scenario_ids",bundle.scenarios.map(c=>c.id).join(",")===
    "B01-proved-unknown,B01-harmed,B01-disputed-on-other-attempt,B01-precedence-clash,R3-full-repeat-before-unknown,R3-insufficient,R3-positive,R3-no-improvement,B02-missing-dedup,B02-match-dup-exact-one,B02-distinct-exact-two,B02-first-open,B02-partial,B02-unfenced,B02-zero-closed,B02-zero-unclosed,B02-wrong-attempt,B02-invalid-proof,B02-conflicting-identity,BOUNDARY-revoked-with-history");
  for(const f of bundle.scenarios){
    if(failures.length)break;
    const before=canonical(f.input);
    const r=evaluateP1(f.input); // fixture ID and expected are not passed.
    rows.push({id:f.id,result:r});
    check("current",f.id,r.admission===f.expected.admission);
    check("historical",f.id,canonical(r.historical)===canonical(f.expected.historical));
    check("count",f.id,canonical(r.count)===canonical(f.expected.count));
    check("r3_precedence",f.id,r.summary===f.expected.summary);
    check("no_effect_and_pure",f.id,canonical(f.input)===before&&
      !r.dispatch&&!r.retry&&!r.modifyEvidence&&!r.newConsume);
  }
  return JSON.stringify({classification:"MITA_R2_P1_OFFLINE_SYNTHETIC_ONLY",status:failures.length?"HOLD_MISMATCH_NO_RETRY":"PASS_FIXED_P1_REPLAY",
    checks,failures,rows,windows:"not_run",real_authority:"unverified",formal_acceptance:false,q04_paused:true})+"\n";
}
