"""DF-AEM-001 | public W07 strategy view. GET only. No model, private store or dispatch."""
import argparse
import hashlib
import json
import re
import sys
from urllib.parse import quote
from urllib.request import urlopen

import nav
import aem002_delta as delta

ROOT = ".handoff/"
BRANCH = nav.BASELINES["W07"][0]
API = "https://api.github.com/repos/" + nav.REPO + "/"
RAW = "https://raw.githubusercontent.com/" + nav.REPO + "/"
CORE = ("STATE.json", "NEXT_TASK.json", "AGENTS.md")
WF = ROOT + "governance/prompt-workflow/"
SHA = r"[a-f0-9]{40}"
PROMPT = re.compile(r"^\.handoff/checkpoints/[^/]+/execution-prompt\.md$")
STATIC = {"A", "B", "C", "D", "E", "F", "核心设计"}
DELTA_CONTENT_LIMIT = 40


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


def packet(head, base=None, reveal=False, full=False, read=get, *, pending_paths=()):
    head = pin(head)
    data, manifest, gaps, warnings = {}, [], [], []
    raw_receipts = {}
    view = dict(repository=nav.REPO, head=head, live_rechecked=False, snapshot_mode="fixed",
                phase="compare" if reveal else "first_pass", execution_authorized=False,
                read_manifest=manifest, gaps=gaps, conflicts=warnings)
    # Pin each public source, even where paths coincide across commits.
    def source(path, rev=head):
        key = (pin(rev), path)
        if key not in data:
            item = dict(ref=rev, path=path, reading="full_file")
            manifest.append(item)
            try:
                nav.select({BRANCH: rev}, "W07", "observed", path)
                raw = read(RAW + rev + "/" + quote(path, safe="/"))
                if not isinstance(raw, bytes) or len(raw) > 2000000:
                    raise ValueError("invalid or oversize input")
                text = raw.decode("utf-8-sig")
                if not text.strip():
                    raise ValueError("empty")
                if path.endswith(".json"):
                    delta.strict_json(text)
                item.update(status="fetched", sha256=hashlib.sha256(raw).hexdigest(), size=len(raw))
                data[key] = text
                if delta.RECEIPT.fullmatch(path):
                    raw_receipts[key] = raw
            except (OSError, ValueError, TypeError) as exc:
                item.update(status="unavailable", error=type(exc).__name__)
                gaps.append(path)
                data[key] = ""
        return data[key]

    state, nxt, agents = [source(ROOT + k) for k in CORE]
    s, n = delta.obj(json.loads(state or "{}")), delta.obj(json.loads(nxt or "{}"))
    task = delta.obj(s.get("current_task") or n.get("current_w07_personal"))
    def safe_map(container, name, label=None):
        value=container.get(name)
        if name in container and not isinstance(value,dict):
            warnings.append("invalid_structure:"+(label or name))
        return delta.obj(value)
    global_state=safe_map(s,"global_state")
    baseline=safe_map(global_state,"baseline","global_state.baseline")
    w07=safe_map(global_state,"w07","global_state.w07")
    authority=safe_map(baseline,"governance","baseline.governance")
    if s.get("current_task") != n.get("current_w07_personal") or s.get("strategy_navigation") != n.get("strategy_navigation"):
        warnings.append("STATE/NEXT_TASK")
    handoff = delta.obj(n.get("next_engineering"))
    if "round_source" in s or "next_engineering" in n:
        if (not handoff or not s.get("round_source") or s["round_source"] != n.get("round_source")
                or s.get("next_engineering") != handoff
                or any(n.get(k) != handoff.get(k) or not n.get(k) for k in ("task_id", "status"))
                or n.get("recommended_next") != handoff.get("goal")
                or delta.obj(n.get("continuation_disposition")).get("next_engineering") != handoff
                or n.get("latest_next_engineering_preparation") != handoff
                or s.get("latest_next_engineering_preparation") != handoff):
            warnings.append("round_handoff_drift")
    view["completed_record"] = {k: task.get(k) for k in (
        "task_id", "status", "receipt", "formal_W07_acceptance_delta", "whole_W07_closed",
        "product_commit", "reconciliation_candidate", "observer_custody_candidate",
        "parallel_wait", "owner_trial_authorization")}
    view["legacy"] = safe_map(w07,"legacy","global_state.w07.legacy")
    view["scope_records"] = safe_map(w07,"personal","global_state.w07.personal")
    view["private_sources"] = {k: dict(expected_sha256=safe_map(baseline,k,"baseline."+k).get("sha256"),
                                      status="not_in_public_packet") for k in ("prd", "plan")}
    links = policy_links(agents)
    gaps.extend("governance/" + k for k in sorted(STATIC - links.keys()))
    c = safe_map(authority,"current_clause_C","baseline.governance.current_clause_C")
    version = re.search(r"(?m)^\| C \| v([0-9.]+)", agents)
    if (links.get("C") != (c.get("ref"), c.get("path")) or not version
            or version.group(1) != c.get("version")):
        warnings.append("clause_C_pin")
    view["governance"] = links
    if full:
        view["originals"] = {p: source(p, r) for r, p in dict.fromkeys(links.values())}
        view["originals"][WF + "prompt-template.md"] = source(WF + "prompt-template.md")
    current = delta.checkpoint_path(task.get("receipt"))
    receipt_records, object_checks, receipt_index = [], {}, {}
    for node in delta.obj(global_state.get("w07")).values():
        node = delta.obj(node)
        p = delta.checkpoint_path(node.get("receipt"))
        if p and list(delta.claims(node)):
            receipt_index.setdefault(p, []).append(node)

    # A paired, immutable historical pin constrains a receipt without making
    # it current or discharging its outstanding reconciliation obligation.
    paired = {}
    for key in {k for d in (s, n) for k, v in d.items()
                if k.startswith("latest_") and "receipt_sha256" in delta.obj(v)}:
        node = delta.obj(s.get(key))
        path = delta.checkpoint_path(node.get("receipt"))
        m = path and delta.RECEIPT.fullmatch(path)
        if (not m or m[1] != node.get("task_id") or node != n.get(key)
                or path in paired or not re.fullmatch("[0-9a-f]{64}", str(node.get("receipt_sha256")))):
            warnings.append("historical_index_conflict:" + key)
            continue
        paired[path] = node
        receipt_index.setdefault(path, []).append(node)

    def exists(commit):
        if commit == head:
            return True
        if commit not in object_checks:
            try:
                body = json.loads(read(API + "git/commits/" + commit))
                tree = delta.obj(delta.obj(body).get("tree"))
                object_checks[commit] = (delta.obj(body).get("sha") == commit and delta.sha(tree.get("sha")))
            except (OSError, ValueError, TypeError):
                object_checks[commit] = False
        return object_checks[commit]

    def add_receipt(path, expected=None, indexed=False, current_record=None, *, discovered=False):
        actual = json.loads(source(path) or "{}")
        scopes = receipt_index.get(path, [])
        if path in paired:
            node = paired[path]
            if (hashlib.sha256(data[head, path].encode()).hexdigest() != node["receipt_sha256"]
                    or node.get("status") != delta.obj(actual).get("status", delta.obj(actual).get("execution_status"))
                    or (delta.scalar_candidate(delta.obj(actual)) and not list(delta.claims(node)))):
                warnings.append("historical_index_conflict:" + path)
        row = delta.receipt_record(path, head, actual, expected, indexed, current_record, exists, scopes)
        if row["assessment"] == "task_mismatch_or_missing" and discovered:
            diagnostic = delta.historical_preparation_diagnostic(
                path, head, raw_receipts.get((head, path)), discovered=True,
                expected=expected, indexed=indexed, current=current_record,
                scoped=scopes, paired=path in paired, pending=path in pending_paths)
            if diagnostic is not None:
                row = diagnostic
        row["role"] = "current" if path == current else "parallel" if indexed else "discovered"
        if scopes:
            row["indexed_by_receipt_path"] = True
        receipt_records.append(row)
        if row["assessment"] == "task_mismatch_or_missing":
            warnings.append("receipt_task")
        elif row["assessment"] == "candidate_pin_missing_or_invalid":
            warnings.append("invalid_candidate_pin")
        elif row["assessment"] == "identity_bound_only" and row.get("status_requires_evidence"):
            warnings.append("status_without_structured_evidence")
        for candidate in row.get("candidate_records", ()):
            if candidate["binding"] == "mismatch":
                warnings.append("candidate_binding")
            if candidate["commit_status"] == "unavailable":
                gaps.append("candidate_commit:" + candidate["commit"])
        return row

    view["receipt_candidate"] = None
    if current and isinstance(task.get("task_id"), str):
        main_receipt = add_receipt(current, task["task_id"], True, task)
        if "round_source" in s and (not task.get("receipt_sha256")
                or task.get("receipt_sha256") != hashlib.sha256(data[head, current].encode()).hexdigest()
                or task.get("status") != main_receipt.get("status")
                or task.get("checkpoint") != task.get("receipt").rsplit("/", 1)[0] + "/README.md"):
            warnings.append("current_receipt_drift")
        bound = main_receipt.get("candidate_records", [])
        if bound:
            view["receipt_candidate"] = bound[0]["commit"]
    else:
        gaps.append("current_receipt")
    wait = delta.obj(task.get("parallel_wait"))
    parallel = delta.checkpoint_path(wait.get("receipt"))
    if parallel and parallel != current:
        add_receipt(parallel, wait.get("task_id"), True)
    prompts, indexed_prompts = {}, {}
    for record in (delta.obj(n.get("current_w07_personal")), task):
        for field in ("archived_prompt", "execution_prompt"):
            pending = delta.obj(record.get(field))
            if not pending:
                continue
            p, rev = delta.checkpoint_path(pending.get("path")), pending.get("commit")
            if not p or not PROMPT.fullmatch(p) or not delta.sha(rev):
                warnings.append("invalid_prompt_reference")
                continue
            # A live pointer can be wrong. Preserve conflicting pins rather
            # than picking one as the execution basis.
            if p in indexed_prompts and indexed_prompts[p] != rev:
                warnings.append("conflicting_prompt_pins")
            indexed_prompts.setdefault(p, rev)
            prompts[(p, rev)] = pending.get("task_id") or p.split("/")[-2]
    view["delta_status"], view["delta_issues"] = "unknown", []
    view["changed"], view["changed_records"], view["other_receipts"] = [], [], []
    base = base or delta.obj(s.get("strategy_navigation") or n.get("strategy_navigation")).get("covered_through")
    view["base"] = base
    if not delta.sha(base):
        gaps.append("delta_base")
    elif base == head:
        view["delta_status"] = "equal"
    else:
        try:
            diff = json.loads(read(API + "compare/" + base + "..." + head))
            changes, issues = delta.compare_data(diff, base, head)
            view["changed_records"], view["delta_issues"] = changes, issues
            if issues:
                warnings.append("incomplete_or_divergent_delta")
            else:
                view["delta_status"] = "compared"
            acquired = 0
            for change in changes:
                p, kind = change["path"], change["change"]
                previous = change.get("previous_path")
                view["changed"].append([p, kind])
                real_receipt=delta.RECEIPT.fullmatch(p) and kind!="removed" and p not in (current,parallel)
                real_prompt=PROMPT.fullmatch(p) and kind!="removed"
                if real_receipt or real_prompt:
                    acquired += 1
                    if acquired>DELTA_CONTENT_LIMIT:
                        view["delta_status"]="unknown"
                        view["delta_issues"].append("delta_content_limit")
                        gaps.append("delta_content_not_read:"+p)
                        continue
                if previous and delta.RECEIPT.fullmatch(previous) and not delta.RECEIPT.fullmatch(p):
                    warnings.append("receipt_moved_to_untracked_path")
                if delta.RECEIPT.fullmatch(p):
                    if kind == "removed":
                        warnings.append("receipt_removed")
                    elif p not in (current, parallel):
                        item = add_receipt(p, discovered=True)
                        view["other_receipts"].append(item)
                        if full and reveal and item.get("task") is not None:
                            view["originals"][p] = data[head, p]
                if (previous in indexed_prompts or
                        (p in indexed_prompts and kind == "removed")):
                    warnings.append("prompt_moved_or_removed")
                if PROMPT.fullmatch(p) and kind != "removed":
                    if p in indexed_prompts and indexed_prompts[p] != head:
                        original, latest = source(p,indexed_prompts[p]), source(p,head)
                        if not original or not latest:
                            warnings.append("prompt_comparison_unavailable")
                        elif original == latest:
                            continue  # identical text at both immutable objects is not a rewrite
                        else:
                            warnings.append("prompt_changed_since_pin")
                    prompts[(p, head)] = p.split("/")[-2]
        except (OSError, ValueError, KeyError, TypeError):
            gaps.append("delta")
    # The publication cut advances delta discovery, not unreviewed receipts.
    seen_receipts = {r["path"] for r in receipt_records}
    for path in sorted(set(pending_paths) | set(paired)):
        if path not in seen_receipts and delta.RECEIPT.fullmatch(path):
            carried = add_receipt(path)
            carried["role"] = "carried"
            view["other_receipts"].append(carried)
            seen_receipts.add(path)
    view["delta_issues"]=sorted(set(view["delta_issues"]))
    view["receipt_records"] = receipt_records
    view["gate_records"] = delta.hard_holds(receipt_records, task)
    view["prompt_records"], view["prompt_bindings"] = [], []
    for (p, rev), expected in sorted(prompts.items()):
        t = source(p, rev)
        task_id = p.split("/")[-2]
        # The heading must have the exact task ID, not an ID substring.
        title_tokens = re.findall(r"[A-Za-z0-9_.:-]+", t.splitlines()[0]) if t else []
        valid = bool(t and task_id == expected and task_id in title_tokens)
        status = "document_only" if valid else "unavailable" if not t else "task_mismatch"
        if t and not valid:
            warnings.append("prompt_task_binding")
        item = dict(path=p, ref=rev, status=status)
        if reveal and valid:
            item["text"] = t
        view["prompt_records"].append(item)
        reports = [r["path"] for r in receipt_records if r.get("task") == task_id
                   and r["assessment"] in ("source_bound_report", "needs_reconciliation")]
        view["prompt_bindings"].append(dict(path=p, ref=rev, task=task_id, receipt_paths=reports,
                                            execution_proven=False))
    if reveal:
        old = delta.checkpoint_path(delta.obj(task.get("conditional_handoff")).get("path"))
        if old:
            view["prior_advice"] = source(old)
        if full:
            if current:
                view["originals"][current] = data.get((head, current), "")
            view["originals"][ROOT + "AGENTS.md"] = agents
    return view


def collect(base=None, reveal=False, full=False, read=get):
    head = remote_head(read)
    result = packet(head, base, reveal, full, read)
    result["snapshot_mode"] = "live_pinned"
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
