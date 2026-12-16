"""DF-AEM-001 | public W07 strategy view. GET only. No model, private store or dispatch."""
import argparse
import hashlib
import json
import re
import sys
from urllib.parse import quote
from urllib.request import urlopen

import nav

ROOT = ".handoff/"
BRANCH = nav.BASELINES["W07"][0]
API = "https://api.github.com/repos/" + nav.REPO + "/"
RAW = "https://raw.githubusercontent.com/" + nav.REPO + "/"
CORE = ("STATE.json", "NEXT_TASK.json", "AGENTS.md")
WF = ROOT + "governance/prompt-workflow/"
SHA = r"[a-f0-9]{40}"
PROMPT = re.compile(r"^\.handoff/checkpoints/[^/]+/execution-prompt\.md$")
STATIC = {"A", "B", "C", "D", "E", "F", "核心设计"}


def pin(s):
    return nav.select({BRANCH: s}, "W07", "observed")["commit"]


def get(url):
    with urlopen(url, timeout=20) as r:
        body = r.read(2000001)
    if len(body) > 2000000:
        raise ValueError("oversize")
    return body


def remote_head(read=get):
    return pin(json.loads(read(API + "git/ref/heads/" + BRANCH))["object"]["sha"])


def policy_links(agents):
    links = {}
    for line in agents.splitlines():
        cols = line.split("|")
        if len(cols) < 5 or cols[1].strip() not in STATIC:
            continue
        match = re.search(re.escape("https://github.com/" + nav.REPO + "/blob/") +
                          "(" + SHA + r")/([^)]+)", cols[3])
        if match:
            links[cols[1].strip()] = match.groups()
    return links


def packet(head, base=None, reveal=False, full=False, read=get):
    head = pin(head)
    data, manifest, gaps, warnings = {}, [], [], []
    view = dict(repository=nav.REPO, head=head, live_rechecked=False,
                phase="compare" if reveal else "first_pass", execution_authorized=False,
                read_manifest=manifest, gaps=gaps, conflicts=warnings)
    # Pin each public source, even where paths coincide across commits.
    def source(path, rev=head):
        key = (pin(rev), path)
        if key not in data:
            nav.select({BRANCH: rev}, "W07", "observed", path)
            item = dict(ref=rev, path=path)
            manifest.append(item)
            try:
                raw = read(RAW + rev + "/" + quote(path, safe="/"))
                text = raw.decode("utf-8")
                if not text.strip():
                    raise ValueError("empty")
                if path.endswith(".json"):
                    json.loads(text)
                item.update(status="fetched", sha256=hashlib.sha256(raw).hexdigest(), size=len(raw))
                data[key] = text
            except (OSError, ValueError) as exc:
                item.update(status="unavailable", error=type(exc).__name__)
                gaps.append(path)
                data[key] = ""
        return data[key]

    state, nxt, agents = [source(ROOT + k) for k in CORE]
    s, n = json.loads(state or "{}"), json.loads(nxt or "{}")
    task = s.get("current_task") or n.get("current_w07_personal") or {}
    global_state = s.get("global_state", {})
    baseline = global_state.get("baseline", {})
    if s.get("current_task") != n.get("current_w07_personal") or s.get("strategy_navigation") != n.get("strategy_navigation"):
        warnings.append("STATE/NEXT_TASK")
    view["completed_record"] = {k: task.get(k) for k in (
        "task_id", "status", "receipt", "formal_W07_acceptance_delta", "whole_W07_closed",
        "product_commit", "reconciliation_candidate", "observer_custody_candidate",
        "parallel_wait", "owner_trial_authorization")}
    view["legacy"] = global_state.get("w07", {}).get("legacy", {})
    view["scope_records"] = global_state.get("w07", {}).get("personal", {})
    view["private_sources"] = {k: dict(expected_sha256=baseline.get(k, {}).get("sha256"),
                                      status="not_in_public_packet") for k in ("prd", "plan")}
    links = policy_links(agents)
    gaps.extend("governance/" + k for k in sorted(STATIC - links.keys()))
    c = baseline.get("governance", {}).get("current_clause_C", {})
    version = re.search(r"(?m)^\| C \| v([0-9.]+)", agents)
    if (links.get("C") != (c.get("ref"), c.get("path")) or not version
            or version.group(1) != c.get("version")):
        warnings.append("clause_C_pin")
    view["governance"] = links
    if full:
        view["originals"] = {p: source(p, r) for r, p in dict.fromkeys(links.values())}
        view["originals"][WF + "prompt-template.md"] = source(WF + "prompt-template.md")
    current = ROOT + task["receipt"] if task.get("receipt") else None
    receipt = json.loads(source(current) or "{}") if current else {}
    if receipt and receipt.get("task", receipt.get("task_id")) != task["task_id"]:
        warnings.append("receipt_task")
    candidate = receipt.get("candidate", {}).get("commit")
    view["receipt_candidate"] = candidate
    if candidate and candidate != task.get("reconciliation_candidate", {}).get("product_commit", task.get("product_commit")):
        warnings.append("candidate_binding")
    wait = task.get("parallel_wait", {})
    if wait.get("receipt"):
        source(ROOT + wait["receipt"])
    prompts = {}
    for record in (n.get("current_w07_personal", {}), task):
        pending = record.get("archived_prompt", {})
        if pending:
            prompts[ROOT + pending["path"]] = pin(pending["commit"])
    view["delta_status"] = "unknown"
    view["changed"] = []
    view["other_receipts"] = []
    base = base or (s.get("strategy_navigation") or n.get("strategy_navigation") or {}).get("covered_through")
    view["base"] = base
    if not base:
        gaps.append("delta_base")
    elif pin(base) == head:
        view["delta_status"] = "equal"
    else:
        try:
            diff = json.loads(read(API + "compare/" + base + "..." + head))
            files = diff["files"]
            if (diff["status"] != "ahead" or diff.get("too_large") or len(files) >= 300
                    or diff["merge_base_commit"]["sha"] != base):
                warnings.append("incomplete_or_divergent_delta")
            else:
                view["delta_status"] = "compared"
            for f in files:
                p = f["filename"]
                view["changed"].append([p, f["status"]])
                if (p.startswith(ROOT + "checkpoints/") and p != current and
                        p.endswith(("/integration-receipt.json", "/deployment-status.json")) and
                        f["status"] != "removed"):
                    extra = json.loads(source(p) or "{}")
                    item = dict(path=p, ref=head, task=extra.get("task", extra.get("task_id")),
                                status=extra.get("status"), assessment="needs_reconciliation")
                    view["other_receipts"].append(item)
                    if full and reveal:
                        view["originals"][p] = data[head, p]
                if f.get("previous_filename") in prompts or (p in prompts and f["status"] == "removed"):
                    warnings.append("prompt_moved_or_removed")
                if PROMPT.fullmatch(p) and f["status"] != "removed":
                    if p in prompts and prompts[p] != head:
                        warnings.append("prompt_changed_since_pin")
                    prompts[p] = head
        except (OSError, ValueError, KeyError, TypeError):
            gaps.append("delta")
    view["prompt_records"] = []
    for p, rev in sorted(prompts.items()):
        if not PROMPT.fullmatch(p):
            warnings.append("invalid_prompt_path")
            continue
        t = source(p, rev)
        item = dict(path=p, ref=rev, status="document_only" if t else "unavailable")
        if t and p.split("/")[-2] not in t.splitlines()[0]:
            warnings.append("prompt_task_binding")
        if reveal:
            item["text"] = t
        view["prompt_records"].append(item)
    if not current:
        gaps.append("current_receipt")
    if reveal:
        old = task.get("conditional_handoff", {}).get("path")
        if old:
            view["prior_advice"] = source(ROOT + old)
        if full:
            if current:
                view["originals"][current] = data[head, current]
            view["originals"][ROOT + "AGENTS.md"] = agents
    return view


def collect(base=None, reveal=False, full=False, read=get):
    head = remote_head(read)
    result = packet(head, base, reveal, full, read)
    try:
        after = remote_head(read)
    except (OSError, KeyError, ValueError):
        result["gaps"].append("head_recheck")
        return result
    if after == head:
        result["live_rechecked"] = True
    else:
        result["conflicts"].append("head_moved")
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", help="last reconciled dev-handoff SHA")
    ap.add_argument("--reveal", action="store_true", help="include prior recommendations")
    ap.add_argument("--full", action="store_true", help="include pinned public policies")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    result = collect(args.base, args.reveal, args.full)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if result["conflicts"] or result["gaps"]:
        sys.exit(2)  # Partial information: restrict dependent claims only.
