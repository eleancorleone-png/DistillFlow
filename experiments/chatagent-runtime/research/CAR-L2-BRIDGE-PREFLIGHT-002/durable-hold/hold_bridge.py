#!/usr/bin/env python3
"""Offline durable A/CSM-to-recovery HOLD bridge, no production authority."""
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
BASELINE = "cc6c5dc174b4c46cb5b789f0d07483c263c48c08"
JOIN_SHA = "37707e831dcfeb5d1da64bc7ebbcd0423f76e4ed47dd0479793b38df23e065e4"
REC_SHA = "40e947f62798c81e79269e6cdd2b94f64e7e4af620159b2b5eeceb961b7bf3df"
HOLD_EXIT = 79
REC_PATH = ROOT/"car_recovery_oracle.py"
if hashlib.sha256(REC_PATH.read_bytes()).hexdigest() != REC_SHA:
    raise RuntimeError("recovery dependency changed")
_spec = importlib.util.spec_from_file_location("car_recovery_oracle", REC_PATH)
rec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rec)

def pin():
    rec.must(rec.sha((ROOT/"car_recovery_oracle.py").read_bytes()) == REC_SHA,
             "recovery dependency changed")
    envelope = json.loads((ROOT/"envelope.json").read_bytes())
    rec.must(rec.sha(rec.canonical(envelope)) == JOIN_SHA, "joint envelope changed")
    rec.must(envelope["recovery"] == dict(binding=rec.PIN,
             receipt_sha256=rec.sha(rec.canonical(rec.EXPECTED))), "invalid recovery projection")
    return envelope

def exact_gates(envelope, epoch):
    c = envelope["csm"]
    return dict(join_sha=JOIN_SHA, status="READBACK_ONLY", epoch=epoch,
                attempt_ref=c["read_attempt_ref"], receipt_ref=c["read_receipt_ref"],
                return_ref=c["return_ref"], a=copy.deepcopy(envelope["a"]))

def install_gates(base, envelope, variant):
    # Trusted test harness only, not a recipient-provided authorization interface.
    with rec.db(base, "control") as c:
        c.execute("BEGIN IMMEDIATE")
        epoch = rec.current(c)[0]
        g = exact_gates(envelope, epoch)
        if variant == "wrong-terminal":
            g["a"]["binding"]["session_id"] = "foreign-session"
        elif variant == "wrong-a-receipt":
            g["a"]["receipt_sha256"] = "0" * 64
        elif variant == "wrong-read-ref":
            g.update(status="BLOCKED", receipt_ref="foreign-ref")
        elif variant == "self-consistent-read-splice":
            g.update(attempt_ref="foreign-attempt", receipt_ref="foreign-receipt")
        elif variant == "stale-read-grant":
            g["epoch"] -= 1
        elif variant == "wrong-envelope":
            g["join_sha"] = "0" * 64
        elif variant not in ("exact", "read-revoked", "execution-revoked"):
            raise ValueError("unknown fixture selector")
        c.execute("CREATE TABLE IF NOT EXISTS join_gates(slot INTEGER PRIMARY KEY, body BLOB NOT NULL)")
        c.execute("INSERT OR REPLACE INTO join_gates VALUES (1,?)", (rec.canonical(g),))

def classify(g, want, may_read):
    if not may_read or g.get("status") != "READBACK_ONLY" or g.get("epoch") != want["epoch"]:
        return "HOLD_CSM_READ"
    if any(g.get(k) != want[k] for k in ("join_sha","attempt_ref","receipt_ref","return_ref")):
        return "HOLD_CSM_BINDING"
    if g.get("a") != want["a"]:
        return "HOLD_A_BINDING"
    return None

def resume(base, envelope):
    # Read permissions and fixture binding stay stable until settlement commits.
    with rec.db(base, "control") as c:
        c.execute("BEGIN IMMEDIATE")
        epoch, runner, execute, may_read, dev, inode = rec.current(c)
        gate_row = c.execute("SELECT body FROM join_gates WHERE slot=1").fetchone()
        gates = json.loads(gate_row[0]) if gate_row else {}
        with rec.db(base, "authority") as a:
            a.execute("BEGIN IMMEDIATE")
            row = a.execute("SELECT body,phase FROM attempts WHERE id=?", (rec.ATTEMPT,)).fetchone()
            pinned = a.execute("SELECT join_sha FROM join_original WHERE attempt=?", (rec.ATTEMPT,)).fetchone()
            rec.must(row and row[0] == rec.canonical(rec.PIN) and pinned == (JOIN_SHA,),
                     "wrong original authority")
            phase = row[1]
            if phase not in rec.ARMED:
                return dict(state=phase, result="NO_NEW_READ", promotion=False)
            reason = classify(gates, exact_gates(envelope, epoch), may_read)
            if reason is None:
                result, got = rec.observation(base, "exact", (dev, inode))
                if result == "EXACT" and got == envelope["recovery"]["receipt_sha256"]:
                    changed = a.execute("UPDATE attempts SET phase='CLOSED_ORIGINAL', receipt_sha=? WHERE id=? AND phase IN ('ARMED','HOLD_UNKNOWN')", (got, rec.ATTEMPT))
                    rec.must(changed.rowcount == 1, "closure CAS failed")
                    a.execute("INSERT INTO closures VALUES (?,?)", (rec.ATTEMPT, got))
                    return dict(state="CLOSED_ORIGINAL", result="EXACT", promotion=False)
                reason = "SOURCE_UNRESOLVED" if result == "EXACT" else result
            a.execute("INSERT OR IGNORE INTO recovery_notes VALUES (?,?)", (rec.ATTEMPT, reason))
            a.execute("UPDATE attempts SET phase='HOLD_UNKNOWN' WHERE id=? AND phase='ARMED'", (rec.ATTEMPT,))
            return dict(state="HOLD_UNKNOWN", result=reason, promotion=False)

def view(base):
    # Observer reads authority+audit only. It never opens the destination.
    with rec.db(base, "authority", readonly=True) as a:
        phase, receipt = a.execute("SELECT phase,receipt_sha FROM attempts WHERE id=?", (rec.ATTEMPT,)).fetchone()
        reasons = [r for r, in a.execute("SELECT reason FROM recovery_notes WHERE attempt=? ORDER BY reason", (rec.ATTEMPT,))]
        closures = a.execute("SELECT count(*) FROM closures").fetchone()[0]
        attempts = a.execute("SELECT count(*) FROM attempts").fetchone()[0]
    with rec.db(base, "calls", readonly=True) as q:
        counters = dict(q.execute("SELECT kind,count(*) FROM events GROUP BY kind"))
    endpoint = counters.get("endpoint_intent", 0)
    return dict(phase=phase, reason_history=reasons, receipt_sha256=receipt,
                closure_count=closures, attempt_count=attempts,
                endpoint_intents=endpoint, retry_count=max(endpoint-1, 0),
                effect_count=counters.get("effect_committed", 0),
                recovery_source_open_intents=counters.get("read_open_intent", 0),
                blocked_selector_count=counters.get("dispatch_blocked", 0))

def worker(base, op, halt=False):
    p = subprocess.run([sys.executable, "-IB", __file__, "_worker", str(base), op],
                       capture_output=True, timeout=10, check=False)
    rec.must(p.returncode == (HOLD_EXIT if halt else 0) and not p.stderr, (op,p.returncode,p.stderr))
    if halt:
        rec.must(not p.stdout, "HOLD cut leaked an acknowledgment")
        return
    return json.loads(p.stdout)

CASES = (
    ("wrong-terminal","HOLD_A_BINDING",True),
    ("wrong-a-receipt","HOLD_A_BINDING",False),
    ("wrong-read-ref","HOLD_CSM_READ",True),
    ("self-consistent-read-splice","HOLD_CSM_BINDING",False),
    ("read-revoked","HOLD_CSM_READ",False),
    ("stale-read-grant","HOLD_CSM_READ",True),
    ("wrong-envelope","HOLD_CSM_BINDING",False),
    ("execution-revoked","EXACT",True),
    ("exact","EXACT",True),
)

def run(envelope, variant, expected, resolve):
    with tempfile.TemporaryDirectory(prefix="car-recovery-001-r2-") as tmp:
        parent=Path(tmp)
        (parent/"fixture.marker").write_text(rec.BASELINE, encoding="ascii")
        base=parent/"exact"
        base.mkdir()
        rec.setup(base)
        with rec.db(base, "authority") as a:
            a.execute("CREATE TABLE join_original(attempt TEXT PRIMARY KEY, join_sha TEXT NOT NULL)")
            a.execute("INSERT INTO join_original VALUES (?,?)", (rec.ATTEMPT, JOIN_SHA))
        # Effect ACK and (for a mismatch) the first HOLD ACK are both intentionally lost.
        code = rec.cli(base,"effect",accepted=rec.LOSS_EXIT)
        if variant in ("read-revoked","execution-revoked"):
            rec.change(base,"read_denied" if variant=="read-revoked" else "revoke")
        install_gates(base,envelope,variant)
        if expected != "EXACT":
            worker(base,"hold_cut",True)
            blocked = worker(base,"view")
            rec.must((blocked["phase"],blocked["reason_history"],blocked["closure_count"],
                      blocked["recovery_source_open_intents"],blocked["receipt_sha256"]) ==
                     ("HOLD_UNKNOWN",[expected],0,0,None), blocked)
            cold = worker(base,"resume")
            rec.must(cold == dict(state="HOLD_UNKNOWN",result=expected,promotion=False), cold)
            if resolve:
                install_gates(base,envelope,"exact")
        else:
            blocked = None
        for selector in ("same_key","new_key","new_runner"):
            rec.cli(base,"probe",selector)
        final = worker(base,"resume")
        snapshot = worker(base,"view")
        rec.must((snapshot["effect_count"],snapshot["endpoint_intents"],
                  snapshot["retry_count"],snapshot["attempt_count"],snapshot["blocked_selector_count"]) ==
                 (1,1,0,1,3), snapshot)
        rec.must(not final["promotion"], final)
        if resolve:
            rec.must(final == dict(state="CLOSED_ORIGINAL",result="EXACT",promotion=False), final)
            rec.must((snapshot["closure_count"],snapshot["recovery_source_open_intents"],
                      snapshot["receipt_sha256"]) == (1,1,envelope["recovery"]["receipt_sha256"]), snapshot)
            rec.must(snapshot["reason_history"] == ([] if expected=="EXACT" else [expected]), snapshot)
            if variant == "execution-revoked":
                with rec.db(base,"control",readonly=True) as c:
                    rec.must(rec.current(c)[:4] == (8,11,0,1),"unexpected execution permission")
            again=worker(base,"resume")
            rec.must(again["result"]=="NO_NEW_READ" and snapshot==worker(base,"view"), again)
        else:
            rec.must(final == dict(state="HOLD_UNKNOWN",result=expected,promotion=False), final)
            rec.must((snapshot["phase"],snapshot["reason_history"],snapshot["closure_count"],
                      snapshot["recovery_source_open_intents"],snapshot["receipt_sha256"]) ==
                     ("HOLD_UNKNOWN",[expected],0,0,None), snapshot)
        return dict(case=variant, initial_effect_exit=code, cold_hold=blocked,
                    final_state=snapshot, result=final["result"], promotion=False)

def main():
    envelope = pin()
    if len(sys.argv) == 4 and sys.argv[1] == "_worker":
        base = Path(sys.argv[2]).resolve()
        rec.must(base.name == "exact" and base.parent.name.startswith("car-recovery-001-r2-")
                 and base.parent.parent == Path(tempfile.gettempdir()).resolve()
                 and (base.parent/"fixture.marker").read_text(encoding="ascii") == rec.BASELINE,
                 "out-of-scope worker fixture")
        op = sys.argv[3]
        if op == "view":
            outcome = view(base)
        elif op in ("resume","hold_cut"):
            outcome = resume(base,envelope)
            if op == "hold_cut":
                rec.must(outcome["state"] == "HOLD_UNKNOWN", outcome)
                os._exit(HOLD_EXIT)
        else:
            raise ValueError("not a recovery worker operation")
        print(json.dumps(outcome)); return
    rec.must(len(sys.argv)==1,"fixed fixtures accept no external input")
    out = [run(envelope,*c) for c in CASES]
    print(json.dumps(dict(schema="car_joint_durable_upstream_hold_v1",baseline=BASELINE,
        join_sha256=JOIN_SHA, tests=len(out),passed=len(out),cases=out,
        formal_acceptance=False,phase_transition=False,promotion=False),sort_keys=True,indent=2))

if __name__ == "__main__":
    main()

