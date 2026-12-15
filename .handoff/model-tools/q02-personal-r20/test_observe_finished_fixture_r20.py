"""Run with the fixed W06 checkout and the R19 candidate as path inputs."""
from dataclasses import replace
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
from held_read_r20 import PROFILE as HELD_PROFILE, run_held
from observe_finished_fixture_r20 import observe_finished_fixture, observe_finished_held_fixture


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
            kwargs=dict(account="fixture",workspace=root,plan=plan,expected_returned=1024,
                        expected_digest=digest(data[3072:]))
            status=observe_finished_fixture(m,s,**kwargs)
            must(status=={"status":"HOLD_UNVERIFIED_TERMINAL","meter_called":False}, "missing receipt")
            must(run_isolated(root,plan)["status"]=="HELD_CANDIDATE_TERMINAL","ordinary native read")
            must(observe_finished_fixture(m,s,**(kwargs|{"expected_digest":"0"*64}))==
                 {"status":"HOLD_UNVERIFIED_TERMINAL","meter_called":False}, "wrong bytes")
            must(observe_finished_fixture(m,s,**kwargs)==
                 {"status":"recorded_not_settlement","meter_called":True}, "actual meter observation")
            must(observe_finished_fixture(m,s,**kwargs)==
                 {"status":"duplicate","meter_called":True}, "idempotent observation; no re-read")
            observed=list(core._load()["observations"].values())
            must(len(observed)==1 and observed[0]["body"]["intent_sha256"]==digest(plan.check()) and
                 observed[0]["body"]["offset"]==3072,"pure observation binds exact read intent")
            # One separate fixture attempt in the new wire scope; never replay the old source.
            plan2=replace(plan,nonce="b"*32,until_ns=monotonic_ns()+8_000_000_000)
            r=run_held(root,plan2,acl)
            must(r["status"]=="HELD_BOUNDARY_CANDIDATE_ONLY","held read")
            args=kwargs|{"plan":plan2,"pin":acl}
            must(observe_finished_fixture(m,s,**(kwargs|{"plan":plan2}))==
                 {"status":"HOLD_UNVERIFIED_TERMINAL","meter_called":False}, "draft scopes remain separate")
            must(observe_finished_held_fixture(m,s,**args)==
                 {"status":"recorded_not_settlement","meter_called":True}, "0.2 held observation")
            heldrow=[x["body"] for x in core._load()["observations"].values()
                     if x["body"]["profile"]==HELD_PROFILE]
            must(len(heldrow)==1 and heldrow[0]["intent_sha256"]==r["intent_sha256"],
                 "same descriptor-pinned read intent in observed record")
            must(m.interval(s,"2026-12")["upper"]==0,"no billable settlement")
        finally:
            st.close()
    print(json.dumps({"status":"PASS","host":"ORIGINAL_WINDOWS","fixture":"SYNTHETIC",
         "passed":["missing_terminal_no_meter","actual_win32_short_read","bad_digest_no_meter",
                   "observed_no_settlement","duplicate_metadata_no_reread","exact_intent_binding","held_draft_to_meter","legacy_reader_refuses_new_wire",
                   "held_intent_pin_preserved","zero_ledger_balance"],
         "old_q02_accepted":False,"production_coverage":False,"physical_io_measured":False},sort_keys=True))

if __name__ == "__main__":
    main()
