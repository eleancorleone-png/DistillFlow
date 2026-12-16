"""Cross-check archived Owner assertions. Never issue, change or consume authority.

All paths below are resolved at the *same* cutoff. Issuance, subsequent
evidence and current navigation are deliberately different temporal layers.
Only explicit hash-linked records may explain a change to the initial facts.
This establishes archive consistency, not the truth of an external event.
"""
from datetime import datetime
import re

from aem002_delta import TASK, RECEIPT, obj, strict_json, checkpoint_path
from aem002_evidence import diagnostic, PRIVATE

SCOPE = "owner_scope_decision"
TRIAL = "owner_trial_authorization"
BOOL = {
    "owner_trial_authorized": ("owner_trial_authorized", "authorization_valid"),
    "revoked": ("revoked", "authorization_revoked"),
    "technical_admission_satisfied": ("technical_admission_satisfied",),
    "run_dispatched": ("run_dispatched", "dispatched"),
    "consumed": ("consumed", "run_authorization_consumed", "authorization_consumed"),
    "deployed": ("deployed", "role_deployed", "qualified_observer_deployed"),
    "new_runtime_authorized": ("new_runtime_authorized", "authorized_new_runtime"),
    "physical_ledger_amended": ("physical_ledger_amended",),
}
STATUS = {"qualified": ("qualified", "qualification", "independent_qualified", "independent_qualification"),
          "accepted": ("accepted", "formal_acceptance")}
EFFECT = {"qualified": "independent_qualification", "accepted": "formal_acceptance",
          "deployed": "deployment", "disposition": "scope_adoption"}
EVENT = {"admission": "technical_admission_satisfied", "dispatch": "run_dispatched",
         "revocation": "revoked", "deployment": "deployed",
         "qualification": "qualified", "acceptance": "accepted"}


def fields(document, suffix=""):
    """Canonicalize explicit typed facts only. Never parse permission out of prose."""
    facts = {}

    def put(key, value):
        if type(value) is not bool or (key in facts and facts[key] is not value):
            raise ValueError(key)
        facts[key] = value

    for key, names in BOOL.items():
        for name in names:
            if name in document:
                put(key, document[name])
    for key, names in STATUS.items():
        for name in names:
            if name in document:
                v = document[name]
                if v in ("HOLD", "NOT_" + key.upper()):
                    v = False
                elif v == key.upper():
                    v = True
                put(key, v)
    for key in ("dispatch_count", "live_dispatch_count"):
        if key in document:
            v = document[key]
            if type(v) is not int or v not in (0, 1):
                raise ValueError(key)
            put("run_dispatched", bool(v))
    if suffix and suffix + "_consumed" in document:
        put("consumed", document[suffix + "_consumed"])
    for key in ("verified_unused_in_checked_records", "unused", suffix + "_unused"):
        if key in document:
            if type(document[key]) is not bool:
                raise ValueError(key)
            put("consumed", not document[key])
    if "physical_ledger_required_unchanged" in document:
        same = document["physical_ledger_required_unchanged"]
        if type(same) is not bool:
            raise ValueError("physical_ledger_amended")
        put("physical_ledger_amended", not same)
    if facts.get("run_dispatched"):
        put("consumed", True)
    if facts.get("revoked") and facts.get("owner_trial_authorized"):
        raise ValueError("revoked")
    if document.get("formal_acceptance_delta") is not None:
        count = document["formal_acceptance_delta"]
        if type(count) is not int or count < 0 or (count and facts.get("accepted") is False):
            raise ValueError("formal_acceptance_delta")
    return facts


def _date(text):
    if not isinstance(text, str):
        raise ValueError("timestamp")
    instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError("timestamp")
    return instant


def _timeline(reads, head, view, original, digest, state):
    """Follow only bounded, digest-pinned superseding evidence, never a live branch."""
    changes = view.get("transitions", [])
    if not isinstance(changes, list) or len(changes) > 32:
        raise ValueError("transitions")
    records = []
    if not changes:
        return records
    prev = _date(original.get("decided_at"))
    for pin in changes:
        pin = obj(pin)
        path = checkpoint_path(pin.get("path"))
        sha = pin.get("sha256")
        if (not path or PRIVATE.search(path) or not path.endswith(".json") or
            len(path.split("/")) != 4 or not isinstance(sha, str) or
            not re.fullmatch("[0-9a-f]{64}", sha) or pin.get("ref", head) != head):
            raise ValueError("transition_ref")
        body = reads.public(head, path, "authorization_transition", role="receipt",
                            required="required", claim="run_authorization",
                            expected={"sha256": sha}, scope_id="Q03-RT", effect="dispatch")
        receipt = obj(strict_json(body.lstrip("\ufeff"))) if body else {}
        event = obj(receipt.get("authorization_event"))
        kind = event.get("kind")
        task = path.split("/")[-2]
        if (not TASK.fullmatch(task) or receipt.get("task", receipt.get("task_id")) != task or
            receipt.get("task_id", task) != task or not isinstance(kind, str) or kind not in EVENT or
            event.get("decision_id") != view["id"] or not original.get("profile") or
            event.get("profile") != original["profile"] or event.get("previous_sha256") != digest):
            raise ValueError("transition_binding")
        when = _date(event.get("effective_at"))
        if when <= prev:
            raise ValueError("transition_order")
        key = EVENT[kind]
        # Owner actions and observed execution receipts have different origins.
        if kind in ("revocation", "acceptance"):
            if (not path.endswith(("/owner-decision.json", "/owner-revocation.json")) or
                not isinstance(receipt.get("decision_id"), str) or
                not TASK.fullmatch(receipt["decision_id"]) or receipt["decision_id"] == view["id"]):
                raise ValueError("transition_owner")
        elif not RECEIPT.fullmatch(path) or receipt.get("synthetic") is True:
            raise ValueError("transition_receipt")
        facts = fields(event)
        if facts.get(key) is not True or set(facts) - {key, "consumed" if kind == "dispatch" else key}:
            raise ValueError("transition_effect")
        if kind == "dispatch":
            if (state.get("owner_trial_authorized") is not True or state.get("technical_admission_satisfied") is not True
                or state.get("revoked") or state.get("consumed") or state.get("run_dispatched") is not False
                or type(event.get("dispatch_count")) is not int or not event.get("request_id")
                or not isinstance(event["request_id"], str) or not event["request_id"].strip()):
                raise ValueError("dispatch_preconditions")
        elif kind == "revocation":
            state["owner_trial_authorized"] = False
        elif kind == "acceptance" and not (state.get("run_dispatched") and state.get("qualified")):
            raise ValueError("acceptance_preconditions")
        if state.get(key) is True:
            raise ValueError("duplicate_transition")
        state.update(facts)
        records.append({"path": path, "sha256": sha, "kind": kind, "at": event["effective_at"]})
        digest, prev = sha, when
    return records


def _published_pins(reads, head, previous):
    # Reuse the already digest-checked public packet. This only corroborates
    # immutable bytes; previous navigation never selects today's decision.
    if not previous:
        return {}
    import aem002_refresh as refresh
    import strategy
    machine = obj(strict_json(reads.get(strategy.RAW + head + "/" + refresh.MACHINE)))
    return {r["path"]: r.get("sha256") for r in machine.get("read_manifest", [])
            if isinstance(r, dict) and r.get("ref") == previous["coverage_commit"] and
            r.get("status") == "fetched" and isinstance(r.get("path"), str)}


def audit(reads, head, state, handoff, bodies, previous=None):
    pins = _published_pins(reads, head, previous)
    task = obj(state.get("current_task"))
    mirror = obj(handoff.get("current_w07_personal"))
    index = obj(obj(state.get("global_state")).get("w07"))
    history = {checkpoint_path(obj(v).get("receipt")): obj(v) for v in index.values() if obj(v).get("receipt")}
    checks, diagnostics, held = {}, [], []
    scope = obj(task.get(SCOPE))
    original_scope = {}

    def issue(label, field, source, severity="conflict", unit="Q03-RT"):
        if label not in held:
            held.append(label)
        row = diagnostic("authority_content_mismatch" if severity == "conflict" else "authority_unverified",
                         severity, {TRIAL: "run_authorization", SCOPE: "contract_scope"}.get(label, "candidate_effect"),
                         ref=head, path=source, status="UNKNOWN/HOLD", scope_id=unit,
                         effect=EFFECT.get(field, "dispatch" if label == TRIAL else "scope_adoption"))
        row.update(field=field, record=label)
        if row not in diagnostics:
            diagnostics.append(row)

    for label in (SCOPE, TRIAL):
        if label not in task and label not in mirror:
            continue
        view = obj(task.get(label))
        path = checkpoint_path(view.get("record"))
        ident = view.get("id")
        if not path or not isinstance(ident, str) or not TASK.fullmatch(ident) or len(path) > 400:
            issue(label, "identity", ".handoff/STATE.json")
            continue
        if obj(mirror.get(label)) != view:
            issue(label, "navigation", ".handoff/NEXT_TASK.json")
        report = checks[label] = {"id": ident, "record": path, "status": "UNKNOWN/HOLD"}
        raw = reads.public(head, path, "authority_content", role="owner_decision",
                           required="required", claim="run_authorization" if label == TRIAL else "contract_scope",
                           expected={k: view[k] for k in ("sha256", "git_blob") if k in view},
                           scope_id="Q03-RT", effect="dispatch" if label == TRIAL else "scope_adoption")
        if not raw:
            mismatch = reads.manifest[head,path].get("status") in ("task_mismatch","invalid_content","digest_mismatch")
            issue(label, "decision_original", path, "conflict" if mismatch else "blocking")
            continue
        # A superseding decision gets a distinct immutable locator, never
        # an in-place reinterpretation of an already published original.
        if path in pins and reads.manifest[head,path].get("sha256") != pins[path]:
            issue(label, "original_sha256", path)
        source = obj(strict_json(raw.lstrip("\ufeff")))
        ids = [source[k] for k in ("decision_id", "authorization_id", "id") if k in source]
        if not ids or any(x != ident for x in ids):
            issue(label, "identity", path)
            continue
        if label == SCOPE:
            original_scope = source
        for key in ("profile", "disposition", "trial_scope", "adopted_scope", "scope_id"):
            if key in view and view[key] != source.get(key):
                issue(label, key, path)
        if label == TRIAL and scope:
            if (checkpoint_path(source.get("scope_decision")) != checkpoint_path(scope.get("record")) or
                    not scope.get("profile") or source.get("profile") != scope["profile"]):
                issue(label, "scope_binding", path)
            if SCOPE in held:
                issue(label, "scope_source", path, "blocking")
        try:
            suffix = ident.rsplit("-", 1)[-1]
            issued = fields(source, suffix)
            nav = fields(view, suffix)
            if label == TRIAL and "owner_trial_authorized" not in issued:
                raise ValueError("owner_trial_authorized")
            if label == TRIAL and issued.get("consumed") and not issued.get("run_dispatched") and "consumed" not in nav:
                issue(label, "unexplained_consumption", path)
            if label == SCOPE and source.get("disposition") == "ADOPTED_SCOPE_ONLY":
                if any(issued.get(k) for k in ("new_runtime_authorized", "accepted", "qualified", "deployed")):
                    issue(label, "scope_only", path)
            if label == TRIAL and source.get("scope_decision") and not scope:
                issue(label, "scope_source", path, "blocking")
            if label == TRIAL and scope and original_scope:
                prior = fields(scope)
                for key in ("accepted", "physical_ledger_amended", "qualified", "deployed"):
                    if key in issued and key in prior and issued[key] != prior[key]:
                        issue(label, key, path)
                if issued.get("deployed") and not prior.get("deployed"):
                    issue(label, "deployed", path)
                if not isinstance(source.get("trial_scope"), str) or not source["trial_scope"].strip():
                    issue(label, "trial_scope", path)
                if _date(source.get("decided_at")) <= _date(original_scope.get("decided_at")):
                    issue(label, "issue_order", path)
            # The original record and its issuing-round archive are immutable.
            for other in history.values():
                historical = obj(other.get(label))
                if historical.get("id") == ident and checkpoint_path(historical.get("record")) == path and not historical.get("transitions"):
                    for k,v in fields(historical, suffix).items():
                        if issued.get(k) != v:
                            issue(label, k, path)
            current = issued.copy()
            changes = _timeline(reads, head, view, source, reads.manifest[head,path]["sha256"], current)
            if label == TRIAL and label not in held:
                earlier = {p for p in bodies if p in pins and
                           reads.manifest.get((head,p),{}).get("sha256") == pins[p]}
                _receipts(bodies, task, history, ident, suffix, current, changes, issue, earlier)
            for k,v in nav.items():
                if current.get(k) != v:
                    issue(label, k, path)
            report.update(issuance=issued, changes=changes)
            if label not in held:
                report.update(status="ARCHIVE_CONSISTENT_NOT_AUTHORITY", reported=current)
        except (ValueError, TypeError) as exc:
            field = str(exc)
            issue(label, field if field.isidentifier() else "invalid_content", path)
    # Only same-candidate, same-occurrence assertions can contradict each
    # other. An unrelated SDK's acceptance is not this trial's acceptance.
    receipt = checkpoint_path(task.get("receipt"))
    doc = obj(bodies.get(receipt))
    pin = obj(doc.get("candidate")).get("commit")
    if isinstance(pin, str):
        for name, entry in task.items():
            if not name.endswith("_candidate") or obj(entry).get("product_commit") != pin:
                continue
            unit = (re.search(r"\bQ0[1-4](?:-RT|-FILE)?\b", str(task.get("task_id"))) or ["W07"])[0]
            try:
                control = fields(entry)
                formal = fields(obj(doc.get("formal")))
                record = obj(history.get(receipt))
                for item in record.values():
                    if obj(item).get("product_commit") == pin:
                        for k,v in fields(item).items():
                            if k in control and v != control[k]:
                                issue(name,k,receipt,unit=unit)
                for k,v in formal.items():
                    if k in control and v != control[k]:
                        issue(name,k,receipt,unit=unit)
                    elif k not in control and k in EFFECT and v is True:
                        issue(name,k,receipt,"blocking",unit)
            except ValueError as exc:
                issue(name,str(exc),receipt,unit=unit)
    return {"checks":checks, "diagnostics":diagnostics, "held":held}


def _receipts(bodies, task, history, ident, suffix, current, changes, issue, earlier):
    """Compare each observed assertion with its *own* indexed snapshot first."""
    current_path = checkpoint_path(task.get("receipt"))
    parallel = checkpoint_path(obj(task.get("parallel_wait")).get("receipt"))
    for path, doc in bodies.items():
        historical = history.get(path, {})
        for key in ("authorization", "authority", "formal"):
            row = obj(doc.get(key))
            bound = row.get("owner_decision", row.get("decision", row.get("decision_id")))
            named = any(suffix + flag in row for flag in ("_consumed", "_unused"))
            linked = path == parallel or "owner_trial_authorized" in historical or "Q03-RT" in path
            if not row or not (bound == ident or named or linked and (bound or "owner_trial_authorized" in row)):
                continue
            if bound != ident and (bound is not None or key != "formal"):
                issue(TRIAL,"receipt_identity",path)
                continue
            # ODxx_unused in an unrelated receipt speaks only to that
            # one-shot, not to deployment/qualification of that other lane.
            try:
                observed = fields(row, suffix) if bound or linked else fields(
                    {k:v for k,v in row.items() if k in (suffix+"_consumed",suffix+"_unused")},suffix)
                indexed = fields({k:v for k,v in historical.items() if k in (
                    "run_dispatched","owner_trial_authorized","technical_admission_satisfied",
                    suffix+"_consumed","role_deployed","qualified")}, suffix)
            except ValueError as exc:
                issue(TRIAL,str(exc),path)
                continue
            for k,v in observed.items():
                if k in indexed and indexed[k] != v:
                    issue(TRIAL, k, path)
                if changes and (path in earlier or (path != current_path and k in indexed)):
                    continue
                if k in current and current[k] != v:
                    issue(TRIAL, k, path)
                if k in ("consumed", "deployed", "qualified") and v is False and not changes:
                    current.setdefault(k, False)
                if k not in current and v is True:
                    issue(TRIAL, k, path, "blocking")


def project_gates(gates, result):
    """Retire stale *derived* trial reasons only after a coherent later event.

    Even validated changed reports do not confer admission on this checker.
    Preserve unrelated and independently imposed gate reasons.
    """
    decision = result["checks"].get(TRIAL, {})
    current = decision.get("reported")
    if not current or not decision.get("changes"):
        return gates
    label = decision["id"].rsplit("-", 1)[-1]
    retained = set(gates.get(label, [])) - {"unused_not_a_dispatch_grant", "scoped_trial_admission_not_proven"}
    if current.get("revoked") or not current.get("owner_trial_authorized"):
        retained.add("reported_revoked_or_not_authorized")
    if current.get("consumed") or current.get("run_dispatched"):
        retained.add("reported_consumed_no_redispatch")
    if not current.get("technical_admission_satisfied"):
        retained.add("scoped_trial_admission_not_proven")
    retained.add("archive_only_not_a_dispatch_grant")
    return {**gates, label: sorted(retained)}
