"""R35 fixed held-out Windows trial. Private credential is process-only."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from types import SimpleNamespace
import argparse
import json

from distillflow import FilePersonal, FileMode, LocalContext, LocalEntry, LocalVersion, manifest_sha256
from distillflow.python_selection import select_python_context
from distillflow.local_inference import _prepare
from distillflow.deepseek import Budget, DeepSeek
from .r34_live import encode, put, digest, utc
from .r35_holdout import CASES, case_data, grade

ROOT=Path(__file__).resolve().parents[1]
PROFILE={"model":"deepseek-flash","max_tokens":1536,"thinking":True,"json_output":True}
# Fixed absolute cap on the same cumulative R34 ledger. Never reset the anchor.
PRIOR_NANO=101_817_000
INCREMENT_NANO=5_000_000_000
EXPECTED_BASE="ff33e90448da21339a159c1da1ad45283d44c29b"
SOURCES=("benchmarks/r35_live.py","benchmarks/r35_holdout.py","distillflow/python_selection.py",
         "distillflow/deepseek.py","distillflow/local_inference.py","distillflow/local_context.py")


def hashes():
    return {n:digest((ROOT/n).read_bytes()) for n in SOURCES}


@contextmanager
def provision(name, scratch):
    data=case_data(name)
    clocks={}
    with TemporaryDirectory(dir=scratch,prefix="r35-") as td:
        root=Path(td)
        t,c=perf_counter_ns(),process_time_ns()
        scope={"principal_id":"benchmark","project_id":"holdout35"}
        f=FilePersonal.initialize(root/"local.p30db",**scope)
        pin=f.installation
        entries=[]
        for label, raw in data["files"].items():
            path=root/(label+".txt")
            path.write_bytes(raw)
            ok=f.approve_new(path,sha256=digest(raw),length=len(raw))
            entries.append(LocalEntry(label,LocalVersion.from_delivery(f.deliver(ok))))
        entries=tuple(entries)
        expected=manifest_sha256(pin,entries)
        f=FilePersonal(pin,mode=FileMode.RECOVERY,**scope)
        with LocalContext.open(f,retained_installation=pin,entries=entries,
                               expected_manifest_sha256=expected) as v:
            clocks["shared_custody_context"]={"wall_ns":perf_counter_ns()-t,"process_cpu_ns":process_time_ns()-c}
            t,c=perf_counter_ns(),process_time_ns()
            plan=select_python_context(v,allowed=tuple(data["files"]),roots=((data["root"],data["symbol"]),),task=data["task"])
            clocks["selection"]={"wall_ns":perf_counter_ns()-t,"process_cpu_ns":process_time_ns()-c}
            arm={}
            for kind in ("original","optimized"):
                t,c=perf_counter_ns(),process_time_ns()
                _, facts=_prepare(v,data["task"],plan[kind],{})
                arm[kind]={k:facts[k] for k in ("task_sha256","prompt_sha256","prompt_bytes","context_bytes")}
                arm[kind]["selection"]=[list(x) for x in plan[kind]]
                clocks[kind+"_assembly"]={"wall_ns":perf_counter_ns()-t,"process_cpu_ns":process_time_ns()-c}
            order=list(data["order"])
            if plan["original"]==plan["optimized"]:
                order=["original"]
            case={"id":name,"order":order,"fallback_reason":plan["fallback_reason"],"arms":arm,
                  "source_sha256":{k:digest(b) for k,b in data["files"].items()}}
            yield SimpleNamespace(case=case, data=data, view=v,pin=pin,plan=plan,clocks=clocks)


def prepare(out):
    declared=[]
    for name in CASES:
        with provision(name,out) as d:
            declared.append(d.case)
    if tuple(CASES)!=("dispatch","ranges","mutants","history") or not 1 <= sum(len(d["order"]) for d in declared)<=8:
        raise ValueError("unexpected holdout")
    plan={"kind":"DF.W07.R35.INDEPENDENT-HOLDOUT/1.0","at_utc":utc(),"baseline":EXPECTED_BASE,
          "files":hashes(),"cases":declared,"provider_settings":PROFILE,"attempts":sum(len(x["order"]) for x in declared),
          "prior_peak_nano":PRIOR_NANO,"extra_ceiling_nano":INCREMENT_NANO,
          "quality":"finish stop AND independent frozen grader; retain failures; fallback identical case only sends baseline",
          "cost":"provider cache is automatic/uncontrolled; official estimate not bill or net",
          "resources":"process-specific wall and CPU, no physical I/O/energy claim"}
    put(out/"plan.json",encode(plan))
    print(json.dumps({"plan_digest":digest((out/"plan.json").read_bytes()),
                      "preregistered_attempts":plan["attempts"],
                      "cases":[(x["id"],x["order"],x["fallback_reason"],x["arms"]["original"]["prompt_bytes"],x["arms"]["optimized"]["prompt_bytes"]) for x in declared]}))


def run(out, pin_hex, ledger):
    raw=(out/"plan.json").read_bytes()
    plan=json.loads(raw)
    if digest(raw)!=pin_hex or plan["files"]!=hashes() or plan["provider_settings"]!=PROFILE or plan["extra_ceiling_nano"]!=INCREMENT_NANO:
        raise ValueError("plan mismatch")
    budget=Budget.open(ledger,peak_ceiling_nano=PRIOR_NANO+INCREMENT_NANO)
    prior=budget.summary()
    if prior["peak_plus_holds_cny"]!="0.101817000" or prior["unresolved"]!=0 or prior["complete"]!=9:
        raise ValueError("not the exact R34 terminal ledger")
    put(out/"campaign.started",encode({"plan_sha256":pin_hex,"prior":prior,"at_utc":utc()}))
    rows=[]
    problem=None
    start=utc()
    try:
        for expected in plan["cases"]:
            with provision(expected["id"],out) as d:
                if d.case != expected:
                    raise ValueError("corpus drift")
                sdk=DeepSeek(budget=budget,installation=d.pin)
                for kind in expected["order"]:
                    serial=len(rows)+1
                    a=sdk.approve_new(d.view,task=d.data["task"],selection=d.plan[kind],public_data=True,
                                      attempt_key=f"r35-holdout-{serial:02d}",**PROFILE)
                    payload=json.loads(a.payload)
                    info=expected["arms"][kind]
                    if payload.get("tools") or payload.get("stream") or payload["model"]!=PROFILE["model"] or len(payload["messages"])!=1:
                        raise ValueError("unapproved request")
                    if digest(payload["messages"][0]["content"].encode("utf-8"))!=info["prompt_sha256"]:
                        raise ValueError("prompt bytes mismatch")
                    put(out/f"{serial:02d}-request.json",a.payload)
                    t=utc()
                    try:
                        res=sdk.generate(a)
                        row=res["receipt"]
                        match=sdk.reconcile(a.attempt_id,receipt=row)==row
                    except Exception as err:
                        failure={"sequence":serial,"id":expected["id"],"arm":kind,"attempt_id":a.attempt_id,
                                 "status":"NOT_PROVEN_COMPLETE","quality_pass":None,"error":type(err).__name__}
                        rows.append(failure)
                        put(out/f"{serial:02d}-attempt.json",encode(failure))
                        problem=type(err).__name__
                        break
                    normal=row["status"]=="COMPLETE" and match and res["raw"] is not None
                    quality=None
                    if normal:
                        raw_resp=json.loads(res["raw"])
                        finish=row["finish"]
                        text=res["response"]
                        quality=bool(finish=="stop" and grade(expected["id"],text))
                        projection={"model":raw_resp.get("model"),"usage":raw_resp.get("usage"),"content":text,
                            "finish_reason":finish,"system_fingerprint_sha256":digest(raw_resp["system_fingerprint"].encode()) if isinstance(raw_resp.get("system_fingerprint"),str) else None,
                            "provider_created":raw_resp.get("created"),"raw_sha256":digest(res["raw"]),"raw_bytes":len(res["raw"])}
                        put(out/f"{serial:02d}-response.json",encode(projection))
                    rec={"sequence":serial,"id":expected["id"],"arm":kind,"attempt_id":a.attempt_id,
                         "quality_pass":quality,"wire_sha256":digest(a.payload),"started_utc":t,
                         "finished_utc":utc(),"receipt":row,"status":row["status"],"read_only_reconciled":match,
                         "local_preparation":d.clocks}
                    rows.append(rec)
                    put(out/f"{serial:02d}-attempt.json",encode(rec))
                    if not normal:
                        problem="UNCONFIRMED_STOP_NO_REPLAY"
                        break
            if problem:
                break
    except Exception as err:
        problem=type(err).__name__
    finally:
        report={"kind":plan["kind"],"plan_sha256":pin_hex,"prior":prior,"started_utc":start,"finished_utc":utc(),
                "attempts":rows,"budget":budget.summary(),"bill_actual_cny":None,
                "stop_reason":problem,"cache_temperature":"UNCONTROLLED"}
        put(out/"summary.json",encode(report))
        print(json.dumps({"attempts":len(rows),"quality_pass":sum(x["quality_pass"] is True for x in rows),"stop":problem}))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("plan","run"))
    parser.add_argument("proof",type=Path)
    parser.add_argument("--pin")
    parser.add_argument("--ledger",type=Path)
    a=parser.parse_args()
    dest=a.proof.resolve(strict=True)
    if a.mode=="plan":
        prepare(dest)
    else:
        run(dest,a.pin,a.ledger.resolve(strict=True))
