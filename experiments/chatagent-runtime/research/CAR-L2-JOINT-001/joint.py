#!/usr/bin/env python3
"""Standalone fixed-fixture glue. No real host, authority or signed evidence."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/"CAR-L2-OFFLINE-SLICES-001"
PINS={"csm/card.cjs":"9d62a667660c43ead85486d93c066a7aeaaf672351abb8f5a38f8c48a0df4083","track-a/intake.py":"393a4b636c40321f58b10eba0979e0f44b47f8bb0207e6cad62aea4234d2cf74","track-a/test_intake.py":"215409cbe7195e1353e9da4d9802be9f39fefb5225249b714a7c8c3957087688","recovery-r2/car_recovery_oracle.py":"40e947f62798c81e79269e6cdd2b94f64e7e4af620159b2b5eeceb961b7bf3df"}
CASES=[("exact","JOINT_SYNTHETIC_MATCH",1,1),("wrong-session","BLOCKED_START",0,0),
       ("changed-return","BLOCKED_START",0,0),("valid-android-splice","BLOCKED_A_PLAN",0,0),("changed-envelope","BLOCKED_START",0,0),
       ("wrong-terminal","HOLD_A_BINDING",1,0),("wrong-a-receipt","HOLD_A_BINDING",1,0),
       ("wrong-read-ref","HOLD_CSM_READ",1,0),("self-consistent-read-splice","HOLD_CSM_BINDING",1,0),("lost-readback","HOLD_UNKNOWN",1,0),
       ("read-revoked","HOLD_CSM_READ",1,0),("wrong-recovery-digest","HOLD_UNKNOWN",1,0),("pre-revoke","HOLD_STALE_AUTH",0,0),
       ("post-revoke","HOLD_EXECUTION_REVOKED",1,1),("unknown-then-exact","JOINT_SYNTHETIC_MATCH",1,1)]

def insist(ok, msg):
    if not ok:
        raise AssertionError(msg)

def canon(o):
    return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode("ascii")

def digest(b):
    return hashlib.sha256(b).hexdigest()

def load(name, rel):
    spec=importlib.util.spec_from_file_location(name, BASE/rel)
    m=importlib.util.module_from_spec(spec)
    sys.modules[name]=m
    spec.loader.exec_module(m)
    return m

def card(case, phase, pin):
    p=subprocess.run(["node",str(ROOT/"card_bridge.cjs")], input=canon(dict(case=case,phase=phase,pin=pin)),capture_output=True,check=True,timeout=8)
    insist(not p.stderr,"unexpected CSM output")
    q=json.loads(p.stdout)
    insist(q["offline_fixture"] and q["live_effects"]==0 and q["l2_qualification"]=="not_run","scope")
    return q

def run(parent, case, intake, fixtures, rec, envelope):
    pin=canon(envelope).decode("ascii")
    joint=digest(pin.encode())
    outcome=dict(id=case,join_sha256=joint,retry_count=0,effect_count=0,closures=0,
                 production_authorized=False,formal_acceptance=False)
    decision=card(case,"start",pin)
    if decision["status"]!="READY":
        insist(decision["status"]=="BLOCKED","unexpected start outcome")
        return dict(outcome,status="BLOCKED_START",start_reason=decision["reason"],endpoint_intent_count=0)
    insist(decision["return_ref"]==envelope["csm"]["return_ref"] and
           decision["input_manifest"][0]["sha256"]==joint,"CSM envelope unbound")
    # Before effects verify the exact planned A projection from offline specimens.
    # This is a negative plan/correlation gate, not observed tool or terminal evidence.
    planned_surface="android" if case=="valid-android-splice" else "web"
    planned=fixtures.witness(planned_surface)
    planned_out=intake.assess(planned_surface,canon(planned))
    insist(planned_out["status"]=="SYNTHETIC_MATCH","control specimen invalid")
    if (planned["events"][0]["binding"]!=envelope["a"]["binding"] or
        planned_out["receipt_sha256"]!=envelope["a"]["receipt_sha256"]):
        return dict(outcome,status="BLOCKED_A_PLAN",endpoint_intent_count=0)
    child=parent/"exact"   # fixture-approved child selector
    child.mkdir()
    rec.setup(child)
    if case=="pre-revoke":
        rec.change(child,"revoke")
    code=rec.cli(child,"effect",accepted=78 if case=="pre-revoke" else rec.LOSS_EXIT)
    if case in ("post-revoke","read-revoked"):
        rec.change(child,"revoke" if case=="post-revoke" else "read_denied")
    # Three selector probes are negative fixture witnesses, never endpoint retries.
    for k in ("same_key","new_key","new_runner"):
        rec.cli(child,"probe",k)
    check_read=None if code==78 else card(case,"recover",pin)
    if code==78:
        status="HOLD_STALE_AUTH"
    elif check_read["status"]!="READBACK_ONLY":
        status="HOLD_CSM_READ"
    elif (check_read.get("attempt_ref"),check_read.get("receipt_ref")) != (
            envelope["csm"]["read_attempt_ref"],envelope["csm"]["read_receipt_ref"]):
        status="HOLD_CSM_BINDING"
    else:
        x=fixtures.witness("web")
        # A fixtures are constructed test input, not observation from a real Chat.
        if case=="wrong-terminal":
            x["events"][-1]["binding"]["session_id"]="fixture-other"
        if case=="wrong-a-receipt":
            x["readback"]["rows"][0]["receipt_sha256"]="0"*64
        v=intake.assess("web",canon(x))
        if (v["status"]!="SYNTHETIC_MATCH" or
            v.get("receipt_sha256")!=envelope["a"]["receipt_sha256"] or
            x["events"][-1]["binding"]!=envelope["a"]["binding"]):
            status="HOLD_A_BINDING"
        else:
            variant="unavailable" if case=="lost-readback" else "exact"
            if case=="wrong-recovery-digest":
                # Trusted test harness deliberately corrupts digest after commit.
                with rec.db(child,"target") as q:
                    q.execute("UPDATE receipts SET sha=?",("0"*64,))
            if case=="unknown-then-exact":
                miss=rec.cli(child,"recover","unavailable")
                insist(miss["state"]=="HOLD_UNKNOWN" and rec.cli(child,"observe")["closures"]==0,"premature close")
            opened=rec.cli(child,"recover",variant)
            if opened["state"]!="CLOSED_ORIGINAL":
                insist(opened["state"]=="HOLD_UNKNOWN","unexpected recovery")
                status="HOLD_UNKNOWN"
            else:
                # Read the RECONCILED digest from CAR's authority, not from the
                # expected fixture or a caller report. Recovery did the original-source read.
                with rec.db(child,"authority",readonly=True) as q:
                    settled=q.execute("SELECT id,receipt_sha FROM closures").fetchall()
                insist(settled==[(envelope["recovery"]["binding"]["attempt"],envelope["recovery"]["receipt_sha256"])],"closure binding")
                outcome["joined_receipt_sha256"]=digest(canon(dict(join_sha256=joint,
                    a_receipt_sha256=v["receipt_sha256"], original_receipt_sha256=settled[0][1],
                    return_ref=decision["return_ref"])))
                status="HOLD_EXECUTION_REVOKED" if case=="post-revoke" else "JOINT_SYNTHETIC_MATCH"
    counts=rec.cli(child,"observe")
    insist(counts["endpoint_intent"]==1 and counts["attempt_count"]==1 and counts["retry_count"]==0,"unexpected effect path")
    insist(counts["dispatch_blocked"]==3,"probe accounting")
    return dict(outcome,status=status,effect_count=counts["effect_count"],retry_count=counts["retry_count"],
                closures=counts["closures"],endpoint_intent_count=counts["endpoint_intent"],
                blocked_probe_count=counts["dispatch_blocked"],effect_child_exit=code,recovery_state=counts["state"])

def main():
    insist(len(sys.argv)==1,"fixed fixtures accept no arguments")
    for path,pin in PINS.items():
        insist(digest((BASE/path).read_bytes())==pin,"pinned source changed: "+path)
    intake=load("intake","track-a/intake.py")
    fixtures=load("test_intake","track-a/test_intake.py")
    rec=load("car_recovery_oracle","recovery-r2/car_recovery_oracle.py")
    x=fixtures.witness("web")
    # Frozen explicit projection, not equal IDs or natural titles. A and Linux
    # receipts have different native schema/hash. One join wraps both digests.
    envelope=dict(schema="car_offline_joint_envelope_v1",
        csm=dict(task="syn-joint-task",effect_slot="syn-joint-counter",session="00000000-0000-4000-8000-000000000001",return_ref="syn-original-return",
                 read_attempt_ref="syn-original-attempt",read_receipt_ref="syn-original-receipt"),
        a=dict(binding=x["events"][0]["binding"],receipt_sha256=x["readback"]["rows"][0]["receipt_sha256"]),
        recovery=dict(binding=rec.PIN,receipt_sha256=rec.sha(rec.canonical(rec.EXPECTED))))
    out=[]
    for case,status,effects,closures in CASES:
        with tempfile.TemporaryDirectory(prefix="car-recovery-001-r2-") as tmp:
            path=Path(tmp)
            (path/"fixture.marker").write_text(rec.BASELINE,encoding="ascii")
            r=run(path,case,intake,fixtures,rec,envelope)
        insist((r["status"],r["effect_count"],r["retry_count"],r["closures"])==(status,effects,0,closures),(case,r))
        out.append(r)
    insist(out[0]["joined_receipt_sha256"]==out[-1]["joined_receipt_sha256"],"exact same logical receipt")
    print(json.dumps(dict(scope="synthetic_components_join_only",formal_l2="not_run",formal_acceptance=False,phase_transition=False,
        tests=len(out),passed=len(out),envelope=envelope,cases=out),sort_keys=True,indent=2))
if __name__=="__main__":
    main()
