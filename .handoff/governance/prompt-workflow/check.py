"""Cross-field checks after structural validation; no execution or authority grant."""
import argparse
import json
from pathlib import Path
import re
import unicodedata


GROUPS = {"Q01", "Q02", "Q03", "Q04", "R51", "OD02", "W07", "W08",
          "E03", "L2", "NC05", "CANDIDATE", "AEM", "FILE"}
GROUP_ORDER = ("Q01", "Q02", "Q03", "Q04", "Q03-RT", "Q03-FILE", "R51", "OD02",
               "W07", "W08", "E03", "L2", "NC05", "CANDIDATE", "AEM", "FILE")
SCOPED_WORDS = {"PERSONAL", "NATIVE", "RT", "FILE", "REVIEW", "CUSTODY", "READ", "ONLY", "SDK"}
EFFECTS_REQUIRING_EVIDENCE = {"deployment", "independent_qualification", "formal_run", "formal_acceptance"}
STATUS_PROMOTION = {"limited", "accepted"}
ACTIVE_ACTIONS = {"implement","integrate"}


def _id(ref, path):
    return ref + ":" + path


def _obj(value):
    return value if isinstance(value, dict) else {}


def _strip(value):
    return value.strip() if isinstance(value, str) else None


def scope(value, *, task=False):
    """Resolve a conservative stable scope, never from unrestricted work prose."""
    if not isinstance(value, str):
        return None
    v = unicodedata.normalize("NFKC", value).upper().strip().replace("个人版", "PERSONAL")
    v = re.sub(r"(?:/|\bV)\s*\d+(?:\.\d+)*\b", "", v)
    v = re.sub(r"[\W_]+", ".", v).strip(".")
    tokens = [t for t in v.split(".") if t]
    if not tokens:
        return None
    if not task:
        if tokens[:2] == ["DF", "W07"]:
            tokens = tokens[2:]
        elif len(tokens) >= 2 and tokens[0] == "W07" and tokens[1] in GROUPS:
            tokens = tokens[1:]
        if not tokens or tokens[0] not in GROUPS or any(t not in SCOPED_WORDS for t in tokens[1:]):
            return None
    else:
        # Task IDs may include a project/phase prefix and an opaque tail.
        # Do not interpret W07 in DF6-W07-Q04-... as the whole-program scope.
        for i, token in enumerate(tokens):
            if token in GROUPS - {"W07"}:
                tokens = tokens[i:]
                break
        else:
            return "W07" if tokens == ["W07"] else None
    family, tail = tokens[0], tokens[1:]
    if family == "FILE":
        family, tail = "Q03", ["FILE", *tail]
    result = [family]
    if family == "Q03":
        # Accept "Q03 Personal RT" and "Q03-RT Personal" as the same range.
        for split in ("RT", "FILE"):
            if split in tail[:3]:
                result.append(split)
    if "PERSONAL" in tail[:4]:
        result.append("PERSONAL")
    elif "NATIVE" in tail[:3]:
        result.append("NATIVE")
    return ".".join(result)


def _related(a, b):
    return a is not None and b is not None and (a == b or a.startswith(b + ".") or b.startswith(a + "."))


def _record_scope(r):
    return scope(r.get("scope_id")) or scope(r.get("task"), task=True)


def _assessment_ok(r):
    return r.get("assessment") in ("source_bound_report", "needs_reconciliation")


def _effect(row):
    if row.get("acceptance") in STATUS_PROMOTION:
        return "formal_acceptance"
    return row.get("effect") or "implementation"


def _receipt_basis(records, pairs, manifest):
    return {r["task"] for r in records
            if isinstance(r.get("task"), str) and _assessment_ok(r)
            and (r.get("ref"), r.get("path")) in manifest
            and (pairs is None or (r.get("ref"), r.get("path")) in pairs)}


def _pairs(refs):
    return {tuple(r.split(":", 1)) for r in refs if ":" in r}


def _current_task(packet, errors):
    identities = {_strip(_obj(packet.get(x)).get("task_id")) for x in ("current", "completed_record")}
    identities.discard(None)
    identities.discard("")
    if len(identities) > 1:
        errors.append("inconsistent_packet_task_identity")
        return None
    if identities:
        return next(iter(identities))
    # Legacy packets may contain neither field. Only use explicit current receipts,
    # never promote an archived prompt or an arbitrary new diff to executed identity.
    identities = {r["task"] for r in packet.get("receipt_records", [])
                  if isinstance(r.get("task"), str) and r.get("role") == "current" and _assessment_ok(r)}
    if len(identities) > 1:
        errors.append("inconsistent_packet_task_identity")
    return next(iter(identities)) if len(identities) == 1 else None


def _bind_task(out, packet, rows, errors, refs, evidence, available):
    current = _current_task(packet, errors)
    original = out.get("task_id")
    if current is not None and original != current:
        errors.append("task_identity_mismatch")
    if current is None:
        known_prompts = {r["task"] for r in packet.get("prompt_bindings", [])
                         if isinstance(r.get("task"), str)}
        requires_subject = (out.get("next") is not None or out.get("evaluation") is not None or
                            any(r.get("acceptance") in STATUS_PROMOTION for r in rows))
        if requires_subject and ((known_prompts and original not in known_prompts) or
                                 (not known_prompts and "current" in packet)):
            errors.append("task_subject_unverified")

    records = list(packet.get("receipt_records", []))
    records.extend(r for r in packet.get("receipts", [])
                   if isinstance(r,dict) and (r.get("ref"),r.get("path")) in available
                   and r.get("assessment") in ("source_bound_report","needs_reconciliation"))
    evaluation = out.get("evaluation")
    if isinstance(evaluation, dict):
        target = evaluation.get("task_id", original)
        cited = set(evaluation.get("refs", []))
        if not target:
            errors.append("evaluation_subject_unverified")
        if cited and not cited <= refs:
            errors.append("unbound_evaluation")
        # A score is not inferable from a prompt/document-only artifact.
        if target != current or evaluation.get("status") in ("complete", "partial"):
            if target not in _receipt_basis(records, _pairs(cited) if cited else evidence, available):
                errors.append("evaluation_subject_unverified")
        if target != original and not cited:
            errors.append("unbound_evaluation")

    next_ = out.get("next")
    if not isinstance(next_, dict):
        return
    target = next_.get("task_id")
    based_on = next_.get("based_on_task_id")
    relation = next_.get("relation")
    cited = set(next_.get("refs", []))
    if cited and not cited <= refs:
        errors.append("unbound_next_task")
    if next_.get("status") != "proposed":
        if target or based_on or relation:
            errors.append("wait_has_new_task_identity")
        return
    if not target:
        if based_on or relation or next_.get("scope_id"):
            errors.append("unbound_next_task")
        return  # legacy human-readable proposal; no next identity authenticated
    if target == original and relation in (None, "continuation") and based_on in (None, original):
        # Legacy same-ID description is allowed only if it adds no new effect
        # or scope. Explicit claims must be covered by a corresponding row.
        raw_scope=next_.get("scope_id")
        effect=next_.get("effect")
        if raw_scope is not None or effect is not None:
            proposed=scope(raw_scope) if raw_scope else scope(current,task=True)
            bound_scope=scope(current or original,task=True)
            if proposed is None or not _related(proposed,bound_scope):
                errors.append("next_scope_mismatch")
            elif not any(_related(proposed,scope(r.get("scope_id") or r.get("unit"))) and
                         (effect is None or _effect(r)==effect) and
                         r.get("action") not in ("wait","owner_decision") and
                         (not cited or set(r.get("refs",[])) & cited) for r in rows):
                errors.append("unbound_next_effect")
        return
    if not cited or relation not in ("continuation", "independent"):
        errors.append("unbound_next_task")
        return
    if relation == "continuation":
        bound = current or original
        current_citations = _receipt_basis(records, _pairs(cited), available)
        current_or_prompt = {r.get("task") for r in packet.get("prompt_bindings", [])
                              if (r.get("ref"), r.get("path")) in _pairs(cited)}
        if based_on != bound or bound not in (current_citations | current_or_prompt):
            errors.append("unbound_next_task")
        proposed_scope = scope(next_.get("scope_id")) or scope(target, task=True)
        if proposed_scope is not None and not _related(proposed_scope, scope(bound, task=True)):
            errors.append("next_scope_mismatch")
    else:
        proposed_scope = scope(next_.get("scope_id"))
        inferred_scope = scope(target, task=True)
        active = [row for row in rows if row.get("action") not in ("wait", "owner_decision")]
        fits = any(_related(proposed_scope, scope(row.get("scope_id") or row.get("unit"))) and
                   set(row.get("refs", [])) & cited for row in active)
        if (based_on is not None or target == current or proposed_scope is None or not fits or
                (inferred_scope is not None and not _related(proposed_scope, inferred_scope))):
            errors.append("unbound_next_task")
        if _related(proposed_scope, scope(current, task=True)):
            proposed_effect=next_.get("effect")
            if proposed_effect is None or not any(_effect(r)==proposed_effect and
                    _related(proposed_scope,scope(r.get("scope_id") or r.get("unit"))) and
                    set(r.get("refs",[])) & cited for r in active):
                errors.append("next_scope_not_independent")


def _diagnostic_affects(d, row, unit):
    # Mirror-only drift is surfaced as a packet note. It does not make
    # other fields in the same STATE document false or another task held.
    if d.get("severity") not in ("blocking", "conflict"):
        return False
    effect = _effect(row)
    claim = d.get("claim") or ""
    claim_scope = scope(d.get("scope_id")) or scope(claim) or scope(d.get("task_id"), task=True)
    if claim_scope is None and isinstance(claim, str):
        # Structured claims can use q04:qualification, but prose is never treated
        # as a root scope. An unscoped missing source affects only its citations.
        claim_scope = scope(claim.split(":",1)[0])
    src = (d.get("ref"), d.get("path"))
    references = _pairs(row.get("refs", []))
    cited = src in references or (src[0] is None and any(p == src[1] for _,p in references))
    expected_effect = {"dispatch":"formal_run", "product_implementation":"implementation",
                       "validation":"application_coverage"}.get(d.get("effect"),d.get("effect"))
    if cited:
        # STATE/NEXT are shared navigation. A conflict in a typed authorization
        # scope does not falsify unrelated decisions referencing another field.
        if (d.get("code") in ("authority_content_mismatch", "authority_unverified")
                and d.get("path") in (".handoff/STATE.json", ".handoff/NEXT_TASK.json")
                and claim_scope and unit and not _related(claim_scope, unit)):
            return False
        return True
    if expected_effect and expected_effect != effect:
        return False
    if claim_scope is not None and _related(claim_scope, unit):
        return (row.get("acceptance") in STATUS_PROMOTION or
                effect in EFFECTS_REQUIRING_EVIDENCE or
                (bool(expected_effect) and row.get("action") in ACTIVE_ACTIONS))
    return False


def _claim_gates(r, effect):
    g = _obj(r.get("reported_gates"))
    formal, acceptance = _obj(g.get("formal")), _obj(g.get("acceptance"))
    if effect == "formal_acceptance":
        no = (formal.get("accepted") is False or acceptance.get("accepted") is False or
              "HOLD" in (formal.get("formal_acceptance"), acceptance.get("formal_acceptance")))
        # A document's own "accepted": true is a report, not independent
        # satisfaction of the qualification/adoption gate. Require the
        # packet's source-bound, corroborated effect proof marker.
        return r.get("acceptance_proven") is True and not no, no
    source, fields, proved = {
        "deployment": ("deployment", ("deployed",), "deployment_proven"),
        "independent_qualification": ("qualification", ("qualified", "independent_qualified"), "qualification_proven"),
        "formal_run": ("authorization", ("runtime_authorized",), "execution_authorized"),
    }.get(effect, (None, (), ""))
    values = [part[k] for part in (formal, _obj(g.get(source))) for k in fields if k in part]
    no = any(v is False for v in values)
    return r.get(proved) is True and not no, no


def _holds(unit, effect, packet):
    sources = {scope(k) for k in packet.get("gate_records", {})}
    if any(_related(k, unit) for k in sources):
        return True
    # R51 and OD02 are effect-specific gates, not a freeze of all Q03 software.
    if _related("Q03.RT", unit) and (("R51" in sources and effect in {
            "deployment","independent_qualification","formal_run"}) or
            ("OD02" in sources and effect == "formal_run")):
        return True
    if _related("Q04", unit) and effect == "formal_run" and ("NC05" in sources or "CANDIDATE" in sources):
        return True
    return False


def check(out, packet):
    errors = []
    if out["baseline_commit"] != packet["head"]:
        errors.append("wrong_snapshot")
    live_missing = packet.get("snapshot_mode") != "fixed" and packet.get("live_rechecked") is not True
    diagnostics = [d for d in packet.get("diagnostics", []) if isinstance(d, dict)]
    core_conflict = any(c in ("STATE/NEXT_TASK", "head_moved") for c in packet.get("conflicts", []))
    if live_missing or core_conflict or (not diagnostics and (packet.get("conflicts") or packet.get("gaps"))):
        errors.append("partial_packet_review_affected_claims")
    available = {(r["ref"], r["path"]) for r in packet["read_manifest"] if r["status"] == "fetched"}
    evidence = {(e["ref"], e["path"]) for e in out["evidence"]}
    if not evidence <= available:
        errors.append("unbound_source")
    if len(evidence) != len(out["evidence"]):
        errors.append("duplicate_evidence_source")
    records = packet.get("receipt_records", [])
    by_ref = {(r["ref"], r["path"]): r for r in records}
    if any(src in by_ref and by_ref[src].get("assessment") in (
            "task_mismatch_or_missing", "unavailable", "candidate_pin_missing_or_invalid") for src in evidence):
        errors.append("invalid_receipt_as_evidence")
    refs = {_id(r, p) for r, p in evidence}
    for f in out["facts"]:
        if f["status"] == "verified" and (not f["refs"] or not set(f["refs"]) <= refs):
            errors.append("unbound_fact")
        if f["status"] == "verified":
            affected = _pairs(f["refs"])
            if any(d.get("severity") in ("blocking", "conflict")
                   and (d.get("ref"),d.get("path")) in affected for d in diagnostics):
                errors.append("evidence_gap_affects_verified_fact")
    review = out["review"]
    if review["status"] == "independently_revised":
        ids = {(review[k] or "").strip().casefold() for k in ("drafter", "reviewer")}
        if len(ids) != 2 or "" in ids or not review["changes"]:
            errors.append("independent_seats_missing")
    rows = out.get("decisions", [])
    _bind_task(out, packet, rows, errors, refs, evidence, available)
    if out["next"] is not None:
        if not rows or not evidence or not out["facts"]:
            errors.append("empty_decision")
        if len({(scope(r.get("scope_id") or r["unit"]) or r["unit"].casefold().strip(), _effect(r)) for r in rows}) != len(rows):
            errors.append("duplicate_unit")
        active = [r for r in rows if r["action"] not in ("wait", "owner_decision")]
        if (out["next"]["status"] == "wait") == bool(active):
            errors.append("routing_conflict")
        if out["next"]["status"] == "wait" and packet.get("delta_status") == "unknown":
            errors.append("wait_without_delta")
    for row in rows:
        explicit = scope(row.get("scope_id"))
        display = scope(row["unit"])
        display_guard = display or scope(row["unit"], task=True)
        unit = explicit or display or display_guard
        unit_label = unit or row["unit"].strip().upper()
        effect = _effect(row)
        if row.get("scope_id") is not None and (
                explicit is None or (display_guard and not _related(explicit, display_guard))):
            errors.append("scope_identity_mismatch:" + unit_label)
        if row["action"] in ACTIVE_ACTIONS and (_holds(unit, effect, packet) or _holds(display_guard, effect, packet)):
            errors.append("explicit_hold_conflict:" + unit_label)
        if any(_diagnostic_affects(d, row, unit) for d in diagnostics):
            errors.append("evidence_gap_affects_claim:" + unit_label)
        current_path = _obj(packet.get("completed_record")).get("receipt")
        if isinstance(current_path, str) and not current_path.startswith(".handoff/"):
            current_path = ".handoff/" + current_path
        if effect == "formal_acceptance" or (effect in EFFECTS_REQUIRING_EVIDENCE and row["action"] in ACTIVE_ACTIONS):
            applicable = [r for r in records if _related(unit, _record_scope(r))]
            current = [r for r in applicable if r.get("role") == "current" or
                       (r.get("indexed") and r.get("path") == current_path)]
            cited = [r for r in applicable if _id(r["ref"],r["path"]) in row["refs"]]
            positive = [r for r in cited if _assessment_ok(r) and _claim_gates(r,effect)[0] and
                        (_record_scope(r) == unit or unit.startswith(_record_scope(r)+".") and
                         r.get("scope_id") == unit)]
            if any(_claim_gates(r,effect)[1] for r in current) or (cited and all(_claim_gates(r,effect)[1] for r in cited)):
                label = "contradicts_explicit_nonacceptance:" if effect == "formal_acceptance" else "contradicts_reported_effect:"
                errors.append(label + unit_label)
            if unit == "W07" and effect == "formal_acceptance":
                if _obj(packet.get("completed_record")).get("whole_W07_closed") is not True:
                    errors.append("contradicts_W07_closure")
                elif _obj(packet.get("completed_record")).get("receipt") in (None, ""):
                    errors.append("unverified_scope_effect:" + unit_label)
            elif not positive:
                errors.append("unverified_scope_effect:" + unit_label)
        if not set(row["refs"]) <= refs:
            errors.append("unbound_decision")
        if row["action"] in ("wait", "owner_decision") and not row["blockers"]:
            errors.append("missing_blocker")
        if row["acceptance"] in ("limited", "accepted") and row["knowledge"] != "verified":
            errors.append("unverified_acceptance")
        if row["action"] in ("implement", "integrate") and set(row["blockers"]) & {
                "authority", "environment", "owner", "history", "resource"}:
            errors.append("split_off_blocked_effect")
    if out["next"] is not None:
        current = [r for r in records if r.get("assessment") == "source_bound_report"
                   and r.get("role", "current" if r.get("indexed") else "") == "current"]
        if any((r["ref"], r["path"]) not in evidence for r in current):
            errors.append("omitted_current_receipt")
        # A publication or an empty delta does not settle an earlier receipt.
        if any(r.get("assessment") == "needs_reconciliation" and
               (r.get("ref"),r.get("path")) not in evidence for r in records):
            errors.append("omitted_receipt")
        for item in _obj(packet.get("receipt_continuity")).get("pending", []):
            pair = (item.get("ref"), item.get("path"))
            if pair not in evidence:
                errors.append("omitted_receipt")
            if not any((m.get("ref"),m.get("path")) == pair and m.get("status") == "fetched"
                       and m.get("sha256") == item.get("sha256") for m in packet["read_manifest"]):
                errors.append("pending_receipt_source_unverified")
        for doc in packet.get("other_receipts", []):
            if (doc.get("assessment") in (None, "needs_reconciliation", "source_bound_report")
                    and (doc["ref"], doc["path"]) not in evidence):
                errors.append("omitted_receipt")
        for doc in packet.get("prompt_records", []):
            if doc["status"] != "document_only":
                continue
            path, ref = doc["path"], doc["ref"]
            if (ref, path) not in evidence:
                errors.append("omitted_prompt")
            elif not any(_id(ref, path) in row["refs"] for row in rows):
                errors.append("unaddressed_prompt")
    return sorted(set(errors))


if __name__ == "__main__":
    import jsonschema
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("packet", type=Path)
    ap.add_argument("output", type=Path)
    args = ap.parse_args()
    out = json.loads(args.output.read_text(encoding="utf-8-sig"))
    schema = json.loads(Path(__file__).with_name("output.schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(out)
    packet = json.loads(args.packet.read_text(encoding="utf-8-sig"))
    errors = check(out, packet)
    evidence_notes = [d for d in packet.get("diagnostics", []) if isinstance(d,dict)]
    print(json.dumps(dict(diagnostics=errors, packet_diagnostics=evidence_notes,
                          execution_authorized=False, independent_review_proven=False)))
    raise SystemExit(2 if errors else 0)
