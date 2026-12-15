"""Preregistered public synthetic R39 comparison. No key is stored by this runner."""
from dataclasses import asdict
from pathlib import Path
from time import perf_counter_ns
import argparse
import json
import os

from distillflow import (FileInstallation, FileMode, FilePersonal, LocalEntry,
                         LocalVersion, manifest_sha256)
from distillflow._ollama import _unique, digest, wire
from distillflow.cross_turn import CrossTurn, LocalTurnAuthority
from distillflow.deepseek import Budget, DeepSeek
from distillflow.turn_reuse import Scope, TurnStore
from distillflow.turn_sources import LazyTurnSources

DATA = {
    "fees.py": b"from shipping import SHIPPING\nfrom threshold import FREE_AT\n\ndef total(cents, qty):\n    subtotal = cents * qty\n    return subtotal + (SHIPPING if subtotal < FREE_AT else 0)\n",
    "shipping.py": b"SHIPPING = 300\n",
    "threshold.py": b"FREE_AT = 1200\n",
    "labels.py": b"TITLE = 'Shipping display (unrelated)'\n\ndef label(item):\n    return f'Item {item}'\n",
    "colors.py": b"PRIMARY = 'navy'\nSECONDARY = 'olive'\n\ndef palette():\n    return [PRIMARY, SECONDARY]\n",
}
NEXT = b"SHIPPING = 450\n"
TASKS = {
    1: "Using the current supplied code, evaluate total(399,3), total(400,3), and total(401,3). Return JSON only, with integer values under the keys below, at, and above, respectively.",
    2: "Continue the total() task using the current supplied code after the shipping-policy change. Recompute total(399,3), total(400,3), and total(401,3), and report the current FREE_AT. Return JSON only with integer values under below, at, above, free_at.",
}
EXPECTED = {1: {"below":1497, "at":1200, "above":1203},
            2: {"below":1647, "at":1200, "above":1203, "free_at":1200}}
ORDER = {1: ("A","B","C"), 2: ("C","B","A")}
SETTINGS = dict(model="deepseek-flash",thinking=False,max_tokens=256)
SCOPE = dict(principal_id="operator-lab",project_id="r39-public-shipping")
PRIOR = (20, "0.141934200")


def put(path, data):
    with path.open("xb") as handle:
        handle.write(wire(data))


def check_quality(response, receipt, turn):
    if receipt.get("finish") != "stop" or type(response) is not str:
        return False, None
    try:
        values = json.loads(response, object_pairs_hook=_unique)
    except ValueError:
        return False, None
    expected = EXPECTED[turn]
    return (type(values) is dict and values.keys() == expected.keys()
            and all(type(values[k]) is int and values[k] == expected[k] for k in expected)), values


def snapshot(files, root, name, raw):
    path = root/name
    path.write_bytes(raw)
    return files.deliver(files.approve_new(path, sha256=digest(raw), length=len(raw)))


def run(root, ledger, turn, pin_sha256):
    if os.name != "nt" or digest(Path(__file__).read_bytes()) != pin_sha256:
        raise ValueError("unapproved protocol")
    budget = Budget.open(ledger, peak_ceiling_nano=100_000_000_000)
    prior = budget.summary()
    if prior["unresolved"] or prior["complete"] != PRIOR[0] + (3 if turn == 2 else 0):
        raise ValueError("unexpected campaign state; no replay")
    if turn == 1 and prior["peak_plus_holds_cny"] != PRIOR[1]:
        raise ValueError("prior approved campaign differs")
    put(root/f"round-{turn}.started",dict(protocol_sha256=pin_sha256, turn=turn, prior=prior))
    if turn == 1:
        files = FilePersonal.initialize(root/"fixture.p30db",**SCOPE)
        pin = files.installation
        deliveries = {name:snapshot(files,root,name,raw) for name,raw in DATA.items()}
        put(root/"private-fixture.json",dict(pin=asdict(pin), deliveries=deliveries))
    else:
        saved = json.loads((root/"private-fixture.json").read_bytes())
        pin = FileInstallation(**saved["pin"])
        deliveries = saved["deliveries"]
        files = FilePersonal(pin,mode=FileMode.CURRENT,**SCOPE)
        deliveries["shipping.py"] = snapshot(files,root,"shipping.py",NEXT)
    files = FilePersonal(pin,mode=FileMode.RECOVERY,**SCOPE)
    entries = tuple(LocalEntry(n,LocalVersion.from_delivery(deliveries[n])) for n in DATA)
    manifest = manifest_sha256(pin,entries)
    provider = DeepSeek(budget=budget,installation=pin)
    arms = {}
    for arm in ORDER[turn]:
        source = LazyTurnSources(files,retained_installation=pin,entries=entries,
                                 expected_manifest_sha256=manifest)
        scope = Scope(pin.project,"shipping-calc:"+arm,"deepseek:deepseek-flash","owner-grant-r39")
        authority = LocalTurnAuthority()
        authority.set_current(scope,manifest,read=tuple(DATA),public_send=tuple(DATA))
        store = None if arm == "A" else TurnStore(root/f"arm-{arm}.sqlite3")
        session = CrossTurn(store,source,scope,authority)
        arms[arm] = session.prepare(task=TASKS[turn],allowed=tuple(DATA),
            roots=(("fees.py","total"),),strategy="selected" if arm=="C" else "full",**SETTINGS)
    a,b,c = (arms[k].preview for k in "ABC")
    if (a.request_sha256 != b.request_sha256 or c.fallback_reason is not None
            or c.request_bytes >= a.request_bytes or a.custody_reads != 5
            or (turn == 2 and (b.custody_reads != 1 or c.custody_reads != 1))):
        raise ValueError("pre-dispatch product contrast not established")
    rows = []
    for arm in ORDER[turn]:
        prepared = arms[arm]
        rec = dict(turn=turn,arm=arm,preview=asdict(prepared.preview),
                   attempt_id=provider.attempt_id(f"r39-public-ship-v1-{turn}-{arm}"),
                   actual_invoice_cny=None)
        try:
            clock = perf_counter_ns()
            res = prepared.send(provider,attempt_key=f"r39-public-ship-v1-{turn}-{arm}",
                                expected_request_sha256=prepared.preview.request_sha256,
                                public_data=True)
            rec["elapsed_ns"] = perf_counter_ns()-clock
            receipt = res["receipt"]
            rec.update({k:receipt.get(k) for k in (
                "status","finish","usage","timing","priced_cny","result_sha256","failure")})
            rec["quality_pass"],rec["result"] = check_quality(res["response"],receipt,turn)
            trace = prepared.reconcile_context(provider,attempt_id=receipt["attempt_id"],
                                                expected_receipt=receipt)
            rec["trace"] = trace
        except Exception as e:
            rec.update(execution_error=type(e).__name__, quality_pass=False)
        put(root/f"r{turn}-{arm}.json",rec)
        rows.append(rec)
        if rec.get("status") != "COMPLETE" or "execution_error" in rec:
            break  # Do not retry uncertain requests; later arms remain not run.
    put(root/f"round-{turn}.json",dict(protocol_sha256=pin_sha256, planned_order=ORDER[turn],
        platform="native Windows", results=rows, after=budget.summary(),
        actual_invoice_cny=None, cache_control="not controlled",
        physical_io=None, prior_response_text_sent=False))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("ledger",type=Path)
    p.add_argument("turn",type=int,choices=(1,2))
    p.add_argument("protocol_sha256")
    args=p.parse_args()
    run(args.root,args.ledger,args.turn,args.protocol_sha256)


if __name__=="__main__":
    main()

