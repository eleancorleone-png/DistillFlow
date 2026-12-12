"use strict";
/*
 * Q04 NC05 F1b-H1. Closed, in-memory, synthetic handoff contract, not a
 * native verifier, not a trusted parser, never a grant. No external input.
 * Adds transfer and terminal obligations to T1; does not replace its cuts.
 * Run: node handoff.cjs. 79=HOLD even if self-test passes, 64=self-test error.
 * Missing: authenticated lifecycle custodian + sealed handoff, observer
 * independence, kernel evidence, 15s watchdog/reap proof. F1 cannot emit this.
 * Object labels model provenance, not handle values. Same-object comparison
 * requires two independently bound, still-valid handles in ONE handle table.
 * IsProcessInJob can include ancestors: membership alone is insufficient.
 * Exact inner Job must be bound at creation, with trusted assignment and
 * no subsequent nesting/assignment; no alias, PID, title or outer Job fallback.
 * All time fields are synthetic relative integer milliseconds.
 */
const JOB = "fresh-inner-A", BIND = "boot-A/task-A/attempt-A/root-A/F1b-A";
const OBS = "observer-A", CUST = "custodian-A", EXEC = "executor-A";
const LIMIT = "ACTIVE_PROCESS|KILL_ON_JOB_CLOSE";
const Q = 0x0004, ASSIGN = 0x0001, CHILD = 0x100000 | 0x1000;
const CHILDREN = [1,2,3].map(i => [100+i,200+i,300+i,400+i,EXEC,"image-A","held-"+i]);
// PID, birth, TokenId, ModifiedId, synthetic SID, image pin, held reference.
const same = (a,b) => Array.isArray(b) ?
    Array.isArray(a) && a.length===b.length && b.every((v,i) =>
      Object.hasOwn(a,i) && same(a[i],v)) : Object.is(a,b);
function check(trace) {
  if (!Array.isArray(trace)) return "shape";
  let i=0, prev=-1;
  function event(role, kind, payload, lo, hi) {
    const r=trace[i++];
    if (!Array.isArray(r) || r.length!==6 || !Number.isSafeInteger(r[0]) ||
        r[0]<=prev || r[0]<lo || r[0]>=hi ||
        !same(r.slice(1),[BIND,JOB,role,kind,payload])) return false;
    prev=r[0]; return true;
  }
  // Reserve 10s of the 15s wall budget for independent cleanup; stricter
  // than just waiting for kill-on-close while other parties hold references.
  const pre=(r,k,p)=>event(r,k,p,0,5000);
  if (!pre(CUST,"precreate",["fresh","pinned-dacl",3,LIMIT,0,0]) ||
      !pre(CUST,"watchdog",["owned-only",5000,15000,"no-retry"]) ||
      !pre(CUST,"handoff",[OBS,Q,EXEC,ASSIGN,"noninheritable","no-leaf-grant"]) ||
      !pre(OBS,"verify",["independent-source","same-kernel-object",Q,3,LIMIT]))
    return "handoff";
  for (const m of CHILDREN) {
    if (!pre(CUST,"bind",[m,"creation-bound","no-nesting",CHILD]) ||
        !pre(OBS,"live",[m,CHILD,"same-process-object","live","exact-job-member"]))
      return "binding";
  }
  if (!pre(CUST,"seal",["admission-closed","assignment-handle-released"]) ||
      !pre(OBS,"cut",[3,3,0,3,LIMIT])) return "seal";
  const timed = trace[i]?.[4]==="owned-stop";
  if (timed && !event(CUST,"owned-stop",[70,"cutoff"],5000,5001))
    return "stop";
  const terminal=(r,k,p)=>event(r,k,p,timed?5001:0,timed?15000:5000);
  for (const m of CHILDREN) {
    if (!terminal(OBS,"exit",[m,"held-process-signaled",timed?70:41]))
      return "exit";
  }
  // Capture exits before process reference release; account before releasing
  // Job references. TotalTerminatedProcesses counts limit violations only.
  if (!terminal(CUST,"release",["exit-records-sealed","all-process-refs-gone"]) ||
      !terminal(OBS,"final",[3,0,0,3,LIMIT]) ||
      !terminal(CUST,"observer-release",["all-observer-job-refs-gone"]) ||
      !terminal(CUST,"last-close",["no-outstanding-grants"]) ||
      trace.length!==i) return "cleanup";
  return timed ? "synthetic_cleanup_only" : "synthetic_normal_only";
}
function fixture(timed) {
  const rows=[];
  let t=0;
  const add=(role,kind,data)=>rows.push([++t,BIND,JOB,role,kind,data]);
  add(CUST,"precreate",["fresh","pinned-dacl",3,"ACTIVE_PROCESS|KILL_ON_JOB_CLOSE",0,0]);
  add(CUST,"watchdog",["owned-only",5000,15000,"no-retry"]);
  add(CUST,"handoff",[OBS,4,EXEC,1,"noninheritable","no-leaf-grant"]);
  add(OBS,"verify",["independent-source","same-kernel-object",4,3,"ACTIVE_PROCESS|KILL_ON_JOB_CLOSE"]);
  for (let n=1;n<=3;n++) {
    const m=[100+n,200+n,300+n,400+n,"executor-A","image-A","held-"+n];
    add(CUST,"bind",[m,"creation-bound","no-nesting",1052672]);
    add(OBS,"live",[m,1052672,"same-process-object","live","exact-job-member"]);
  }
  add(CUST,"seal",["admission-closed","assignment-handle-released"]);
  add(OBS,"cut",[3,3,0,3,LIMIT]);
  if (timed) { t=4999; add(CUST,"owned-stop",[70,"cutoff"]); }
  else t=3000;
  for (const k of [4,6,8]) add(OBS,"exit",[rows[k][5][0],"held-process-signaled",timed?70:41]);
  add(CUST,"release",["exit-records-sealed","all-process-refs-gone"]);
  add(OBS,"final",[3,0,0,3,LIMIT]);
  add(CUST,"observer-release",["all-observer-job-refs-gone"]);
  add(CUST,"last-close",["no-outstanding-grants"]);
  return JSON.parse(JSON.stringify(rows));
}
function run() {
  const tests=[];
  function expect(id,trace,reason) {
    if (check(trace)!==reason) throw Error(id);
    tests.push(id);
  }
  expect("normal",fixture(false),"synthetic_normal_only");
  expect("timed",fixture(true),"synthetic_cleanup_only");
  for (const [id,timed,row,path,value,reason] of [
    ["stale-job",0,0,[5,0],"preexisting","handoff"],
    ["breakaway",0,0,[5,3],LIMIT+"|BREAKAWAY_OK","handoff"],
    ["silent-breakaway",0,3,[5,4],LIMIT+"|SILENT_BREAKAWAY_OK","handoff"],
    ["no-budget",0,1,[5,2],16000,"handoff"],
    ["role-overlap",0,2,[5,0],EXEC,"handoff"],
    ["terminate-right",0,2,[5,1],12,"handoff"],
    ["dispatcher-extra",0,2,[5,3],5,"handoff"],
    ["inherit",0,2,[5,4],"inherit","handoff"],
    ["leaf-grant",0,2,[5,5],"granted","handoff"],
    ["numeric-handle",0,3,[5,1],"equal-number","handoff"],
    ["outer-job",0,7,[2],"outer","binding"],
    ["cross-run",0,9,[1],"attempt-B","binding"],
    ["stale-birth",0,5,[5,0,1],99,"binding"],
    ["changed-token",0,7,[5,0,3],99,"binding"],
    ["swapped-sid",0,9,[5,0,4],OBS,"binding"],
    ["wrong-image",0,5,[5,0,5],"image-B","binding"],
    ["duplicate-child",0,7,[5,0],CHILDREN[0],"binding"],
    ["process-write",0,7,[5,1],CHILD|32,"binding"],
    ["nested",0,6,[5,2],"nested","binding"],
    ["any-job",0,9,[5,4],"any-job","binding"],
    ["assignment-open",0,10,[5,1],"retained","seal"],
    ["lost-reserve",0,11,[0],5000,"seal"],
    ["late-stop",1,12,[0],5001,"stop"],
    ["foreign-stop",1,12,[2],"foreign","stop"],
    ["job-signal",0,12,[5,1],"job-signaled","exit"],
    ["parent-exit",0,12,[5,2],79,"exit"],
    ["reopen",0,14,[5,0,6],"reopened","exit"],
    ["timeout-as-normal",1,14,[5,2],41,"exit"],
    ["retained",0,15,[5,1],"process-held","cleanup"],
    ["still-active",0,16,[5,1],1,"cleanup"],
    ["limit-hit",0,16,[5,2],1,"cleanup"],
    ["observer-leak",1,18,[5,0],"still-held","cleanup"],
    ["wall-expiry",1,19,[0],15000,"cleanup"],
    ["clock-regression",0,18,[0],3001,"cleanup"],
    ["bad-type",0,16,[5,1],false,"cleanup"]
  ]) {
    const x=fixture(timed), k=path.pop();
    path.reduce((v,key)=>v[key],x[row])[k]=value;
    expect(id,x,reason);
  }
  for (const t of [false,true]) {
    const x=fixture(t);
    for (let n=0;n<x.length;n++) {
      if (check(x.slice(0,n)).startsWith("synthetic_")) throw Error("prefix");
      tests.push((t?"T":"N")+"-prefix-"+n);
    }
    expect((t?"T":"N")+"-extra",x.concat([x.at(-1)]),"cleanup");
  }
  return {suite:"F1b-H1",positive_shapes:2,negative_cases:tests.length-2,passed:tests.length,
    case_ids:tests,scope:"in-memory synthetic only",native:"not_run",
    trusted_custodian_provider:"missing",formal_independence:"unverified",
    admission:false,qualified:false,activation:79};
}
if (typeof module!=="undefined") module.exports={run};
if (typeof require!=="undefined" && require.main===module) {
  try { console.log(JSON.stringify(run())); process.exitCode=79; }
  catch (e) { console.error(e.message); process.exitCode=64; }
}
