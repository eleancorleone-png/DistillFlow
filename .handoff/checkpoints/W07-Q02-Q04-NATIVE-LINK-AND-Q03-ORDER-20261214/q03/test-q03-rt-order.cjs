"use strict";
const {classifyRtOrder:f}=require("./q03-rt-order.cjs");
function verify(diagnosticsList) {
  const results=[];
  for (const ds of diagnosticsList) {
    const o=f(ds);
    if(o.status!=="RETURN_OBSERVED_DURING_STOP_CALL" || o.qualified!==false) throw Error(JSON.stringify(o));
    const drop=ds.filter(x=>!x.startsWith("ordinal=2 "));
    const reg=ds.map(x=>x.startsWith("ordinal=5 ")?x.replace(/qpc=[0-9]+/,"qpc=0"):x);
    const raw=ds.find(x=>x.startsWith("qpc_callback="));
    const end=BigInt(/qpc_stop_end=([0-9]+)/.exec(raw)[1]);
    const amb=ds.map(x=>x.startsWith("ordinal=7 ")?x.replace(/qpc=[0-9]+/,"qpc="+(end-1n)):x);
    const oversize=ds.map(x=>x.startsWith("ordinal=9 ")?x.replace(/qpc=[0-9]+/,"qpc=9223372036854775808"):x);
    for (const copy of [drop,reg,amb,oversize]) if(f(copy).status!=="HOLD") throw Error("invalid copy accepted");
    results.push(o);
  }
  return results;
}
module.exports={verify};
