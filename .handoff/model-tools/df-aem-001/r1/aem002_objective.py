"""Bounded, source-bound receipt excerpts. These are reported facts, not grades."""
from __future__ import annotations

import hashlib
import json
import re

import aem002_delta as delta
import aem002_history as history


def _key(key):
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "_",
                  re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", key).casefold()).strip("_")


# Select data sections rather than dumping the entire document. Never infer
# a zero, a test pass, an authority, or an independent rerun from missing data.
_SECTIONS = set("""
    task task_id id status verdict execution_status goal objective task_goal scope
    task_scope execution_scope boundary boundaries authorization authorisation
    authority owner_scope_decision owner_trial_authorization permissions
    work actual_work performed work_done actions actions_taken engineering engineering_delta
    checks_performed measured_results contributions tasks_completed reported_work
    implementation implemented changes changes_made code_changes changed_files
    deliverables components tools assets checked_assets checks read_only_check
    evidence evidence_limits blockers remaining_blockers limitations errors
    failure failures initial_failures initial_failures_and_fixes first_failure
    defects fixes corrections remediation problem interruption
    tests test_results testing validation verification regression regressions
    resources resource_usage agents subagents resource_calls cost costs budget_used
    work_performed changes_applied outcomes defects_found verification_results
    acceptance formal formal_state formal_gate_delta formal_acceptance_delta
    formal_w07_acceptance_delta qualification deployment deployed qualified accepted
    product product_commit product_unchanged candidate dispatch_count live_dispatch_count
    dispatched run_dispatched run_authorization_consumed paid_calls source_commit
""".split())
_BRIEF = set("""
    work actual_work actions engineering_delta changes implementation deliverables
    verification validation regression tests test_results resources resource_usage
    authorization authorisation authority acceptance boundary formal formal_state
    failure failures defects remaining_blockers blockers dispatch_count
""".split())
# Deliberately field-based. An exact typed governance source or software file
# is not an old suggestion just because its filename mentions a prompt.
_DEFER = re.compile(
    r"(?:^|_)(?:self|cold|scor(?:e[sd]?|ing)|rating|grade|ratings|grades|marks|"
    r"critique|assessment|evaluations?|appraisal|disposition|interpretation|"
    r"recommend\w*|advice|suggest\w*|strategy|strategic|proposals?|next|future|"
    r"prompt[s]?|draft[s]?|handoff|resume|restore|roadmap|reference_answer|"
    r"answer_key|answer|proposed_action|verdict_basis|verifier_opinion|e14|e15)(?:_|$)|"
    r"评分|打分|自评|冷评|评价|建议|战略|下一轮|提示词|参考答案|复审意见"
)
# Public, fixed evidence only. Keep ordinary action descriptions containing
# terms like "prompt review" but defer explicit instructions and score labels.
_GUIDANCE = re.compile(
    r"(?:\b(?:next (?:step|task|round)|recommend(?:ation|ed|s)?|"
    r"(?:self|cold)[ _-]*(?:assessment|review|score)|reference answer|"
    r"(?:score|rating)\s*[:=]|should (?:build|implement|start|prioritize))\b|"
    r"下一轮|下一步|建议(?:优先|开展|实施|采用)|自评[：:]|冷评[：:]|参考答案)", re.I
)


def sanitize(value):
    """Remove mixed-in advisory fields recursively, retaining false and zero."""
    if isinstance(value, dict):
        result = {}
        for key, part in value.items():
            normalized = _key(key)
            if normalized in ("a", "prior", "e_14", "e_15") or _DEFER.search(normalized):
                # A fixed prompt locator is factual. Do not reveal the prompt body.
                if normalized in ("execution_prompt", "archived_prompt", "referenced_proposal") and isinstance(part, dict):
                    result[key] = {k: part[k] for k in ("path", "ref", "commit", "independently_revised", "sha256")
                                   if isinstance(part.get(k), (str, bool))}
                continue
            if isinstance(part, str) and _GUIDANCE.search(part):
                continue
            result[key] = sanitize(part)
        return result
    if isinstance(value, list):
        return [sanitize(v) for v in value if not (isinstance(v, str) and _GUIDANCE.search(v))]
    return value


def _project(doc, brief=False):
    """Keep original names; support spelling and casing variants without round rules."""
    projected = {}
    for key, value in doc.items():
        name = _key(key)
        if name == "contract" and not brief and isinstance(value, dict):
            value = {k: v for k, v in value.items() if _key(k) in (
                "scope", "profile", "version", "adopted", "qualification_decision_ready",
                "scope_decision_ready", "physical_ledger_amended")}
        elif name == "mapping" and not brief and isinstance(value, dict):
            value = {k: v for k, v in value.items() if _key(k) == "formal"}
        elif name.endswith("_candidate") and not brief and isinstance(value, dict):
            value = {k: v for k, v in value.items() if _key(k) in (
                "commit", "product_commit", "scope", "branch")}
        elif name not in (_BRIEF if brief else _SECTIONS):
            continue
        if name in ("product", "candidate") and isinstance(value, dict):
            value = {k: v for k, v in value.items() if _key(k) in (
                "commit", "product_commit", "scope", "branch")}
        if name in ("work", "actual_work") and isinstance(value, dict):
            value = dict(value)
            if isinstance(value.get("checked_catalog"), list):
                # Full URLs and Git blobs are already present under reusable_assets.
                value["checked_catalog"] = [{k: v for k, v in row.items() if k in ("tool","usage","capabilities")}
                                             for row in value["checked_catalog"] if isinstance(row, dict)]
        projected[key] = value
    return sanitize(projected)


def _bounded(doc, brief):
    # Drop whole over-budget records, never cut a negative qualifier in prose.
    fields, omitted = {}, []
    size = 3300 if brief else 12500
    for key, value in _project(doc, brief).items():
        cost = len(json.dumps({key:value}, ensure_ascii=False).encode())
        if cost <= size:
            fields[key] = value
            size -= cost
        else:
            omitted.append(key)
    return fields, omitted


def _previous(w07, current):
    by_round = {int(k[1:]): v for k,v in w07.items()
                if re.fullmatch(r"R\d{1,4}", k) and isinstance(v, dict)}
    ids = [n for n,v in by_round.items() if history._receipt_path(v.get("receipt")) == current]
    if len(ids) != 1:
        return
    for n in (ids[0]-1, ids[0]-2):
        row = by_round.get(n, {})
        main = history._receipt_path(row.get("receipt"))
        if not main:
            yield "R"+str(n), None
            continue
        yield "R"+str(n), main
        # A continued round can have a later bounded delivery of its own.
        suffix = history._receipt_path(row.get("post_adoption_receipt"))
        if suffix and suffix != main and suffix.rsplit("/", 1)[0] == main.rsplit("/", 1)[0]:
            yield "R"+str(n), suffix


def collect(manifest, bodies, linked, reads, head, w07, mode):
    """Enrich the existing current row; previous reports only in non-brief mode."""
    current = next((r for r in manifest if r["relation"] == "current_receipt"), None)
    if not current or current["path"] not in bodies:
        return []
    main = current["path"]
    rows = []
    seen = set()
    docs = {(head, p): body for p,body in bodies.items()}
    docs.update({(r["ref"],r["path"]): r["body"] for r in linked})
    def add(label, path):
        key = (head,path)
        row = {"relation":label, "ref":head, "path":path, "evidence":"unverified"}
        rows.append(row)
        if not path:
            return
        doc = docs.get(key)
        if doc is None:
            raw = reads.public(head,path,"previous_evaluation_receipt", role="receipt",
                               required="optional",claim="historical_contribution")
            if not raw:
                return
            doc = delta.obj(delta.strict_json(raw.lstrip("\ufeff")))
        pin = reads.manifest.get(key,{})
        if pin.get("status") != "fetched" or not pin.get("sha256"):
            return
        row["sha256"] = pin["sha256"]
        task = path.split("/")[-2]
        if not delta._identity(path,doc,task):
            row["evidence"] = "identity_mismatch"
            return
        row.update(task=task, evidence="archive_report_not_independent_verification")
        if pin["sha256"] in seen:
            row["same_sha256_as_prior_body"] = True
            return
        seen.add(pin["sha256"])
        fields, omitted = _bounded(doc, mode == "brief")
        if path == main:
            current["facts"].update(fields)
            row["fields_in"] = "receipts.current_receipt.facts"
        else:
            row["facts"] = fields
        if omitted:
            row["deferred_for_size"] = omitted
    add("current", main)
    if mode != "brief":
        for label,path in _previous(w07, main):
            add(label,path)
    return rows


def stage(expanded, role_map, restore):
    """Raw bodies remain byte-identical; mixed evidence is a labeled excerpt."""
    if restore:
        return expanded, []
    originals, excerpts, seen = {}, [], {}
    for key, text in expanded.items():
        role = role_map.get(key)
        if role in ("receipt", "owner_decision", "validation") and key.endswith(".json"):
            data = delta.strict_json(text.lstrip("\ufeff"))
            if role == "receipt":
                clean = _project(delta.obj(data))
            else:
                clean = sanitize(data)
                if role == "owner_decision" and isinstance(data,dict):
                    # Owner dispositions are authoritative, not model grades.
                    for field in ("interpretation","disposition"):
                        if isinstance(data.get(field),str) and not _GUIDANCE.search(data[field]):
                            clean[field] = data[field]
            if clean != data:
                digest = hashlib.sha256(text.encode()).hexdigest()
                if (role,digest) in seen:
                    seen[(role,digest)].setdefault("also_at", []).append(key)
                else:
                    seen[(role,digest)] = item = {"source":key,"sha256":digest,
                                                  "role":role,"excerpt":clean}
                    excerpts.append(item)
                continue
        originals[key] = text
    return originals, excerpts


def markdown(rows, excerpts):
    if not rows and not excerpts:
        return []
    lines = ["","## 工程评价依据（回执摘录）","",
             "以下为固定截面内的归档自述，非本次独立复验或授权。缺项未核实，不按零推算。"
             "历史回执按当时范围解读，不覆盖后续合法决议；同轮不同回执分列。"]
    for row in rows:
        lines.append(f"- {row['relation']} · {row['ref']}:{row.get('path') or '未登记'} · "
                     f"SHA-256 {row.get('sha256','unverified')} · {row['evidence']}")
        if row.get("deferred_for_size"):
            lines.append("  超限未展开：" + ", ".join(row["deferred_for_size"]))
        if row.get("facts"):
            lines.extend(["", "~~~json", json.dumps(row["facts"], ensure_ascii=False, indent=2), "~~~", ""])
    for item in excerpts:
        lines.extend(["", f"### 节选，非全文：{item['source']} · 原件 SHA-256 {item['sha256']}",
                      "", "~~~json", json.dumps(item["excerpt"], ensure_ascii=False, indent=2), "~~~"])
        for pin in item.get("also_at", []):
            lines.append("同一原件另见：" + pin)
    return lines
