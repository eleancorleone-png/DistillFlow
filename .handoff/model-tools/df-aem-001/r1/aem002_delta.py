"""DF-AEM-002: typed public evidence and bounded compare data, not authorization."""
from collections.abc import Mapping
from hashlib import sha256
import re
import json

SHA = re.compile(r"[0-9a-f]{40}")
TASK = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,159}")
RECEIPT = re.compile(
    r"^\.handoff/checkpoints/([A-Za-z0-9][A-Za-z0-9_.:-]{0,159})/"
    r"(receipt\.json|(?:corrected-)?integration-receipt\.json|deployment-status\.json)$"
)
CHANGE = frozenset(("added", "modified", "removed", "renamed", "copied", "changed", "unchanged"))


def strict_json(text):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate JSON member")
            result[key] = value
        return result
    def nonfinite(value):
        raise ValueError("nonfinite JSON value")
    return json.loads(text, object_pairs_hook=pairs, parse_constant=nonfinite)


def sha(value):
    return isinstance(value, str) and SHA.fullmatch(value) is not None


def obj(value):
    return value if isinstance(value, Mapping) else {}


def repo_path(value):
    return (isinstance(value, str) and "\\" not in value and "\x00" not in value
            and all(part not in ("", ".", "..") for part in value.split("/")))


def checkpoint_path(value):
    if not isinstance(value, str):
        return None
    path = value if value.startswith(".handoff/") else ".handoff/" + value
    return path if path.startswith(".handoff/checkpoints/") and repo_path(path) else None


def compare_data(diff, base, head):
    """Keep useful rows from a partial compare; never mark its coverage complete."""
    diff = obj(diff)
    issues, out, seen = set(), [], set()
    files = diff.get("files")
    if not isinstance(files, list):
        return [], ["unavailable_compare_files"]
    if (diff.get("status") != "ahead" or obj(diff.get("merge_base_commit")).get("sha") != base
            or (diff.get("base_commit") is not None and obj(diff["base_commit"]).get("sha") != base)):
        issues.add("divergent_compare")
    if diff.get("too_large") or diff.get("truncated") or len(files) >= 300:
        issues.add("possible_compare_truncation")
    # GitHub's unpaginated compare caps commit and changed-file lists independently.
    # If counters are returned, do not silently discard truncated commit coverage.
    commits, total = diff.get("commits"), diff.get("total_commits")
    if total is not None and (type(total) is not int or total < 1
                              or not isinstance(commits, list) or len(commits) != total):
        issues.add("incomplete_commit_list")
    if commits is not None and (not isinstance(commits, list) or not commits
                                or obj(commits[-1]).get("sha") != head
                                or any(not sha(obj(c).get("sha")) for c in commits)):
        issues.add("compare_head_unverified")
    for entry in files[:300]:
        f = obj(entry)
        path, status, previous = (f.get(k) for k in ("filename", "status", "previous_filename"))
        if (not repo_path(path) or not isinstance(status, str) or status not in CHANGE or path in seen
                or (status in ("renamed", "copied") and (not repo_path(previous) or previous == path))
                or (previous is not None and not repo_path(previous))):
            issues.add("invalid_or_duplicate_change")
            continue
        seen.add(path)
        row = dict(path=path, change=status)
        if previous is not None:
            row["previous_path"] = previous
        out.append(row)
    return sorted(out, key=lambda x: x["path"]), sorted(issues)


def _identity(path, value, expected):
    match = RECEIPT.fullmatch(path)
    task = (match.group(1) if match else expected)
    ids = [value[k] for k in ("task_id", "task") if k in value]
    if not ids and "id" in value:
        ids.append(value["id"])
    if not ids or not all(isinstance(i, str) and TASK.fullmatch(i) and i == task for i in ids):
        return None
    if expected is not None and task != expected:
        return None
    return task


_HISTORICAL_PREPARATION = {
    ".handoff/checkpoints/DF6-W09-ORIGINAL-NATIVE-PREPARATION-184R/integration-receipt.json": (
        "DF6-W09-ORIGINAL-NATIVE-PREPARATION-184R/1",
        "91ec1170e8c7db85d4a6e291acf7885e81197777321ae8f7ae35cf49c232cbbb"),
    ".handoff/checkpoints/DF6-W11-READER-IDENTITY-PREPARATION-188R/integration-receipt.json": (
        "DF6-W11-188-READER-IDENTITY-PREPARATION/1",
        "08c4ad2725f19e112dd5d2d376b870c82495cf2df3633f1f00602ddd774b52c1"),
}


def historical_preparation_diagnostic(path, ref, raw, *, discovered=False,
                                      expected=None, indexed=False, current=None,
                                      scoped=(), paired=False, pending=False):
    """Two exact legacy preparation-only records, never generic receipts."""
    if (type(path) is not str or path not in _HISTORICAL_PREPARATION
            or not sha(ref) or type(raw) is not bytes
            or discovered is not True or expected is not None or indexed is not False
            or current is not None or scoped or paired is not False or pending is not False):
        return None
    schema, expected_digest = _HISTORICAL_PREPARATION[path]
    actual_digest = sha256(raw).hexdigest()
    if actual_digest != expected_digest:
        return None
    try:
        body = strict_json(raw.decode("utf-8", errors="strict"))
    except (ValueError, UnicodeError):
        return None
    if (type(body) is not dict or body.get("schema") != schema
            or any(x in body for x in ("task", "task_id", "id"))):
        return None
    return dict(path=path, ref=ref, task=None, indexed=False,
                assessment="historical_preparation_diagnostic", status="HOLD_PREPARATION_ONLY",
                diagnostic_schema=schema, source_sha256=actual_digest,
                candidate_records=[], sections_present=[],
                execution_authorized=False, completion_proven=False, deployment_proven=False,
                qualification_proven=False, acceptance_proven=False)


def scalar_candidate(record):
    """Legacy run SHA, distinct from the base product, nested host or draft."""
    commit = record.get("candidate")
    branches = [record[k] for k in ("work_branch", "branch", "candidate_branch") if k in record]
    if (not sha(commit) or record.get("candidate_commit", commit) != commit
            or not branches or not all(isinstance(b, str) and b == branches[0]
                and re.fullmatch(r"work/[A-Za-z0-9][A-Za-z0-9._/-]*", b)
                and ".." not in b and all(part and not part.startswith(".")
                    and not part.endswith((".", ".lock")) for part in b.split("/"))
                for b in branches)):
        return None
    return "candidate", commit, branches[0]


def claims(record):
    """Enumerate typed pointer locations without specific round/field-name rules."""
    record = obj(record)
    if sha(record.get("product_commit")):
        yield "product_commit", record["product_commit"], record.get("product_branch")
    if legacy := scalar_candidate(record):
        yield legacy
    elif sha(record.get("candidate_commit")):
        yield "candidate_commit", record["candidate_commit"], record.get("candidate_branch")
    for label, value in record.items():
        node = obj(value)
        commit = node.get("product_commit", node.get("commit"))
        if not sha(commit):
            continue
        if label in ("prompt", "execution_prompt", "archived_prompt") or (
                not ("candidate" in label or "product_commit" in node or label == "product")):
            continue
        yield label, commit, node.get("product_branch", node.get("branch"))


def receipt_record(path, ref, value, expected=None, indexed=False, current=None, exists=None, scoped=()):
    result = dict(path=path, ref=ref, task=None, status=None, indexed=indexed,
                  assessment="unavailable", execution_authorized=False,
                  completion_proven=False, deployment_proven=False,
                  qualification_proven=False, acceptance_proven=False)
    if not isinstance(value, Mapping) or not value:
        return result
    task = _identity(path, value, expected)
    if task is None:
        result["assessment"] = "task_mismatch_or_missing"
        return result
    result.update(task=task, status=value.get("status", value.get("execution_status", value.get("verdict"))),
                  assessment="identity_bound_only")
    proof_sections = sorted(k for k in (
        "work", "verification", "validation", "formal", "acceptance", "authorization", "deployment",
        "implementation", "changes", "checks", "owner_decision", "read_only_check", "engineering_delta"
    ) if isinstance(value.get(k), (Mapping, list)) and value[k])
    result["sections_present"] = proof_sections
    advertised = list(claims(value))
    looked_like_candidate = any(k in value for k in ("candidate", "candidate_commit", "product_commit"))
    scalar = "candidate" in value and not isinstance(value["candidate"], Mapping)
    if ((not advertised and looked_like_candidate) or (scalar and not scalar_candidate(value))
            or ("receipt" in value and checkpoint_path(value["receipt"]) != path)):
        result["assessment"] = "candidate_pin_missing_or_invalid"
        return result
    if proof_sections or advertised:
        result["assessment"] = "source_bound_report" if indexed else "needs_reconciliation"
    result["candidate_records"] = []
    for label, commit, branch in advertised:
        groups = [list(claims(node)) for node in scoped] + (
            [list(claims(current))] if current is not None else [])
        role = obj(value.get(label)).get("role")
        groups = [pins for pins in groups if pins]
        if not groups:
            binding = "not_indexed"
        else:
            compatible = all(any(pin[1] == commit and (
                                 pin[0] in ("candidate", "candidate_commit") and pin[2] == branch
                                 if scalar and label == "candidate"
                                 else not branch or not pin[2] or pin[2] == branch)
                                 for pin in pins if not isinstance(role, str) or pin[0] == role)
                             for pins in groups)
            binding = "matches_index" if compatible else "mismatch"
        commit_state = "unverified"
        if exists is not None and binding != "mismatch":
            commit_state = "resolved" if exists(commit) else "unavailable"
        result["candidate_records"].append(dict(
            field=label, commit=commit, recorded_branch=branch, binding=binding,
            commit_status=commit_state, branch_membership="not_verified"))
    if isinstance(result["status"], str) and re.search(r"(?<![a-z0-9])(?:COMPLETED|ACCEPTED|QUALIFIED|DEPLOYED)(?![a-z0-9])", result["status"], re.I):
        result["status_requires_evidence"] = True
    # Report only explicit gate facts with their original source. A reported
    # positive value is not a qualification; consumers need other evidence.
    for key in ("formal", "acceptance", "authorization", "deployment", "verification", "validation"):
        section = value.get(key)
        if isinstance(section, Mapping):
            values = {k: section[k] for k in sorted(section) if k in (
                "deployed", "qualified", "qualification", "independent_qualified", "accepted",
                "formal_acceptance", "formal_acceptance_delta", "new", "W07", "Q01", "R51",
                "OD02", "OD02_unused", "W08", "E03", "L2", "NC05", "Candidate",
                "owner_trial_authorized", "technical_admission_satisfied", "dispatch_count",
                "live_dispatch_count", "run_authorization_consumed", "live_run", "passed",
                "platform", "synthetic", "original_windows_rerun", "independent_rerun"
            ) and type(section[k]) in (str, bool, int)}
            if values:
                result.setdefault("reported_gates", {})[key] = values
    return result


def hard_holds(records, task):
    """Exact lane labels only; no NLP or broadened freeze semantics."""
    result = {}
    def add(lane, basis):
        result.setdefault(lane, []).append(basis)
    auth = obj(obj(task).get("owner_trial_authorization"))
    rt_limited = (auth.get("technical_admission_satisfied") is False
                  or auth.get("run_dispatched") is False)
    if rt_limited:
        add("OD02", "scoped_trial_admission_not_proven")
    for record in records:
        if not record.get("indexed") or record.get("assessment") != "source_bound_report":
            continue
        for section in obj(record.get("reported_gates")).values():
            if section.get("Q01") == "FROZEN":
                add("Q01", "explicit_frozen")
            if section.get("R51") == "PAUSED_ADMIN_BOOTSTRAP" or (
                    isinstance(record.get("task"), str) and record["task"] == obj(obj(task).get("parallel_wait")).get("task_id")
                    and section.get("deployed") is False):
                add("R51", "admin_bootstrap_pending")
            if section.get("OD02_unused") is True and section.get("technical_admission_satisfied") is not True:
                add("OD02", "unused_not_a_dispatch_grant")
            for lane in ("W08", "E03", "L2", "NC05", "Candidate"):
                if section.get(lane) is False:
                    add(lane, "no_transition_or_effect_recorded")
    return {key: sorted(set(bases)) for key, bases in sorted(result.items())}
