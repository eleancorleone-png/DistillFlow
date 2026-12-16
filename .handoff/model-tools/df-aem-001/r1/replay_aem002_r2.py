"""Replay DF-AEM-002-R2 against five immutable public engineering snapshots."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

import aem002 as a
import replay_aem002_r1 as r1

R1_HEAD = "68e95dec205806e216e1f3e67f6db1a2056f82ba"
MACHINE = ".handoff/governance/prompt-workflow/aem-facts.json"
R1_COVERED = "8be2889e2e7a412fc6052a14894c9a44c9069258"
ROOT = Path(__file__).resolve().parents[4]
REPLAY_SNIPPET = """
import json,sys
import aem002 as a, strategy
git,ref,base,mode,live=sys.argv[1:]
transport=a.git_transport(git)
def read(url):
    if url==strategy.API+"git/ref/heads/"+strategy.BRANCH:
        if live!="1": raise AssertionError("mutable ref queried in historical replay")
        return json.dumps({"object":{"sha":ref}}).encode()
    return transport(url)
p=a.make_packet(at=None if live=="1" else ref,base=base or None,mode=mode,read=read)
print(json.dumps({"packet":p,"markdown":a.markdown(p),"wire":a.wire_json(p,brief=mode=="brief")},ensure_ascii=False))
"""


def acquire(checkout, git, ref, base, mode, *, live=False):
    started = perf_counter()
    result = subprocess.run(
        [sys.executable, "-B", "-c", REPLAY_SNIPPET, str(git), ref, base or "", mode, str(int(live))],
        cwd=checkout / r1.SOURCE.rsplit("/", 1)[0], capture_output=True, timeout=220, check=True)
    result = json.loads(result.stdout)
    packet = result["packet"]
    stats = r1.metrics(packet, len(result["wire"].encode()), round(perf_counter()-started, 4),
                       lambda _: result["markdown"])
    stats["objective_receipts"] = len(packet.get("objective_receipts", []))
    stats["pending_receipts_shown"] = len(packet.get("other_receipts", []))
    return result, stats


def stable(result):
    return tuple(hashlib.sha256(result[k].encode()).hexdigest() for k in ("markdown", "wire"))


def write_experiment(folder, result):
    folder.mkdir(parents=True, exist_ok=True)
    files = {"facts.md": result["markdown"], "facts.json": result["wire"]}
    for path, body in files.items():
        (folder / path).write_bytes(body.encode("utf-8"))
    source = [
        {"commit": row["ref"], "path": row["path"], "status": row["status"],
         "sha256": row.get("sha256"), "bytes": row.get("bytes")}
        for row in result["packet"]["read_manifest"]
    ]
    manifest = {"schema": "DF-AEM-R49-EXPERIMENT/1",
                "scope": "fixed historical snapshot, independent first, no model runs",
                "head": result["packet"]["head"], "base": result["packet"]["base"],
                "files": {name: {"bytes": len(data.encode()), "sha256": hashlib.sha256(data.encode()).hexdigest()}
                          for name, data in files.items()}, "sources": source}
    (folder / "manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir",required=True,type=Path)
    parser.add_argument("--before",required=True,type=Path)
    parser.add_argument("--experiment",type=Path)
    args=parser.parse_args()
    if a.git_output(args.before,"rev-parse","HEAD").decode().strip()!=R1_HEAD:
        parser.error("--before must be the fixed R1 publication")
    rows=[]
    experiment=None
    for name,(base,head,_) in {**r1.SLICES,"aem002_r1":(R1_COVERED,R1_HEAD,r1.first.R53_TASK)}.items():
        for mode in ("brief","full"):
            old,old_metrics=acquire(args.before,args.git_dir,head,base,mode)
            new,new_metrics=acquire(ROOT,args.git_dir,head,base,mode)
            now=new["packet"]
            checks=r1.check(name,now,mode=="full") if name!="aem002_r1" else {
                "fixed_cut":now["head"]==head,
                "exact_previous_coverage":now["base"]==base,
                "current_is_R53":now["current"].get("task_id")==r1.first.R53_TASK,
                "no_W07_state_promotion":now["current"].get("formal_W07_acceptance_delta")==0,
                "no_execution_authority":now["execution_authorized"] is False}
            if name=="r49" and mode=="full":
                same,_=acquire(ROOT,args.git_dir,head,base,mode)
                checks["repeat_byte_exact"]=stable(new)==stable(same)
                checks["R49_objective_current_facts_present"]=len(now.get("objective_receipts",[]))>=1
                checks["output_has_no_later_product_ref"]=not any("-050/" in key or "-053/" in key for key in now["originals"])
                experiment=new
            rows.append(dict(slice=name,mode=mode,head=head,base=base,checks=checks,
                             before=old_metrics,after=new_metrics,
                             before_conflicts=old["packet"]["conflicts"],after_conflicts=now["conflicts"],
                             after_gaps=now["gaps"]))
    old,old_metrics=acquire(args.before,args.git_dir,R1_HEAD,None,"brief",live=True)
    new,new_metrics=acquire(ROOT,args.git_dir,R1_HEAD,None,"brief",live=True)
    published=json.loads(a.git_output(args.git_dir,"show",R1_HEAD+":"+MACHINE))
    tasks=lambda packet:{row.get("task") for row in packet.get("other_receipts",[])}
    observed={"fixed_live_head_transport":new["packet"]["head"]==R1_HEAD and new["packet"]["live_rechecked"],
              "R1_original_failure_reproduced":bool(tasks(published)-tasks(old["packet"])),
              "all_published_pending_tasks_preserved":tasks(published)<=tasks(new["packet"]),
              "not_W07_formal_acceptance":new["packet"]["current"].get("formal_W07_acceptance_delta")==0}
    rows.append(dict(slice="r1_live_recollection",mode="brief",head=R1_HEAD,base=R1_COVERED,checks=observed,
                     published_pending=sorted(tasks(published)),old_pending=sorted(tasks(old["packet"])),
                     new_pending=sorted(tasks(new["packet"])),before=old_metrics,after=new_metrics))
    for row in rows:
        row["passed"] = bool(row["checks"]) and all(v is True for v in row["checks"].values())
    passed = bool(rows) and all(row["passed"] for row in rows)
    if passed and args.experiment:
        write_experiment(args.experiment,experiment)
    print(json.dumps(dict(scope="fixed public Git objects; mutable head response only pinned R1 historical transport",
                          passed=passed,assertions=sum(len(row["checks"]) for row in rows),trials=rows,
                          model_manual_comparison="not_run_Owner_reserved"),ensure_ascii=False,indent=2))
    return 0 if passed else 2


if __name__=="__main__":
    raise SystemExit(main())
