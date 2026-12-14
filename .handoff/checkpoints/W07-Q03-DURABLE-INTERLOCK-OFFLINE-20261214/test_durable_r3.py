import concurrent.futures
import multiprocessing
import os
import sqlite3
import tempfile
from pathlib import Path
from durable import initialize, submit
SLOT=None

def b(lane, lease, generation=None):
    return dict(lane=lane,host="offline-fixture",boot="boot1",lease=lease,generation=generation or "gen-"+lease)

def prep(binding):
    return dict(kind="prepare",binding=binding,history="none_confirmed",intent="scoped_metadata_only")

def terminal(binding, **changes):
    return dict(dict(kind="terminal",binding=binding,original_controller=True,independent_reader=True,
        controller_is_reader=False,stop_semantics="confirmed_same_generation",original_effect_unknown=False,
        protected_readback=True,drain="natural" if binding["lane"]=="Q03_RT" else "not_applicable"),**changes)

def operate(a):
    return submit(Path(a[0]),a[1],a[2])

WORKER_BARRIER=None

def init_barrier(barrier):
    global WORKER_BARRIER
    WORKER_BARRIER=barrier

def compete(a):
    path, event_id, event = a
    WORKER_BARRIER.wait(timeout=10)
    return os.getpid(), submit(Path(path), event_id, event)

def main():
    checked=[]
    def check(label,condition):
        if not condition: raise AssertionError(label)
        checked.append(label)
    with tempfile.TemporaryDirectory() as temp:
        p=Path(temp)/"slot.db"
        try: submit(p,"absent",prep(b("Q02","absent")))
        except sqlite3.OperationalError: check("absent_store_not_created",not p.exists())
        else: raise AssertionError("absent slot unexpectedly accepted")
        initialize(p)
        binds=[b("Q02","q02"),b("Q03_FILE","file"),b("Q03_RT","rt")]
        ctx=multiprocessing.get_context("spawn")
        barrier=ctx.Barrier(3)
        with concurrent.futures.ProcessPoolExecutor(max_workers=3,mp_context=ctx,initializer=init_barrier,initargs=(barrier,)) as pool:
            contenders=list(pool.map(compete,[(str(p),f"prepare-{i}",prep(x)) for i,x in enumerate(binds)]))
        check("three_distinct_pids_at_contention_barrier",len({pid for pid,_ in contenders})==3)
        results=[result for _,result in contenders]
        rec=[x["receipt"] for x in results]
        check("single_reservation_across_3_processes",sum(x["reason"]=="RESERVATION_FIXTURE_ONLY" for x in rec)==1)
        check("two_contenders_held",sum(x["reason"]=="MUTEX_HOLD" for x in rec)==2)
        k=next(i for i,x in enumerate(rec) if x["reason"]=="RESERVATION_FIXTURE_ONLY")
        a=binds[k]
        check("same_delivery_reads_cached_receipt",submit(p,f"prepare-{k}",prep(a))["replayed_receipt"])
        try:
            submit(p,f"prepare-{k}",prep(b("Q02","modified")))
        except ValueError as e: check("same_delivery_changed_denied",str(e)=="EVENT_ID_CONFLICT")
        else: raise AssertionError("same_delivery_changed_accepted")
        check("unknown_kept",submit(p,"uncertain",{"kind":"uncertain","binding":a})["receipt"]["state"]["phase"]=="UNKNOWN")
        with concurrent.futures.ProcessPoolExecutor(max_workers=1,mp_context=multiprocessing.get_context("spawn")) as pool:
            result=pool.submit(operate,(str(p),"post-restart",prep(b("Q02","new")))).result()
        check("unknown_blocks_after_worker_restart",result["receipt"]["reason"]=="MUTEX_HOLD")
        check("wrong_generation_cannot_release",submit(p,"wrong",terminal(dict(a,generation="old")))["receipt"]["reason"]=="SAME_GENERATION_REQUIRED")
        check("missing_readback_cannot_release",submit(p,"no-readback",terminal(a,protected_readback=False))["receipt"]["reason"]=="CUSTODY_HOLD")
        check("same_generation_with_readback_fixture_releases",submit(p,"ok",terminal(a))["receipt"]["state"]["phase"]=="EMPTY")
        check("previous_identity_cannot_be_reused_with_fresh_event",submit(p,"reuse",prep(a))["receipt"]["reason"]=="RESERVATION_ALREADY_USED")
        rt=b("Q03_RT","rt-new")
        check("rt_reserved",submit(p,"rt",prep(rt))["receipt"]["reason"]=="RESERVATION_FIXTURE_ONLY")
        check("rt_without_natural_drain_holds",submit(p,"attempted-close",terminal(rt,drain="explicit_close"))["receipt"]["state"]["phase"]=="DRAIN_REQUIRED")
        check("rt_natural_drain_fixture_releases",submit(p,"natural",terminal(rt))["receipt"]["state"]["phase"]=="EMPTY")
    import json
    print(json.dumps({"offline_checks":len(checked),"checks":checked,"native":False,"etw_api_called":False,"launch_authority":False,"real_terminal_observer_verified":False,"rollback_continuity_verified":False}))
if __name__=="__main__":
    main()
