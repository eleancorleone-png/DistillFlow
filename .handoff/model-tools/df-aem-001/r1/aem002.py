"""DF-AEM-002: fixed evidence for DF-PROMPT-WORKFLOW-001 (Python 3.10+)."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import os
import tempfile
import subprocess
from urllib.parse import quote, unquote, urlsplit
import sys

import nav
import strategy
import aem002_delta as delta
import aem002_evidence as evidence
import aem002_history as history
import aem002_pending as continuity
import aem002_authority as authority
import aem002_objective as objective
try:
    import aem002_governance as governance
except ModuleNotFoundError as exc:
    if exc.name != "aem002_governance":
        raise
    governance = None

ROOT = ".handoff/"
URL = "https://github.com/" + nav.REPO
ID = re.compile(r"[A-Za-z0-9_-]{1,160}\Z")
PRIVATE_HASH = re.compile(r"[a-f0-9]{64}\Z")
HISTORY_LIMIT = 12
RECORD_LIMIT = 30
SOURCE_LIMIT = 20
KNOWN = (
    "governance/prompt-workflow/README.md",
    "model-tools/v1/source/df_tool_registry/README.md",
    "model-tools/df-aem-001/r1/README.md",
)
PRIVATE = evidence.PRIVATE
FACT_FIELDS = (
    "task", "task_id", "status", "formal_gate_delta", "formal_acceptance_delta",
    "formal_W07_acceptance_delta", "qualification", "deployed", "qualified",
    "accepted", "contract_adopted", "OD02_consumed", "withdrawn",
    "execution_status", "run_dispatched", "physical_measurement", "synthetic",
    "interruption", "scope", "implementation", "failure", "first_failure",
    "failures", "remaining_blockers", "blockers",
)
BOUND_NESTED = {
    "candidate": ("commit", "branch", "product_commit", "product_branch"),
    "verification": ("platform", "passed", "synthetic", "independent_rerun", "original_windows_rerun", "live_run", "baseline", "log"),
    "formal": ("accepted", "qualification", "formal_acceptance_delta", "history", "NC05", "Candidate", "R51", "OD02_unused", "W07", "Q01"),
    "execution_prompt": ("ref", "path", "independently_revised"),
    "actual_work": ("external","local_post","system_verifier_sha256","new_model_real_runs","paid_calls","qualified_live_role_runs","public_only"),
    "qualification": ("decision","candidate_role_separation","actual_external_revocation_verified","irreducible","truth","plan_binding_limit"),
    "owner_trial_authorization": ("id", "owner_trial_authorized", "technical_admission_satisfied", "run_dispatched", "state"),
    "parallel_wait": ("task_id", "state", "receipt"),
}


def signature(raw):
    return hashlib.sha256(raw).hexdigest()


def refpath(ref, path):
    strategy.pin(ref)
    if (not isinstance(path, str) or len(path) > 400 or path.startswith("/")
            or "\\" in path or any(p in ("", ".", "..") for p in path.split("/"))
            or any(ord(c) < 32 for c in path)):
        raise ValueError("invalid repository path")
    return ref, path


def rel(path):
    return path if path.startswith(ROOT) else ROOT + path


def link(ref, path):
    refpath(ref, path)
    return f"{URL}/blob/{ref}/{quote(path, safe='/')}"


class Reads:
    """One cache per fixed acquisition. Remote head is never cached."""
    def __init__(self, transport):
        self.transport = transport
        self.cache = {}
        self.manifest = {}
        self.calls = self.bytes = self.cache_hits = 0
        self.unique_payloads = {}

    def get(self, url):
        mutable = url.endswith("/git/ref/heads/" + strategy.BRANCH) or url.endswith("git/ref/heads/" + strategy.BRANCH)
        if not mutable and url in self.cache:
            self.cache_hits += 1
            value = self.cache[url]
            if isinstance(value, Exception):
                raise value
            return value
        self.calls += 1
        try:
            value = self.transport(url)
            if not isinstance(value, bytes) or len(value) > 2_000_000:
                raise ValueError("unexpected size")
        except (OSError, ValueError) as exc:
            if not mutable:
                self.cache[url] = exc
            raise
        self.bytes += len(value)
        self.unique_payloads[url] = len(value)
        if not mutable:
            self.cache[url] = value
        return value

    def public(self, ref, path, reason, *, role=None, required=None, claim=None, expected=None, **scope):
        key = refpath(ref, path)
        self.index(ref,path,reason,role=role,required=required,claim=claim,**scope)
        row=self.manifest[key]
        if PRIVATE.search(path):
            row.update(status="withheld",read_range="none")
            return None
        try:
            raw=self.get(strategy.RAW+ref+"/"+quote(path,safe="/"))
        except (OSError, ValueError) as exc:
            row.update(status="unavailable",error=type(exc).__name__,read_range="none")
            return None
        try:
            text=raw.decode("utf-8")
            if not text.strip():
                raise ValueError("empty")
            if path.endswith(".json"):
                delta.strict_json(text.lstrip("\ufeff"))
        except ValueError as exc:
            row.update(status="invalid_content",error=type(exc).__name__,read_range="full",sha256=signature(raw),bytes=len(raw))
            return None
        pins={**row.get("expected_digests",{}), **(expected or {})}
        status="fetched" if evidence.check_hash(raw,pins) else "digest_mismatch"
        if row.get("status") in ("task_mismatch","digest_mismatch"):
            status=row["status"]
        row.update(status=status,bytes=len(raw),sha256=signature(raw),read_range="full")
        if pins:
            row["expected_digests"]=pins
        return text if status=="fetched" else None

    def index(self, ref, path, reason, *, role=None, required=None, claim=None, **extras):
        key=refpath(ref,path)
        row=self.manifest.setdefault(key,{"ref":ref,"path":path,"url":link(ref,path),"status":"indexed_not_read",
            "access":"public_repository","read_range":"none","relations":[],"claims":[]})
        row.update(extras)
        row["role"]=evidence.role_for(path,role or row.get("role"))
        row["requirement"]=evidence.requirement(row.get("requirement"),required or ("deferred" if row["role"] in evidence.STAGED else "optional"))
        if claim and claim not in row["claims"]:
            row["claims"].append(claim)
        if reason not in row["relations"]:
            row["relations"].append(reason)


def obj(text):
    try:
        value = delta.strict_json(text.lstrip("\ufeff")) if text else {}
        return value if isinstance(value, dict) else {}
    except ValueError:
        return {}


def slim_record(body):
    out = {k: body[k] for k in FACT_FIELDS if k in body}
    for name, fields in BOUND_NESTED.items():
        if isinstance(body.get(name), dict):
            out[name] = {k: body[name][k] for k in fields if k in body[name]}
    return objective.sanitize(out)


def task_history(container, current_id, receipts):
    """Use explicit W07 Rnn records and asset mentions, not a recursive tree crawl."""
    def basis(text):
        return set(re.findall(r"(?<![\w])(?:Q0[1-4](?:-RT|-FILE)?|R[0-9]{2,3}|FILE|ETW|013-P1)\b",
                              text, flags=re.I))
    units = {m.upper() for m in basis(current_id)}
    for record in receipts:
        text = json.dumps(record.get("facts", {}), ensure_ascii=False)
        # Round numbers are explicit backlinks, not broad popularity signals.
        units.update(m.upper() for m in basis(text[:6000]))
    choices = []
    for key, v in container.items():
        if not re.fullmatch(r"R\d{2,3}", key) or not isinstance(v, dict):
            continue
        p = v.get("receipt")
        if not isinstance(p, str):
            continue
        words = {m.upper() for m in basis(p + " " + str(v.get("state", "")))}
        # Later facts cannot enter a pinned historical analysis.
        score = (key.upper() in units) * 4 + len(words & units)
        if score:
            choices.append((-score, -int(key[1:]), p))
    return [p for _, _, p in sorted(choices)[:HISTORY_LIMIT]]


def make_packet(*, at=None, base=None, mode="brief", expand=(), read=strategy.get,
                private_paths=None, include_governance=True):
    if mode not in ("brief", "full", "compare"):
        raise ValueError("unknown mode")
    reads = Reads(read)
    head = strategy.pin(at) if at else strategy.remote_head(reads.get)
    restore = mode == "compare"
    base_origin="caller" if base else "archived_navigation"
    previous, pending_paths, inherited_error = continuity.publication(reads, head, base)
    if previous and not base:
        base=previous["coverage_commit"]
        base_origin="verified_packet_coverage"
    prev = strategy.packet(head, base=base, reveal=restore, full=restore, read=reads.get,
                           pending_paths=pending_paths)
    s = obj(reads.public(head, ROOT+"STATE.json", "current_state",role="navigation",required="required",claim="current_task"))
    n = obj(reads.public(head, ROOT+"NEXT_TASK.json", "current_handoff",role="navigation",required="required",claim="current_task"))
    agents=reads.public(head, ROOT+"AGENTS.md", "authority_index",role="navigation",required="required",claim="governance")
    stage_pins=set(strategy.policy_links(agents or "").values())
    task = delta.obj(s.get("current_task"))
    current_origin="state"
    if not task and not s and delta.obj(n.get("current_w07_personal")):
        task=delta.obj(n["current_w07_personal"])
        current_origin="provisional_next_task_state_unavailable"
    global_state=delta.obj(s.get("global_state"))
    w07=delta.obj(global_state.get("w07"))
    baseline=delta.obj(global_state.get("baseline"))
    manifest = []
    strategy_receipts = {r["path"]:r for r in prev.get("receipt_records",[]) if isinstance(r,dict) and "path" in r}
    bodies = {}
    recorded = set()
    current_id = task.get("task_id", "")
    issues = list(prev.get("conflicts", []))
    diagnostics=[]
    receipt_continuity=continuity.merge(previous,inherited_error,prev,reads,s,n,diagnostics)
    gaps = list(prev.get("gaps", []))

    def receipt(path, reason, expected=None):
        if not isinstance(path, str):
            return
        path = rel(path)
        chunks = path.split("/")
        if (len(chunks) != 4 or chunks[:2] != [".handoff", "checkpoints"] or
                not ID.fullmatch(chunks[2]) or not path.endswith(".json")):
            return
        if path in recorded or len(recorded) >= RECORD_LIMIT:
            return
        recorded.add(path)
        required="required" if reason=="current_receipt" else "conditional" if reason=="delta_receipt" else "optional"
        prior_bound = strategy_receipts.get(path)
        typed = (isinstance(prior_bound, dict) and
                 prior_bound.get("assessment") == "historical_preparation_diagnostic")
        text = reads.public(head,path,reason,role="receipt",required=required,
                            claim="historical_preparation_diagnostic" if typed else "execution_receipt",
                            task_id=expected)
        doc = obj(text)
        bound = prior_bound or delta.receipt_record(path,head,doc,expected=expected)
        datum=reads.manifest[(head,path)]
        if typed:
            checked = delta.historical_preparation_diagnostic(
                path, head, text.encode("utf-8") if isinstance(text, str) else None,
                discovered=reason == "delta_receipt", expected=expected)
            if (checked is None or datum.get("status") != "fetched"
                    or datum.get("sha256") != checked["source_sha256"]
                    or bound != dict(checked, role="discovered")):
                # No exemption if source/selection/diagnostic representation does not match.
                bound = delta.receipt_record(path,head,doc,expected=expected)
                if bound["assessment"] != "task_mismatch_or_missing":
                    bound = dict(bound, assessment="task_mismatch_or_missing")
        actual=bound.get("task")
        assessment=bound.get("assessment")
        if assessment in ("source_bound_report","needs_reconciliation","identity_bound_only"):
            bodies[path]=doc
        if assessment in ("task_mismatch_or_missing","candidate_pin_missing_or_invalid"):
            datum["status"]="task_mismatch" if assessment=="task_mismatch_or_missing" else "invalid_content"
            issues.append("invalid_receipt:"+path)
        elif not doc and datum["status"]=="fetched":
            datum["status"]="invalid_content"
        manifest.append(dict(path=path,ref=head,relation=reason,task=actual,assessment=assessment,
                             facts=slim_record(doc) if path in bodies else {}))
        if assessment == "historical_preparation_diagnostic":
            manifest[-1]["diagnostic"] = dict(status=bound["status"], schema=bound["diagnostic_schema"],
                                               source_sha256=bound["source_sha256"], execution_authorized=False)

    receipt(task.get("receipt"), "current_receipt", current_id)
    parallel = task.get("parallel_wait", {})
    if isinstance(parallel, dict):
        receipt(parallel.get("receipt"), "parallel_wait", parallel.get("task_id"))
    for sub in ("owner_trial_authorization", "owner_scope_decision"):
        decision = task.get(sub, {})
        if isinstance(decision, dict) and isinstance(decision.get("record"), str):
            p = rel(decision["record"])
            if p.startswith(ROOT+"checkpoints/"):
                d=reads.public(head,p,"owner_decision:"+sub,role="owner_decision",
                    required="required",claim="run_authorization" if "trial" in sub else "contract_scope",
                    scope_id="Q03-RT" if "Q03-RT" in p else None,
                    effect="dispatch" if "trial" in sub else "scope_adoption")
                if d and isinstance(decision.get("id"),str):
                    rec=obj(d)
                    pins={rec.get(k) for k in ("id","decision_id","authorization_id") if isinstance(rec.get(k),str)}
                    if pins and decision["id"] not in pins:
                        reads.manifest[(head,p)]["status"]="task_mismatch"
    for row in prev.get("receipt_records", prev.get("other_receipts", [])):
        if isinstance(row, dict) and row.get("change") not in ("removed", "deleted"):
            receipt(row.get("path"), "delta_receipt")
    for p in task_history(w07, current_id if isinstance(current_id,str) else "", manifest):
        receipt(p, "linked_history")
    linked = 0
    for source, body in bodies.items():
        for section in ("verification","validation","integration","cold_review","independent_review","contract"):
            value = body.get(section)
            if not isinstance(value,dict):
                continue
            for name, record in value.items():
                if linked >= SOURCE_LIMIT or not isinstance(record,dict):
                    continue
                rev, p = record.get("ref",record.get("commit")), record.get("path")
                if (not isinstance(p,str) or not p.startswith(ROOT) or PRIVATE.search(p) or evidence.role_for(p) in evidence.STAGED
                        or not isinstance(rev,str) or not re.fullmatch(r"[a-f0-9]{40}",rev)):
                    continue
                try:
                    reads.index(rev,p,"receipt_artifact",role="validation",required="deferred",claim="validation_receipt")
                    if mode != "brief" or name in ("log","result"):
                        reads.public(rev,p,"receipt_artifact",role="validation",
                            required="required" if source==rel(task.get("receipt") or "missing") else "optional",
                            claim="validation_receipt",task_id=body.get("task",body.get("task_id")),
                            expected={key:record[key] for key in ("sha256","git_blob") if key in record})
                    linked += 1
                except ValueError:
                    issues.append("invalid_evidence_path:"+source)
    assets = []
    for relation, document in bodies.items():
        work = document.get("work")
        rows = work.get("checked_catalog", []) if isinstance(work,dict) else []
        for row in rows if isinstance(rows,list) else []:
            if not isinstance(row,dict) or len(assets) >= SOURCE_LIMIT:
                continue
            path, blob = row.get("path"),row.get("git_blob")
            if not (isinstance(path,str) and path.startswith(ROOT+"model-tools/v1/source/df_tool_registry/catalog/")
                    and path.endswith(".tool.json") and isinstance(blob,str) and re.fullmatch(r"[a-f0-9]{40}",blob)):
                continue
            reads.index(head,path,"recorded_reusable_asset",role="tool_registry",required="optional",claim="asset_reuse",recorded_git_blob=blob)
            raw_text=reads.public(head,path,"recorded_reusable_asset",expected={"git_blob":blob})
            raw=raw_text.encode("utf-8") if raw_text is not None else None
            matched=raw is not None and hashlib.sha1(f"blob {len(raw)}".encode()+b"\0"+raw).hexdigest()==blob
            assets.append(dict(ref=head,path=path,via=relation,git_blob=blob,blob_matches=matched,tool=row.get("tool"),
                               usage_recorded=row.get("usage"),authority_inferred=False))
            if not matched:
                gaps.append("recorded_asset_not_verified:"+path)
    for p in KNOWN:
        reads.index(head, ROOT+p, "tool_or_workflow",role="navigation",required="optional")
        if mode != "brief":
            reads.public(head, ROOT+p, "tool_or_workflow")
    gov = None
    if governance and include_governance:
        def reader(ref, path):
            is_authority = (ref,path) in stage_pins
            role="governance" if is_authority else "authority_mirror" if path in governance.POLICIES.values() else "navigation"
            value=reads.public(ref,path,"governance_authority",role=role,
                required="required" if is_authority else "optional",claim="governance")
            if value is None:
                raise FileNotFoundError(path)
            return value
        gov = governance.audit(reader, head)
    elif include_governance:
        gaps.append("governance_module")
    for row in prev.get("read_manifest", []):
        if (isinstance(row, dict) and isinstance(row.get("path"), str)
                and isinstance(row.get("ref"), str)):
            reads.index(row["ref"], row["path"], "strategy", **{
                dst: row[src] for src, dst in (
                    ("status","status"), ("sha256","sha256"), ("size","bytes"),
                ) if src in row and (row["ref"],row["path"]) not in reads.manifest
            }, **({"read_range":"full"} if row.get("status")=="fetched" and (row["ref"],row["path"]) not in reads.manifest else {}))
    expanded_history=history.collect_history(head,s,task,bodies,reads,mode)
    candidates=expanded_history["candidates"]
    for c in candidates:
        if c["commit_status"]!="object_verified":
            diagnostics.append(evidence.diagnostic("candidate_commit_unverified","blocking","product_implementation",
                                                   ref=c["ref"],path=c.get("via"),status=c["commit_status"],task_id=current_id))
    gaps.extend(expanded_history["gaps"])
    issues.extend(expanded_history["conflicts"])
    present={(m["ref"],m["path"]) for m in manifest}
    for row in expanded_history["receipts"]:
        k=row["ref"],row["path"]
        if k not in present:
            d=row["body"]
            present.add(k)
            manifest.append(dict(ref=k[0],path=k[1],relation=row["relation"],assessment="source_bound_report",
                                 task=d.get("task",d.get("task_id",d.get("id"))),facts=slim_record(d)))
    objective_rows=objective.collect(manifest,bodies,expanded_history["receipts"],reads,head,w07,mode)
    authority_result=authority.audit(reads, head, s, n, bodies, previous)
    diagnostics.extend(authority_result["diagnostics"])
    affected_receipts={(d.get("ref"),d.get("path")) for d in authority_result["diagnostics"]}
    for row in manifest:
        if (row["ref"],row["path"]) in affected_receipts:
            row["authority_status"]="REPORTED_VALUES_CONFLICT_OR_UNVERIFIED"
    current_facts=slim_record(task)
    completed=objective.sanitize(prev.get("completed_record",{}))
    gate_records=dict(prev.get("gate_records",{}))
    for key in authority_result["held"]:
        result={"status":"HOLD","source_values_unresolved":True}
        if key in current_facts or key in task:
            current_facts[key]=result
        if key in completed:
            completed[key]=result
        if key=="owner_trial_authorization":
            gate_records["OD02"]=sorted(set(gate_records.get("OD02",[])) | {"authorization_source_conflict_or_unverified"})
    gate_records=authority.project_gates(gate_records,authority_result)
    private = {}
    for k in ("prd","plan"):
        pinned = delta.obj(baseline.get(k)).get("sha256")
        private[k] = dict(expected_sha256=pinned, status="external_authorized_source_required", embedded=False)
        if private_paths and k in private_paths:
            try:
                with Path(private_paths[k]).open("rb") as f:
                    raw = f.read(2_000_001)
                if len(raw)>2_000_000 or not PRIVATE_HASH.fullmatch(pinned or ""):
                    raise ValueError("missing expected hash or oversized document")
                private[k]["status"] = "verified_locally_not_embedded" if signature(raw) == pinned else "sha256_mismatch"
            except (OSError, ValueError):
                private[k]["status"] = "unavailable_or_pin_missing"
    expanded={}
    for item in expand:
        rev,p=item.split(":",1)
        row=reads.manifest.get((rev,p))
        if not row or (not restore and row["role"] not in evidence.EXPANDABLE):
            raise ValueError("expansion requires a typed manifest source; unclassified, advice and navigation need compare")
        data=reads.public(rev,p,"explicit_expansion",required="required",claim="requested_original")
        if data:
            expanded[rev+":"+p]=data
    if restore:
        if prev.get("prior_advice"):
            p=delta.checkpoint_path(delta.obj(task.get("conditional_handoff")).get("path"))
            if p:
                expanded[head+":"+p]=prev["prior_advice"]
        for row in prev.get("prompt_records",[]):
            if row.get("text"):
                expanded[row["ref"]+":"+row["path"]]=row["text"]
    if mode in ("full","compare"):
        for (ref,p),row in sorted(reads.manifest.items()):
            if row["role"] in evidence.FULL and row.get("status")=="fetched":
                good=reads.public(ref,p,"full")
                if good:
                    expanded[ref+":"+p]=good
    role_map={ref+":"+p:row["role"] for (ref,p),row in reads.manifest.items()}
    expanded,excerpts=objective.stage(expanded,role_map,restore)
    expanded,aliases=evidence.unique_originals(expanded,role_map)
    if current_origin!="state":
        diagnostics.append(evidence.diagnostic("current_task_provisional","blocking","current_task",
            ref=head,path=ROOT+"STATE.json",status=current_origin,task_id=current_id))
    if gov and gov.get("blocking"):
        issues.append("governance_authority_hold")
    if gov:
        for check in gov.get("checks",[]):
            sev=check["severity"]
            code=check["code"]
            if sev=="needs_sync":
                issues.append("governance_needs_sync:"+str(check.get("clause","?")))
            diagnostics.append(evidence.diagnostic(code,{"needs_sync":"needs_sync","unverified":"advisory","blocking":"blocking"}.get(sev,"advisory"),
                "governance",ref=check.get("ref",head),path=check.get("path"),status=sev))
    for key,row in private.items():
        if row["status"] in ("unavailable_or_pin_missing","sha256_mismatch"):
            diagnostics.append(evidence.diagnostic("private_original_unverified","blocking",key,status=row["status"]))
        elif row["status"]=="external_authorized_source_required":
            diagnostics.append(evidence.diagnostic("private_original_requires_authorized_access","deferred",key,status=row["status"]))
    if not at:
        try:
            after = strategy.remote_head(reads.get)
            freshness = "live_confirmed" if head == after else "head_moved"
        except (OSError, ValueError, KeyError):
            after, freshness = None, "head_recheck_unavailable"
        if freshness != "live_confirmed":
            issues.append(freshness)
    else:
        after, freshness = None, "fixed_historical_or_explicit"
    all_sources = [reads.manifest[key] for key in sorted(reads.manifest)]
    diagnostics.extend(evidence.diagnose_sources(all_sources))
    for d in diagnostics:
        if d["severity"]=="blocking":
            gaps.append(d["code"]+":"+str(d.get("path") or d["claim"]))
        elif d["severity"]=="conflict":
            issues.append(d["code"]+":"+str(d.get("path") or d["claim"]))
    return dict(schema="DF-AEM-002/1.0", repository=nav.REPO, head=head, later_head=after,
                base=prev.get("base"), base_origin=base_origin, freshness=freshness, phase="compare" if restore else "independent_first",
                execution_authorized=False, current=current_facts, scope_facts=objective.sanitize(w07.get("personal", {})), reusable_assets=assets, current_origin=current_origin,
                authority_checks=authority_result["checks"],objective_receipts=objective_rows,staged_excerpts=excerpts,
                historical_limits=objective.sanitize(w07.get("legacy", {})), receipts=manifest, candidates=candidates,
                history_traversal={k:expanded_history[k] for k in (("sources","notices","limits","anchor") if mode!="brief" else ("notices","limits","anchor"))},
                private_sources=private, governance=gov, delta=dict(status=prev.get("delta_status"),
                    records=prev.get("changed_records", prev.get("changed", []))),
                # Keep the Workflow checker compatible with strategy transport output.
                read_manifest=all_sources, conflicts=sorted(set(issues)), gaps=sorted(set(gaps)),
                diagnostics=diagnostics, original_aliases=aliases,
                gate_records=gate_records, receipt_records=prev.get("receipt_records",[]),
                receipt_continuity=receipt_continuity, other_receipts=prev.get("other_receipts",[]), completed_record=completed,
                prompt_records=[{k:v for k,v in r.items() if k!="text"} for r in prev.get("prompt_records",[])],
                prompt_bindings=prev.get("prompt_bindings",[]), delta_status=prev.get("delta_status"),
                snapshot_mode="fixed" if at else "live_pinned", live_rechecked=freshness=="live_confirmed",
                coverage=dict(dynamic_linked_history_max=HISTORY_LIMIT, receipt_max=RECORD_LIMIT,
                              source_max=SOURCE_LIMIT, arbitrary_branches_scanned=False,
                              full_history_claimed=False, advice_revealed=restore,
                              note="Existence and association do not establish deployment, qualification, acceptance, or authority."),
                measurements=dict(requests=reads.calls, response_bytes=reads.bytes,
                                  cached_reads=reads.cache_hits, unique_read_urls=len(reads.unique_payloads),
                                  model_token_usage=None), originals=expanded)


def wire_json(packet, *, brief=False):
    return json.dumps(packet,ensure_ascii=False,indent=None if brief else 2,
                      separators=(",",":") if brief else None,allow_nan=False)+"\n"


def markdown(packet):
    q = packet
    h = q["head"]
    lines = ["# DF-AEM-002 · 工程事实包", "",
             f"- 固定事实截面：[{h}]({URL}/commit/{h})",
             f"- 新鲜度：{q['freshness']}；增量：{q['delta']['status']}；阶段：{q['phase']}",
             "- 这是证据，不是建议或运行授权。用作当前材料前核对 dev-handoff 的 STATE/NEXT_TASK。",
             "", "## 当前状态与相关回执", "", "```json",
             json.dumps(q["current"], ensure_ascii=False, indent=2), "```"]
    if any(row.get("status")=="UNKNOWN/HOLD" for row in q.get("authority_checks",{}).values()):
        lines.extend(["","**授权核验存在 HOLD：**以下相关归档报告保留为原来源的自述，不可作为当前授权。",""])
    for row in q["receipts"][:12]:
        facts = row["facts"]
        if row["assessment"] in ("source_bound_report","needs_reconciliation","identity_bound_only"):
            # Keep current receipt facts prominent; historical rows remain concise.
            if row["relation"] == "current_receipt":
                lines.extend(["", "### 当前工程回执（归档自述）", "", row.get("authority_status",""), "```json",
                    json.dumps(facts, ensure_ascii=False,indent=2),"```"])
            else:
                lines.append(f"- [{row['task']}]({link(row['ref'],row['path'])}) · {facts.get('status','见原文')} ({row['relation']})")
        else:
            lines.append(f"- [{row['path']}]({link(row['ref'],row['path'])}) · {row['assessment']}")
    lines.extend(objective.markdown(q.get("objective_receipts",[]),q.get("staged_excerpts",[])))
    if q.get("authority_checks"):
        lines.extend(["","## 授权状态交叉核验","", "内容一致不代表执行授权；只认可已绑定来源。"])
        checks=q["authority_checks"]
        for label,row in checks.items() if isinstance(checks,dict) else enumerate(checks):
            lines.append(f"- {label} · " + json.dumps(row,ensure_ascii=False,separators=(",",":")))
    continuity = q.get("receipt_continuity", {})
    for kind,title in (("pending","待对账（发布覆盖不等于完成对账）"),("reconciled","本次已登记（不等于验收）")):
        if continuity.get(kind):
            lines.extend(["", "## "+title, ""])
            for row in continuity[kind]:
                lines.append(f"- [{row['task']}]({link(row['ref'],row['path'])}) · SHA-256 {row['sha256']}")
    lines.extend(["","## 增量（最多展示二十条；JSON 保留采集结果）",""])
    for d in q["delta"]["records"][:20]:
        if isinstance(d,dict):
            p=d.get("path")
            if p:
                lines.append(f"- {d.get('change')}: `{p}`"+(f" ← `{d['previous_path']}`" if d.get("previous_path") else ""))
    lines.extend(["", "## 工程候选", ""])
    for c in q["candidates"]:
        lines.append(f"- [{c['ref'][:8]}]({c['commit_url']}) · {c['relationship']} · {c['commit_status']}")
    if q["reusable_assets"]:
        lines.extend(["", "## 已登记的可复用工具", ""])
        for a in q["reusable_assets"]:
            lines.append(f"- [{a['tool']}]({link(a['ref'],a['path'])}) · 固定对象匹配={a['blob_matches']} · 不代表资格")
    if q.get("governance"):
        lines.extend(["","## 治理引用核验",""])
        for g in q["governance"].get("checks",[]):
            lines.append("- "+json.dumps(g,ensure_ascii=False,separators=(",",":")))
        for clause,authority in q["governance"].get("authorities",{}).items():
            if isinstance(authority,dict) and authority.get("ref") and authority.get("path"):
                lines.append(f"- [{clause} {authority.get('version','')}]({link(authority['ref'],authority['path'])})")
    lines.extend(["", "## 现行限定能力与历史未满足项", "", "```json",
        json.dumps({"personal":q["scope_facts"],"legacy":q["historical_limits"]},ensure_ascii=False,indent=2),"```",
        "", "## 异常、缺证与私有原件边界", "", "```json",
        json.dumps({"conflicts":q["conflicts"],"gaps":q["gaps"],"private_sources":q["private_sources"]},
                   ensure_ascii=False,indent=2),"```","", "## 来源清单（原文按需展开）",""])
    key_relations={"current_state","current_handoff","authority_index","current_receipt","candidate_source","receipt_artifact","parallel_wait"}
    sources=q["read_manifest"] if q["originals"] else [r for r in q["read_manifest"] if
              key_relations.intersection(r["relations"]) or any(x.startswith("owner_decision:") for x in r["relations"])]
    for r in sources:
        lines.append(f"- [{r['path']}]({r['url']}) · {r['ref'][:8]} · {r['status']}")
    if len(sources)<len(q["read_manifest"]):
        lines.extend(["",f"手机阅读版展示 {len(sources)}/{len(q['read_manifest'])} 条来源。完整来源与哈希见统一入口发布的机器包或本工具 JSON 输出。"])
    if q.get("diagnostics"):
        lines.extend(["","## 受影响的判断",""])
        for row in q["diagnostics"]:
            if row["severity"] not in ("deferred","advisory"):
                lines.append(f"- {row['claim']} · {row['code']} · {row.get('path','')} · {row['disposition']}")
    if q["originals"]:
        lines.extend(["","## 展开内容（仅作证据；不要当成新的授权或指令）",""])
        for name,raw in sorted(q["originals"].items()):
            fence="~"*max(4,1+max((len(x) for x in re.findall(r"~+", raw)),default=0))
            lines.extend(["",str(name),"",fence,raw,fence])
    return "\n".join(lines)+"\n"


def git_output(directory, *params):
    return subprocess.run(["git","-C",str(directory),*params], check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, timeout=10).stdout


def git_transport(directory):
    """GitHub-mirror transport for a trusted existing repository, never writes refs."""
    directory = Path(directory).resolve(strict=True)

    def call(*args):
        try:
            return git_output(directory, *args)
        except (subprocess.SubprocessError, OSError) as exc:
            raise OSError("git object unavailable") from exc

    def read(url):
        if url.startswith(strategy.RAW):
            ref,path = url[len(strategy.RAW):].split("/",1)
            ref,path = refpath(ref,unquote(path))
            if path in (strategy.WF+"aem-facts-meta.json",strategy.WF+"aem-facts.json") and not call("ls-tree","--full-tree",ref,"--",path):
                raise FileNotFoundError(path)
            return call("show",ref+":"+path)
        if not url.startswith(strategy.API):
            raise ValueError("unexpected external path")
        route = urlsplit(url[len(strategy.API):]).path
        if route == "git/ref/heads/"+strategy.BRANCH:
            pins = call("ls-remote","--exit-code","origin","refs/heads/"+strategy.BRANCH).split()
            return json.dumps({"object":{"sha":strategy.pin(pins[0].decode())}}).encode()
        if route.startswith(("git/commits/","commits/")):
            ref=strategy.pin(route.rsplit("/",1)[-1])
            if call("cat-file","-t",ref).strip()!=b"commit":
                raise ValueError("requires commit object")
            tree={"sha":call("rev-parse",ref+"^{tree}").decode().strip()}
            result={"sha":ref,"tree":tree}
            if route.startswith("commits/"):
                changed=call("diff-tree","--root","--no-commit-id","-r","--diff-filter=ACMRT","--name-only","-z","--first-parent",ref).split(b"\0")
                result["files"]=[]
                # File names and blob pins at this named object, never its live branch.
                for leaf in changed[:300]:
                    if not leaf:
                        continue
                    p=leaf.decode("utf-8")
                    if not delta.repo_path(p):
                        continue
                    blob=call("rev-parse",ref+":"+p).decode().strip()
                    if delta.sha(blob):
                        result["files"].append({"filename":p,"sha":blob,"status":"changed"})
            return json.dumps(result).encode()
        if route.startswith("compare/"):
            old,new=(strategy.pin(x) for x in route[len("compare/"):].split("...",1))
            merge = call("merge-base",old,new).decode().strip()
            status = "identical" if old==new else "ahead" if old==merge else "behind" if new==merge else "diverged"
            raw = call("diff","--name-status","-M","-z",old,new,"--").decode("utf-8").strip("\0").split("\0")
            names = {"A":"added","M":"modified","D":"removed","R":"renamed","C":"copied","T":"changed","U":"changed"}
            files=[]
            i=0
            while i<len(raw) and raw[i]:
                op,n=raw[i][0],raw[i+1]; i+=2
                row={"filename":n,"status":names.get(op,"changed")}
                if op in ("R","C"):
                    row.update(previous_filename=n,filename=raw[i]); i+=1
                files.append(row)
            return json.dumps(dict(status=status,merge_base_commit={"sha":merge},
                                   files=files[:300],too_large=len(files)>=300)).encode()
        raise OSError("route not supported by Git mirror")

    return read


def apply_worktree(worktree, expected, plan, remote_head):
    """Apply only the reviewed STATE mirror diff to a clean trusted worktree."""
    path = Path(worktree).resolve(strict=True)
    actual_root=Path(git_output(path,"rev-parse","--show-toplevel").decode().strip()).resolve()
    if path != actual_root or plan.get("status") != "READY_FOR_REVIEWED_CAS":
        raise ValueError("no applicable plan at the supplied clean worktree root")
    target=path/ROOT/"STATE.json"
    if target.resolve() != target or not target.is_file():
        raise ValueError("STATE must be an ordinary tracked file")
    before=target.read_bytes()
    digest=plan.get("expected_sha256")
    def recheck():
        if (remote_head()!=expected or git_output(path,"rev-parse","HEAD").strip().decode()!=expected
            or git_output(path,"status","--porcelain","--",ROOT+"STATE.json")
            or signature(target.read_bytes())!=digest):
            raise ValueError("HEAD moved or STATE changed; no apply")
    if signature(before)!=digest:
        raise ValueError("STATE bytes differ")
    recheck()
    fd,name=tempfile.mkstemp(prefix=".STATE-aem002-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as fp:
            fp.write(plan["updated_text"].encode("utf-8"))
            fp.flush()
            os.fsync(fp.fileno())
        os.chmod(name,target.stat().st_mode & 0o777)
        recheck()
        os.replace(name,target)
    finally:
        Path(name).unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--at", help="full fixed commit (historical mode); default pins dev-handoff")
    p.add_argument("--git-dir", type=Path, help="read through an existing trusted Git mirror")
    p.add_argument("--base", help="full base commit; default project navigation baseline")
    p.add_argument("--mode", choices=("brief","full","compare"), default="brief")
    p.add_argument("--format", choices=("json","markdown"), default="json")
    p.add_argument("--expand", action="append", default=[], metavar="REF:PATH")
    p.add_argument("--private-prd", type=Path)
    p.add_argument("--private-plan", type=Path)
    p.add_argument("--governance-sync", action="store_true", help="guarded STATE diff only")
    p.add_argument("--apply-worktree", type=Path, help="explicit local apply of reviewed governance diff")
    args=p.parse_args()
    transport=git_transport(args.git_dir) if args.git_dir else strategy.get
    remote=lambda:strategy.remote_head(transport)
    if args.apply_worktree and not args.governance_sync:
        p.error("--apply-worktree requires --governance-sync")
    if args.governance_sync:
        if not args.at or not governance or args.expand or args.base or args.private_prd or args.private_plan:
            p.error("--governance-sync requires --at; no packet options")
        def reader(ref, path):
            refpath(ref,path)
            return transport(strategy.RAW+ref+"/"+quote(path,safe="/")).decode("utf-8")
        plan=governance.prepare_update(reader, args.at, remote)
        if args.apply_worktree:
            apply_worktree(args.apply_worktree, args.at, plan, remote)
        print(json.dumps({k:v for k,v in plan.items() if k!="updated_text"}, ensure_ascii=False, indent=2))
        return 0 if plan["status"] in ("READY_FOR_REVIEWED_CAS","NO_CHANGE") else 2
    private={k:v for k,v in (("prd",args.private_prd),("plan",args.private_plan)) if v}
    out=make_packet(at=args.at,base=args.base,mode=args.mode,expand=args.expand,private_paths=private,read=transport)
    rendered=markdown(out) if args.format=="markdown" else wire_json(out, brief=args.mode=="brief")
    sys.stdout.reconfigure(encoding="utf-8")
    print(rendered,end="")
    return 2 if out["conflicts"] or out["gaps"] or out["freshness"]=="head_moved" else 0


if __name__ == "__main__":
    raise SystemExit(main())

