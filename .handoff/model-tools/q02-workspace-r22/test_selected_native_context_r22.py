"""Original Windows ordinary fixture: caller supplies a legal preselected open."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic_ns
import json,sys

sys.path[:0]=[str(Path(__file__).resolve().parent),sys.argv[1]]
from distillflow.state import State,Session,FixtureAuthority
from distillflow.lifecycle import Lifecycle
from distillflow.meter import Meter
from held_acl_r20 import sample_held_windows_object
from personal_read_r19 import NativeRead, Plan, digest
from selected_native_context_r22 import Selection,run_selected_once,observe_selected,fixture_project_scope,take_selected_bytes

def verify(value,case):
    if not value:
        raise AssertionError(case)

def main():
    with TemporaryDirectory(prefix="context22_") as tmp:
        root=Path(tmp)
        p=root/"selected-snippet.txt"
        wrong=root/"different-object.txt"
        raw=bytes(range(256))*16
        p.write_bytes(raw); wrong.write_bytes(raw)
        source=NativeRead(p)
        pin=sample_held_windows_object(source.h)
        sid=Session("fixture","project")
        sel=Selection(fixture_project_scope(sid),
            Plan("a"*32,pin.object_id,3072,8192,9728,monotonic_ns()+9_000_000_000),pin)
        done,returned_bytes=take_selected_bytes(root,sel,source)
        verify(done["status"]=="SELECTED_CONTEXT_DRAFT_ONLY" and not source.h and
               done["returned"]==1024 and done["bytes_sha256"]==digest(raw[3072:]) and returned_bytes==raw[3072:],
               "actual caller-selected named source")
        duplicate=NativeRead(p)
        verify(run_selected_once(root,sel,duplicate)["status"]=="HOLD_EXISTS_OR_INACCESSIBLE" and
               not duplicate.spent and not duplicate.h,"same attempt not reread")
        misbound=NativeRead(wrong)
        bad=replace(sel,plan=replace(sel.plan,nonce="b"*32))
        held,withheld=take_selected_bytes(root,bad,misbound)
        verify(held["status"]=="HOLD_RECONCILE_ONLY" and withheld is None and
               not misbound.spent and not (root/bad.plan.nonce/"terminal.json").exists(),
               "wrong retained object refused before read")
        a=FixtureAuthority();a.set_grant(sid,read=True,write=True)
        state=State(root/"observations.sqlite",a,create=True)
        try:
            state.create_project(sid)
            lc=Lifecycle(state)
            lc.configure(sid,global_limit=20,account_limits={"acct":20},project_limits={"project":20},
                      task_limit=20,attempt_limit=10,verification_reserve=1,max_active=1,max_attempts=1,max_seconds=10)
            meter=Meter(lc)
            args=dict(account="acct",workspace=root,selected=sel,expected_returned=1024,
                      expected_digest=digest(raw[3072:]))
            verify(observe_selected(meter,sid,**(args|{"expected_digest":"0"*64}))["meter_called"] is False,
                   "wrong digest not observed")
            verify(observe_selected(meter,Session("fixture","wrong-project"),**args)==
                   {"status":"HOLD_DIFFERENT_PROJECT_SCOPE","meter_called":False},"different project not observed")
            verify(observe_selected(meter,sid,**args)["status"]=="recorded_not_settlement","bounded read observed only")
            row=list(lc._load()["observations"].values())
            verify(len(row)==1 and row[0]["body"]["returned_bytes"]==1024 and
                   row[0]["body"]["coverage_elsewhere"]=="UNKNOWN" and meter.interval(sid,"2026-12")["upper"]==0,
                   "logical observations never settlement")
        finally:
            state.close()
        verify(p.read_bytes()==raw,"original contents changed")
    print(json.dumps({"status":"PASS","runtime":"WINDOWS","scope":"ORDINARY_FIXTURE",
          "passed":["explicit_non_marker_owned_open_returns_exact_bytes","duplicate_attempt_no_source_read",
          "wrong_held_object_no_read","wrong_digest_no_observation","wrong_project_no_observation","W06_observation_link",
          "unknown_elsewhere_zero_settlement","underlying_source_unchanged"],"accepted":False,
          "production":False,"formal_adoption":False},sort_keys=True))

if __name__=="__main__":
    main()
