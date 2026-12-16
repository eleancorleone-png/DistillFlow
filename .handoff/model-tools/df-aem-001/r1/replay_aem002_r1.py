"""Replay DF-AEM-002-R1 with fixed Git objects, no live refs or private inputs."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

import aem002 as a
import replay_aem002 as first

ORIGINAL = "2e56fc6f0d25d7f725e72998431b36a6b94bc1b8"
SLICES = {**first.SAMPLES,"aem002":(first.SAMPLES["executed_r53"][1],ORIGINAL,first.R53_TASK)}
SOURCE = ".handoff/model-tools/df-aem-001/r1/aem002.py"
TOOL_ARCHIVE=".handoff/checkpoints/DF-AEM-002/"
GOVERNANCE={".handoff/governance/"+n for n in ("prompt-generation-policy.md","core-design-philosophy.md",
             "dynamic-parallelism-and-blocker-resolution-policy.md","contract-challenge-and-constraint-deadlock-policy.md",
             "global-awareness-and-direction-calibration-policy.md")}
GOVERNANCE.add("history/DF-AGENT-LIFECYCLE-PROMPTS-001.md")


def check(name,pack,full):
    base,head,task=SLICES[name]
    cs=pack["current"]; p=pack["read_manifest"]
    src={r["path"] for r in p if r["status"]=="fetched"}
    data={r["path"]:r for r in p if r["status"]=="fetched"}
    actual_receipt=next((r for r in pack["receipts"] if r["task"]==task),{})
    result={
        "pins_and_task":(pack["head"],pack["base"],cs["task_id"])==(head,base,task),
        "no_authorization":pack["execution_authorized"] is False,
        "bound_product_receipt":bool(actual_receipt["facts"]),
        "private_not_embedded":all(v["embedded"] is False for v in pack["private_sources"].values()),
        "fixed_delta":pack["delta_status"]=="compared",
        "blind_does_not_expand_advice":not any("/execution-prompt.md" in k or "conditional-handoff" in k for k in pack["originals"]),
    }
    if full:
        aliases={src["key"].split(":",1)[-1] for item in pack["original_aliases"] for src in item["sources"]}
        result["all_authority_bodies_reachable"]=GOVERNANCE<=aliases
        result["duplicate_bodies_removed"]=len(set(pack["originals"].values()))==len(pack["originals"])
    if name=="r49":
        result.update({
            "governance_current_mirror_drift_detected":any(d["severity"]=="needs_sync" and "GOVERNANCE" in d["code"] for d in pack["diagnostics"]),
            "actual_reusable_tool_pins":sum(1 for x in pack["reusable_assets"] if x["blob_matches"])>=5,
            "owner_trial_record_fetched":any(r.get("role")=="owner_decision" and r["path"].endswith("owner-run-authorization.json") and r["status"]=="fetched" for r in p),
            "no_later_history":first.R53_SOURCE not in {r["ref"] for r in p} and not any("-050/" in r["path"] or "-053/" in r["path"] for r in p),
            "historical_R43_receipt_used":any(r["task"] and r["task"].endswith("-043") for r in pack["receipts"]),
            "contract_original":any(r.get("role")=="contract" and "-047/" in r["path"] and r["status"]=="fetched" for r in p),
        })
        if full:
            result.update({
                "R46_SDK_source":any(x["role"]=="product_source" and x["ref"]=="2266fe74bccc1ffd87244b91204dafeea5ad5846" and x["path"].endswith(".py") for x in data.values()),
                "R48_CLI_source":any(x["role"]=="product_source" and x["ref"]=="b67df3bb75ac4259c9f422bbf28b8ca5d1b59175" and "cli" in x["path"] and x["path"].endswith(".py") for x in data.values())
            })
    if name=="pre_r53":
        result.update({
            "ordinary_receipt_fetched":first.AEM1_RECEIPT in src,
            "draft_and_execution_separate":first.R53_PROMPT in src and not any(r["path"]==first.R53_RECEIPT for r in pack["receipts"]),
            "no_later_candidate":first.R53_SOURCE not in {c["ref"] for c in pack["candidates"]},
            "no_identical_prompt_false_rewrite":"prompt_changed_since_pin" not in pack["conflicts"],
        })
    if name in ("executed_r53","aem002"):
        result.update({
            "R53_candidate_object":any(c["ref"]==first.R53_SOURCE and c["commit_status"]=="object_verified" for c in pack["candidates"]),
            "readback_does_not_promote":actual_receipt["facts"]["formal"]["accepted"] is False and actual_receipt["facts"]["formal"]["qualification"] is False,
            "Linux_not_Windows":actual_receipt["facts"]["verification"]["platform"].lower().find("linux")>=0 and actual_receipt["facts"]["verification"]["original_windows_rerun"] is False
        })
    if name=="aem002":
        result.update({"independent_tool_receipt_discovered":any(r["path"]==TOOL_ARCHIVE+"integration-receipt.json" for r in pack["receipts"]),
                       "AEM_does_not_replace_current_W07":pack["current"]["task_id"]==first.R53_TASK})
    return result


def readpack(checkout, git, base, head, full, connector=None):
    m=perf_counter()
    mode="full" if full else "brief"
    if connector:
        code="""import sys,json
sys.path.insert(0,sys.argv[1])
import aem002
rows=dict(json.loads(line) for line in open(sys.argv[2],encoding='utf-8'))
def read(url):
    if not isinstance(rows.get(url),str):
        raise FileNotFoundError(url)
    return rows[url].encode()
p=aem002.make_packet(at=sys.argv[3],base=sys.argv[4],mode=sys.argv[5],read=read)
print(aem002.wire_json(p,brief=sys.argv[5]=='brief'),end='') if hasattr(aem002,'wire_json') else print(json.dumps(p,ensure_ascii=False,indent=2))
"""
        args=[sys.executable,"-B","-c",code,str((checkout/SOURCE).parent),str(connector),head,base,mode]
    else:
        args=[sys.executable,"-B",str(checkout/SOURCE),"--git-dir",str(git),"--at",head,"--base",base,"--mode",mode]
    r=subprocess.run(args,capture_output=True,check=False,timeout=140)
    if r.returncode not in (0,2):
        raise RuntimeError(r.stderr.decode(errors="replace"))
    return json.loads(r.stdout), len(r.stdout), round(perf_counter()-m,4)


def metrics(packet,size,elapsed,render):
    src=packet["read_manifest"]
    bodies=list(packet["originals"].values())
    return dict(read_requests=packet["measurements"]["requests"],
                payload_bytes=packet["measurements"]["response_bytes"],cli_elapsed_s=elapsed,
                source_count=sum(r["status"]=="fetched" for r in src),json_bytes=size,
                markdown_bytes=len(render(packet).encode()),
                repeated_delivery_original_bytes=sum(map(lambda x:len(x.encode()),bodies))-
                    sum(map(lambda x:len(x.encode()),set(bodies))),
                original_bodies=len(bodies),model_tokens=None)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git-dir",required=True,type=Path)
    parser.add_argument("--connector-snapshot",type=Path,help="local JSONL [URL,UTF-8 text|null] from fixed connector reads; optional, never published")
    parser.add_argument("--before",required=True,type=Path,help="trusted checkout of exact prior AEM-002")
    args=parser.parse_args()
    if a.git_output(args.before,"rev-parse","HEAD").decode().strip()!=ORIGINAL:
        parser.error("--before must be the original DF-AEM-002 completed cut")
    checkout=Path(__file__).resolve().parents[4]
    # Old rendering runs in a subprocess to avoid loading R1 imports into the old package.
    old_render_src="import sys,json;sys.path.insert(0,sys.argv[1]);import aem002 as a; print(a.markdown(json.load(sys.stdin)),end='')"
    def render_before(pack):
        return subprocess.check_output([sys.executable,"-B","-c",old_render_src,str((args.before/SOURCE).parent)],
                                       input=json.dumps(pack).encode()).decode()
    rows=[]
    for name,(base,head,_) in SLICES.items():
        for full in (False,True):
            before,old_size,old_time=readpack(args.before,args.git_dir,base,head,full,args.connector_snapshot)
            now,size,elapsed=readpack(checkout,args.git_dir,base,head,full,args.connector_snapshot)
            observed=check(name,now,full)
            rows.append(dict(slice=name,mode="full" if full else "brief", head=head,base=base,checks=observed,
                             passed=all(observed.values()),before=metrics(before,old_size,old_time,render_before),
                             after=metrics(now,size,elapsed,a.markdown),after_gaps=now["gaps"],after_conflicts=now["conflicts"]))
    print(json.dumps(dict(snapshot_baseline=ORIGINAL,scope=("fixed connector bytes" if args.connector_snapshot else "fixed Git mirror")+"; elapsed local, not model nor service latency",
                          trials=rows,model_manual_comparison="not_run_Owner_reserved"),ensure_ascii=False,indent=2))
    return 0 if all(r["passed"] for r in rows) else 2

if __name__=="__main__":
    raise SystemExit(main())
