"use strict";
const {classifyQ03: f} = require("./classify-q03.cjs");
const cases=[];
const row=(lane="RT")=>({lane,generation:"synth-1",expectedMode:lane==="RT"?0x100:1,
  originalHeldSealed:true,naturalDrain:true,maxPossibleLoss:100,
  begin:{status:0,generation:"synth-1",mode:lane==="RT"?0x100:1,LogBuffersLost:0,RealTimeBuffersLost:0},
  stop:{status:0,generation:"synth-1",mode:lane==="RT"?0x100:1,LogBuffersLost:0,RealTimeBuffersLost:0}});
const t=(name,lane,edit,expected,delta=null)=>{
  const x=row(lane);edit(x);const o=f(x);
  if ((o.reason??o.state)!==expected || o.delta!==delta || o.automaticStopRetry!==false || (o.state!=="HOLD" && (o.scope!=="SNAPSHOT_PAIR_ONLY" || o.qualification!==false)))
    throw Error(name+" "+JSON.stringify(o));
  cases.push(name);
};
t("rt-zero", "RT", x=>{}, "ZERO_DELTA", 0);
t("file-window-positive","FILE",x=>{x.begin.LogBuffersLost=4;x.stop.LogBuffersLost=6},"POSITIVE_DELTA",2);
t("rt-window-positive","RT",x=>{x.stop.RealTimeBuffersLost=3},"POSITIVE_DELTA",3);
t("wrong-counter","RT",x=>{x.stop.LogBuffersLost=7},"ZERO_DELTA",0);
t("events-not-buffers","FILE",x=>{x.stop.EventsLost=7},"ZERO_DELTA",0);
t("unset-vs-zero","FILE",x=>{delete x.stop.LogBuffersLost},"REQUIRED_COUNTER_ABSENT_OR_INVALID");
t("wrong-mode","RT",x=>{x.stop.mode=0x400100},"EXACT_MODE_MISMATCH");
t("explicit-mode-pinned","RT",x=>{x.expectedMode=x.begin.mode=x.stop.mode=0x400100},"ZERO_DELTA",0);
t("different-generation","RT",x=>{x.stop.generation="other"},"GENERATION_OR_BASELINE_UNVERIFIED");
t("before-missing","FILE",x=>{x.begin=null},"GENERATION_OR_BASELINE_UNVERIFIED");
t("stopped-but-incomplete","RT",x=>{x.stop.status=234;x.stop.RealTimeBuffersLost=4},"STOP_STATS_INCOMPLETE");
t("stop-status-unknown","RT",x=>{x.stop.status=4201},"STOP_NOT_CONFIRMED");
t("counter-regression","RT",x=>{x.begin.RealTimeBuffersLost=0xffffffff},"COUNTER_REGRESSED_NO_WRAP_INFERENCE");
t("uint32-overflow","RT",x=>{x.stop.RealTimeBuffersLost=0x100000000},"REQUIRED_COUNTER_ABSENT_OR_INVALID");
t("file-hold-missing","FILE",x=>{x.originalHeldSealed=false},"ORIGINAL_FILE_NOT_CONFIRMED");
t("rt-drain-missing","RT",x=>{x.naturalDrain=false},"RT_DRAIN_NOT_CONFIRMED");
t("stop-in-progress","RT",x=>{x.stop.status=2402},"STOP_IN_PROGRESS");
t("wrap-unbounded","FILE",x=>{delete x.maxPossibleLoss},"WRAP_OR_WINDOW_BOUND_UNVERIFIED");
t("impossible-delta","RT",x=>{x.stop.RealTimeBuffersLost=101},"WRAP_OR_WINDOW_BOUND_UNVERIFIED");
for (const generation of [true,17,"   "])
  t("invalid-generation-"+generation,"RT",x=>{x.generation=x.begin.generation=x.stop.generation=generation},"GENERATION_OR_BASELINE_UNVERIFIED");
for (const [lane,mode] of [["RT",1],["RT",0x900],["FILE",0x100],["FILE",0x101],["FILE",0]])
  t("lane-mode-"+lane+mode,lane,x=>{x.expectedMode=x.begin.mode=x.stop.mode=mode},"LANE_MODE_INCOMPATIBLE");
t("file-e3","FILE",x=>{x.expectedMode=x.begin.mode=x.stop.mode=0x20801},"ZERO_DELTA",0);
const d=row("RT");d.expectedMode=d.begin.mode=d.stop.mode=0x800100;
if(f(d).modeBoundary!=="DIAGNOSTIC_ONLY" || f(row("RT")).modeBoundary!=="FROZEN_LANE_MODE") throw Error("diagnostic mode");
cases.push("diagnostic-mode-not-frozen");
module.exports={cases};
