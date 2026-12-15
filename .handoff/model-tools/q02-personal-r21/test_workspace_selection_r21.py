"""Run with the fixed W06 checkout and the R19 candidate as path inputs."""
from dataclasses import replace
from unittest.mock import patch
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic_ns

sys.path[:0] = [str(Path(__file__).resolve().parent), sys.argv[1], sys.argv[2]]
from distillflow.lifecycle import Lifecycle
from distillflow.meter import Meter
from distillflow.state import State, Session, FixtureAuthority
from personal_read_r19 import MARKER, NativeRead, Plan, REQUEST_LIMIT, RECORD_LIMIT, digest, run_isolated
from held_acl_r20 import sample_held_windows_object
from workspace_selection_r21 import OWNED, Selection, run_selected


def must(cond, label):
    if not cond:
        raise AssertionError(label)

def main():
    with TemporaryDirectory(prefix="q02m20_") as root:
        root=Path(root)
        data=bytes(range(256))*16
        (root/MARKER).write_bytes(data)
        with NativeRead(root/MARKER) as source:
            target=source.identity()
            acl=sample_held_windows_object(source.h)
        plan=Plan("a"*32,target,3072,REQUEST_LIMIT,REQUEST_LIMIT+2*RECORD_LIMIT,monotonic_ns()+8_000_000_000)
        s=Session("fixture-observer","fixture-project")
        a=FixtureAuthority()
        a.set_grant(s, read=True, write=True)
        st=State(root/"meter.sqlite",a,create=True)
        try:
            st.create_project(s)
            core=Lifecycle(st)
            core.configure(s,global_limit=20,account_limits={"fixture":20},
                           project_limits={"fixture-project":20},task_limit=20,
                           attempt_limit=10,verification_reserve=1,max_active=1,max_attempts=1,max_seconds=10)
            m=Meter(core)
            row=Selection(OWNED,MARKER,3072,8192)
            args=dict(workspace=root,plan=plan,pin=acl,meter=m,session=s,account="fixture",
                      expected_returned=1024,expected_digest=digest(data[3072:]))
            with patch("workspace_selection_r21.run_held",side_effect=AssertionError("must not open source")):
                for proposals in ((),(row,row),(replace(row,resource="unselected.bin"),),
                                  (replace(row,channel="sqlite"),),(replace(row,offset=True),)):
                    must(run_selected(proposals=proposals,**args)["status"]=="HOLD_UNCOVERED_SELECTION","scope")
                must(run_selected(proposals=(replace(row,offset=3071),),**args)["status"]==
                     "HOLD_SELECTION_OR_EXPECTATION","plan binding")
            must(not (root/plan.nonce).exists(),"no effect for rejected proposals")
            good=run_selected(proposals=(row,),**args)
            must(good["status"]=="recorded_not_settlement" and good["coverage_elsewhere"]=="UNKNOWN"
                 and good["meter_called"],"native read to meter")
            must(run_selected(proposals=(row,),**args)["status"]=="HOLD_EXISTS_OR_INACCESSIBLE","no replay")
            wrong=replace(plan,nonce="b"*32,until_ns=monotonic_ns()+8_000_000_000)
            bad=run_selected(proposals=(row,),**(args|{"plan":wrong,"expected_digest":"0"*64}))
            must(bad["status"]=="HOLD_UNVERIFIED_TERMINAL" and not bad["meter_called"],"mismatch no attribution")
            obs=list(core._load()["observations"].values())
            must(len(obs)==1 and obs[0]["body"]["returned_bytes"]==1024 and
                 obs[0]["body"]["coverage_elsewhere"]=="UNKNOWN" and m.interval(s,"2026-12")["upper"]==0,
                 "logical bytes only, no settlement")
        finally:
            st.close()
    print(json.dumps({"status":"PASS","host":"WINDOWS_RUNTIME","fixture":"ORDINARY_SYNTHETIC",
         "passed":["unsupported_selection_no_effect","plan_intent_binding","single_native_selected_short_read",
                   "existing_attempt_no_read","expected_digest_mismatch_no_observation",
                   "scoped_logical_observation_not_settlement"],
         "prd_coverage_complete":False,"production":False,"contract_adopted":False,"accepted":False},sort_keys=True))

if __name__ == "__main__":
    main()
