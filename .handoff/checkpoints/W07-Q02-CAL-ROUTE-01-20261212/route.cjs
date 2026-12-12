'use strict';
/*
W07 Q02 / CAL-ROUTE-01. Offline scheduling advice only. No ETW, files, keys,
authority or retries. route() accepts an already decoded inert JSON value;
never use self-reported flags as evidence. This does not replace F0-I1.
Incoming inventory: exact object from 6b83ace12e162255b07965ee16d870963c945bc5
Incoming custody notice (no payload): {kind:"notice",scope:"synthetic_markers",
  intent:sha256,closedSeal:sha256,readback:sha256,original:sha256}
Incoming stop-status projection from a *previous* attempt:
  {kind:"terminal",stop:<symbol>} -- never issue a STOP from this tool.
*/
function route(input){
  const hold = reason => Object.freeze({
    reason, decision:"HOLD", acquire:false, read_original:false, etw_action:"NONE",
    release_resource:false, retry:false, qualified:false, formal_acceptance:false
  });
  const obj = input && typeof input==="object" && !Array.isArray(input) &&
    Object.getPrototypeOf(input)===Object.prototype;
  if (!obj) return hold("INVALID");
  const exactly=keys=>Object.keys(input).length===keys.length &&
    keys.every(k=>Object.prototype.hasOwnProperty.call(input,k));
  if(exactly(["kind","stop"])&&input.kind==="terminal"){
    switch(input.stop){
      case "ERROR_MORE_DATA":return hold("STOPPED_INCOMPLETE_STATS_RECONCILE");
      case "ERROR_ACTIVE_CONNECTIONS":return hold("STOPPING_NOT_TERMINAL");
      case "ERROR_WMI_INSTANCE_NOT_FOUND":return hold("ABSENCE_NOT_SAME_GENERATION_PROOF");
      case "ERROR_SUCCESS":return hold("NEED_GENERATION_CUSTODY_AND_CLEANUP_PROOF");
      case "ERROR_ACCESS_DENIED":return hold("NO_CONTROL_PROOF_NO_ELEVATION");
      default:return hold("EFFECT_UNKNOWN_RECONCILE");
    }
  }
  if(exactly(["kind","scope","intent","closedSeal","readback","original"])&&
      input.kind==="notice"&&input.scope==="synthetic_markers"){
    const pins=[input.intent,input.closedSeal,input.readback,input.original];
    if(pins.some(x=>typeof x!=="string"||x.length!==64||!/^[0-9a-f]{64}$/.test(x)||/^0+$/.test(x))||
       new Set(pins).size!==4)return hold("MALFORMED_OR_ALIASED_NOTICE");
    return hold("REFER_FOR_EXTERNAL_AUTHENTICATION_ONLY");
  }
  if(exactly(["snapshot_commit","entries","tree_truncated","checks","q02_metadata_entries",
      "associated_metadata_paths","raw_etl_path_count","result","scope","runtime_gate",
      "collector_started","authorizes_new_capture","next"]) &&
      input.snapshot_commit==="a75407f388905c42bd288944cf7cc1f8cf80865f" &&
      input.tree_truncated===false&&input.entries===312&&input.checks===4&&
      input.q02_metadata_entries===25&&input.raw_etl_path_count===0&&
      input.runtime_gate==="HOLD_NO_ELIGIBLE_SPECIMEN"&&
      input.result==="SEARCHED_NOT_FOUND_WITH_SCOPE"&&input.collector_started===false&&
      input.authorizes_new_capture===false)return hold("WAIT_NEW_SOURCE_NO_REPEAT_SCAN");
  return hold("INVALID");
}
function test(inventory){
  const h=i=>String(i).repeat(64);
  const notice={kind:"notice",scope:"synthetic_markers",intent:h(1),closedSeal:h(2),readback:h(3),original:h(4)};
  const cases=[[inventory,"WAIT_NEW_SOURCE_NO_REPEAT_SCAN"],
    ...[{tree_truncated:true},{raw_etl_path_count:1},{snapshot_commit:"other"},
        {authorizes_new_capture:true},{collector_started:true}].map(d=>[{...inventory,...d},"INVALID"]),
    [notice,"REFER_FOR_EXTERNAL_AUTHENTICATION_ONLY"],
    [{...notice,original:notice.intent},"MALFORMED_OR_ALIASED_NOTICE"],
    [{...notice,readback:h(0)},"MALFORMED_OR_ALIASED_NOTICE"],
    [{...notice,scope:"kernel_file"},"INVALID"],[{...notice,capture:true},"INVALID"],
    [null,"INVALID"],[false,"INVALID"],[[],"INVALID"],[{},"INVALID"],
    ...[["ERROR_MORE_DATA","STOPPED_INCOMPLETE_STATS_RECONCILE"],
        ["ERROR_ACTIVE_CONNECTIONS","STOPPING_NOT_TERMINAL"],
        ["ERROR_WMI_INSTANCE_NOT_FOUND","ABSENCE_NOT_SAME_GENERATION_PROOF"],
        ["ERROR_SUCCESS","NEED_GENERATION_CUSTODY_AND_CLEANUP_PROOF"],
        ["ERROR_ACCESS_DENIED","NO_CONTROL_PROOF_NO_ELEVATION"],
        ["TIMEOUT","EFFECT_UNKNOWN_RECONCILE"],[null,"EFFECT_UNKNOWN_RECONCILE"]]
       .map(([stop,reason])=>[{kind:"terminal",stop},reason])];
  for(const [v,expected] of cases){
    const p=route(v);
    if(p.reason!==expected||p.decision!=="HOLD"||p.etw_action!=="NONE"||
       [p.acquire,p.read_original,p.release_resource,p.retry,p.qualified,p.formal_acceptance].some(x=>x!==false))
      throw Error("routing regression "+expected);
  }
  return {passed:cases.length,total:cases.length,inventory:route(inventory)};
}
module.exports={route,test};
