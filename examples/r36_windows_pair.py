"""One pair only: normal R36 review workflow on an explicit public example.

Preparation makes no paid request. Run takes the frozen evidence SHA and opens
the existing campaign; never creates a paid ledger or retries an unknown.
"""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json

from benchmarks.r34_live import digest, encode, put, utc
from distillflow import FilePersonal, LocalContext, LocalEntry, LocalVersion, manifest_sha256
from distillflow.code_edit import CodeEdit
from distillflow.deepseek import Budget, DeepSeek
from .r36_interval_case import (ARM_ORDER, BASE, FILES, ORACLE, REQUIRED, SETTINGS,
                                SYMBOL, TARGET, TASK, assess)

BASELINE="c427d8ae28d679c74471da2d895625ffeecea28b"
SOURCE=("distillflow/code_edit.py","distillflow/deepseek.py",
        "distillflow/python_workflow.py","examples/r36_interval_case.py","examples/r36_windows_pair.py")
ROOT=Path(__file__).resolve().parents[1]


@contextmanager
def create_context(out):
    with TemporaryDirectory(dir=out,prefix="r36-") as td:
        p=Path(td)
        scope={"principal_id":"reviewer","project_id":"public-ranges"}
        service=FilePersonal.initialize(p/"case.p30db",**scope)
        pin=service.installation
        versions=[]
        originals={}
        for name, code in FILES.items():
            f=p/(name+".txt")
            content=code.encode("utf-8")
            originals[f]=content
            f.write_bytes(content)
            approval=service.approve_new(f,sha256=digest(content),length=len(content))
            versions.append(LocalEntry(name,LocalVersion.from_delivery(service.deliver(approval))))
        entries=tuple(versions)
        with LocalContext.open(service,retained_installation=pin,entries=entries,
                               expected_manifest_sha256=manifest_sha256(pin,entries)) as ctx:
            yield ctx,pin,originals


def options(editor):
    result=[]
    for arm in ARM_ORDER:
        plan=editor.prepare(task=TASK,allowed=tuple(FILES),target=TARGET,symbol=SYMBOL,
                            required=REQUIRED,context=arm)
        preview=editor.preview(plan,**SETTINGS)
        result.append((arm,plan,preview))
    return result


def observed(rows):
    return [{"arm":arm,"request_sha256":preview.request_sha256} for arm,_,preview in rows]


def code_pins():
    return {path:digest((ROOT/path).read_bytes()) for path in SOURCE}


def prepare(out):
    with create_context(out) as (ctx,_,originals):
        assert all(f.read_bytes()==data for f,data in originals.items())
        items=observed(options(CodeEdit(ctx)))
    if len(set(x["request_sha256"] for x in items))!=2:
        raise ValueError("comparison must bind two distinct requests")
    value={"kind":"FIXED_PUBLIC_PATCH_COMPARISON","baseline":BASELINE,"created_utc":utc(),
           "payload_settings":SETTINGS,"source_sha256":code_pins(),"arms":items,
           "files":{path:digest(x.encode("utf-8")) for path,x in FILES.items()},
           "target":TARGET,"symbol":SYMBOL,"required":list(REQUIRED),"task_sha256":digest(TASK.encode()),
           "base_sha256":digest(BASE),"oracle":ORACLE,
           "execution_scope":"NON_APPLY_REVIEW_PROPOSAL_ONLY","retry":False}
    put(out/"plan.json",encode(value))
    print(json.dumps({"plan_sha256":digest((out/"plan.json").read_bytes()),"arms":items}))


def run(out, ledger, pin_hash):
    raw=(out/"plan.json").read_bytes()
    plan=json.loads(raw)
    if digest(raw)!=pin_hash or plan["payload_settings"]!=SETTINGS or plan["source_sha256"]!=code_pins():
        raise ValueError("changed plan or source")
    budget=Budget.open(ledger)
    before=budget.summary()
    if (before["unresolved"]!=0 or before["complete"]!=17 or before["peak_plus_holds_cny"]!="0.136992200"):
        raise ValueError("not the expected R35 current ledger")
    put(out/"started.json",encode({"plan":pin_hash,"started_utc":utc(),"prior":before}))
    rows=[]
    issue=None
    try:
        with create_context(out) as (ctx,installation,originals):
            sdk=DeepSeek(installation=installation,budget=budget)
            editor=CodeEdit(ctx,provider=sdk)
            entries=options(editor)
            if observed(entries)!=plan["arms"]:
                raise ValueError("wire bytes drifted")
            for idx,(arm,one,preview) in enumerate(entries,1):
                req=preview.payload
                if digest(req)!=preview.request_sha256:
                    raise ValueError("preview bytes do not match")
                msg=json.loads(req)["messages"][0]["content"]
                if not all(n in msg for n in (TARGET, *REQUIRED)):
                    raise ValueError("required public source not present")
                if arm=="candidate":
                    if "archive.py" in msg or "formatting.py" in msg:
                        raise ValueError("candidate did not narrow the authorized example")
                put(out/f"{idx:02d}-request.json",req)
                opened=utc()
                approved=editor.approve_new(one,attempt_key=f"r36-public-intervals-{idx}",
                                            public_data=True,expected_request_sha256=preview.request_sha256,
                                            **SETTINGS)
                result=editor.generate(approved)
                receipt=result.receipt
                usage_ok=type(receipt) is dict and receipt.get("status")=="COMPLETE"
                readback=False
                if usage_ok:
                    readback=sdk.reconcile(receipt["attempt_id"],receipt=receipt)==receipt
                proposals=assess(result.proposed_bytes) if result.status=="PROPOSAL_READY" else {"passed":False}
                row={"arm":arm,"status":result.status,"reason":result.reason,"receipt":receipt,
                     "request_sha256":preview.request_sha256,"read_only_reconcile":readback,
                     "quality":proposals,"source_sha256":result.source_sha256,
                     "proposed_sha256":result.proposed_sha256,
                     "all_originals_unchanged":all(f.read_bytes()==data for f,data in originals.items()),
                     "started_utc":opened,"finished_utc":utc()}
                if result.proposed_bytes is not None:
                    put(out/f"{idx:02d}-proposal.py.txt",result.proposed_bytes)
                if result.diff is not None:
                    put(out/f"{idx:02d}-review.diff",result.diff.encode("utf-8"))
                if result.response is not None:
                    put(out/f"{idx:02d}-response.txt",result.response.encode("utf-8"))
                put(out/f"{idx:02d}-attempt.json",encode(row))
                rows.append(row)
                if not usage_ok or not readback or not row["all_originals_unchanged"]:
                    issue="HOLD_OR_UNCONFIRMED"
                    break
    except Exception as err:
        issue=type(err).__name__
    finally:
        metrics={"kind":plan["kind"],"initial_budget":before,"final_budget":budget.summary(),
                 "plan_sha256":pin_hash,"stop_reason":issue,"arms":rows,
                 "actual_invoice_cny":None,"model_code_executed":False,
                 "observed_originals_unchanged":all(x["all_originals_unchanged"] for x in rows) if rows else None}
        put(out/"results.json",encode(metrics))
        print(json.dumps({"arms":len(rows),"quality":[x["quality"]["passed"] for x in rows],"stop":issue}))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=("plan","run"))
    ap.add_argument("out",type=Path)
    ap.add_argument("--ledger",type=Path)
    ap.add_argument("--plan-sha256")
    a=ap.parse_args()
    out=a.out.resolve(strict=True)
    if a.mode=="plan":
        prepare(out)
    else:
        run(out,a.ledger.resolve(strict=True),a.plan_sha256)
