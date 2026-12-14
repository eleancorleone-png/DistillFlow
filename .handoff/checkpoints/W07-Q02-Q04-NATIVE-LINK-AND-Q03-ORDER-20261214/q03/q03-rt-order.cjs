"use strict";
// Timing classification only; not a generation, observation, or admission proof.
function classifyRtOrder(diagnostics) {
  const phases=["PROCESS_ENTER","EVENT_IN","EVENT_OUT","BUFFER_IN","BUFFER_OUT","STOP_ENTER","PROCESS_RETURN","STOP_RETURN","CLOSE_RETURN"];
  const tick=s=>BigInt(s);
  const hold=reason=>({status:"HOLD",reason,qualified:false});
  if (!Array.isArray(diagnostics) || diagnostics.length>96 ||
      diagnostics.some(x=>typeof x!=="string" || x.length>4096)) return hold("FORMAT");
  const rows=diagnostics.filter(x=>x.startsWith("ordinal=")).map(x=>
    /^ordinal=([1-9]) phase=([A-Z_]+) local_status=(0|[1-9][0-9]{0,9}) qpc=(0|[1-9][0-9]{0,19})$/.exec(x));
  if(rows.length!==9 || rows.some((x,i)=>!x || +x[1]!==i+1 || x[2]!==phases[i] || x[3]!=="0"))
    return hold("INCOMPLETE_JOURNAL");
  const q=rows.map(x=>tick(x[4]));
  const raw=diagnostics.filter(x=>x.startsWith("qpc_callback="));
  const m=raw.length===1 && /^qpc_callback=([0-9]{1,20}) qpc_stop_begin=([0-9]{1,20}) qpc_stop_end=([0-9]{1,20}) qpc_return=([0-9]{1,20}) (?:return_after_stop_ack|return_later_than_stop_ack_by_gt1)=[01]$/.exec(raw[0]);
  if(!m)return hold("MISSING_SUMMARY");
  const [cb,b,e,r]=m.slice(1).map(tick);
  if([...q,cb,b,e,r].some(x=>x>0x7fffffffffffffffn)) return hold("QPC_OUT_OF_RANGE");
  if(q.some((t,i)=>i>0 && t<q[i-1]) ||
     !(q[1]<=cb && cb<=q[2] && q[5]<=b && b<=e && e<=q[7] && r<=q[6] &&
       q[4]+1n<q[5] && b+1n<r))
    return hold("TIMELINE_DISAGREES");
  const journalGap=e-q[6], summaryGap=e-r;
  if(journalGap<=1n || summaryGap<=1n) return hold("ORDER_NOT_ESTABLISHED");
  return {status:"RETURN_OBSERVED_DURING_STOP_CALL",journal_gap:journalGap.toString(),
    summary_gap:summaryGap.toString(),qualified:false};
}
module.exports={classifyRtOrder};
