"""R37 public pagination integration case; separate network and apply phases."""
from contextlib import contextmanager, nullcontext
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import json

from benchmarks.r34_live import digest, encode, put, utc
from distillflow import FilePersonal, LocalContext, LocalEntry, LocalVersion, manifest_sha256
from distillflow.code_edit import CodeEdit
from distillflow.deepseek import Budget, DeepSeek

NAME="pagination.py"
SYMBOL="pages_needed"
ORIGINAL=b'''def pages_needed(items, page_size):
    if items < 0:
        raise ValueError("items")
    if page_size <= 0:
        raise ValueError("page_size")
    return items // page_size
'''
EXPECTED=ORIGINAL.replace(b"return items // page_size",b"return (items + page_size - 1) // page_size",1)
TASK=("Repair the pages_needed rounding defect: a partially filled last page still counts, "
      "zero items means zero pages, and existing invalid-input exceptions and strings must remain unchanged. "
      "Use integer arithmetic and a single minimal change to the final return line. No imports or unrelated changes.")
OPTIONS={"model":"deepseek-flash","max_tokens":1536,"thinking":True}
POLICY={"symbol":SYMBOL,"cases":[{"args":[0,4],"expected":0},{"args":[8,4],"expected":2},
 {"args":[9,4],"expected":3},{"args":[1,4],"expected":1},{"args":[-1,4],"raises":"ValueError","message":"items"},
 {"args":[1,0],"raises":"ValueError","message":"page_size"}],"timeout_ms":5000}
BASE="b55b44b0f0968c61b22ef9939d4c64318fdf6a17"


@contextmanager
def context(out, retain=False):
    if retain:
        folder=out/"private-custody"
        folder.mkdir()
        context_root=nullcontext(folder)
    else:
        context_root=TemporaryDirectory(dir=out,prefix="r37-public-")
    with context_root as folder:
        root=Path(folder)
        pin_files=FilePersonal.initialize(root/"scope.p30db",principal_id="reviewer",project_id="pagination-demo")
        p=out/"input"/NAME
        if p.read_bytes()!=ORIGINAL:
            raise ValueError("public original changed")
        approved=pin_files.approve_new(p,sha256=digest(ORIGINAL),length=len(ORIGINAL))
        delivery=pin_files.deliver(approved)
        entries=(LocalEntry(NAME,LocalVersion.from_delivery(delivery)),)
        pin=pin_files.installation
        if retain:
            put(out/"operator-spec.json",encode({"installation":asdict(pin),"files":{NAME:delivery},
                "task":TASK,"target":NAME,"symbol":SYMBOL,"required":[]}))
        with LocalContext.open(pin_files,retained_installation=pin,entries=entries,
                               expected_manifest_sha256=manifest_sha256(pin,entries)) as view:
            yield view,pin


def setup(out):
    folder=out/"input"
    folder.mkdir()
    put(folder/NAME,ORIGINAL)
    put(folder/"operator-notes.txt",b"existing unrelated notes; untouched by patch transaction\n")
    put(out/"test-policy.json",encode(POLICY))
    with context(out) as (view,_):
        editor=CodeEdit(view)
        plan=editor.prepare(task=TASK,allowed=(NAME,),target=NAME,symbol=SYMBOL,context="original")
        preview=editor.preview(plan,**OPTIONS)
    pre={"baseline":BASE,"task_sha256":digest(TASK.encode()),"request_sha256":preview.request_sha256,
         "source_sha256":digest(ORIGINAL),"only_approved_candidate_sha256":digest(EXPECTED),
         "test_policy_file_sha256":digest((out/"test-policy.json").read_bytes()),"settings":OPTIONS,
         "limit":"One request. Generation alone never approves or applies a change.","utc":utc()}
    put(out/"api-plan.json",encode(pre))
    print(json.dumps({"plan_sha256":digest((out/"api-plan.json").read_bytes()),**pre}))


def generate(out, ledger, plan_sha):
    raw=(out/"api-plan.json").read_bytes()
    pre=json.loads(raw)
    if digest(raw)!=plan_sha or pre["baseline"]!=BASE or pre["settings"]!=OPTIONS or pre["source_sha256"]!=digest(ORIGINAL):
        raise ValueError("public plan changed")
    budget=Budget.open(ledger)
    prior=budget.summary()
    if prior["complete"]!=19 or prior["unresolved"]!=0 or prior["peak_plus_holds_cny"]!="0.140438200":
        raise ValueError("not original R36 current ledger")
    put(out/"api-started.json",encode({"before":prior,"plan_sha256":plan_sha,"utc":utc()}))
    with context(out,retain=True) as (view,pin):
        provider=DeepSeek(installation=pin,budget=budget)
        editor=CodeEdit(view,provider=provider)
        plan=editor.prepare(task=TASK,allowed=(NAME,),target=NAME,symbol=SYMBOL,context="original")
        preview=editor.preview(plan,**OPTIONS)
        if preview.request_sha256!=pre["request_sha256"] or digest(preview.payload)!=preview.request_sha256:
            raise ValueError("wire changed")
        put(out/"request.json",preview.payload)
        approval=editor.approve_new(plan,attempt_key="r37-public-pagination-01",public_data=True,
                                    expected_request_sha256=preview.request_sha256,**OPTIONS)
        start=utc()
        result=editor.generate(approval)
        receipt=result.receipt
        exact=result.proposed_bytes==EXPECTED
        if result.proposed_bytes is not None:
            put(out/"api-proposal.py.txt",result.proposed_bytes)
        if result.diff is not None:
            put(out/"api-review.diff",result.diff.encode("utf-8"))
        if result.response is not None:
            put(out/"api-response.txt",result.response.encode("utf-8"))
        review={"status":result.status,"reason":plan.reason,"target":NAME,"symbol":SYMBOL,
                "attempt_id":approval.attempt_id,
                "source_sha256":result.source_sha256,"proposed_sha256":result.proposed_sha256,
                "proposed_utf8":None if result.proposed_bytes is None else result.proposed_bytes.decode("utf-8"),
                "request_sha256":preview.request_sha256,"manifest_sha256":view._manifest,
                "receipt":receipt,"diff":result.diff,"context":plan.context,
                "selection":plan.selection,"settings_sha256":preview.settings_sha256,"decision":result.reason}
        put(out/"review.json",encode(review))
        body={"status":result.status,"exact_preapproved_one_line":exact,
              "proposal_sha256":result.proposed_sha256,"source_unchanged":(out/"input"/NAME).read_bytes()==ORIGINAL,
              "started_utc":start,"finished_utc":utc(),"prior_budget":prior,"final_budget":budget.summary(),
              "read_only_reconciled":provider.reconcile(approval.attempt_id,receipt=receipt)==receipt,
              "actual_bill_cny":None}
        put(out/"api-result.json",encode(body))
        print(json.dumps(body))


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("action",choices=("plan","generate"))
    ap.add_argument("out",type=Path)
    ap.add_argument("--ledger",type=Path)
    ap.add_argument("--plan-sha256")
    args=ap.parse_args()
    out=args.out.resolve(strict=True)
    if args.action=="plan":
        setup(out)
    else:
        generate(out,args.ledger.resolve(strict=True),args.plan_sha256)
