"""Cross-field checks after structural validation. Never certifies truth or identity."""
import argparse
import json
from pathlib import Path
import re


# Decisions retain their semantic scope; do not guess from prose.
UNIT = re.compile(r"^(?:Q0[1-4]|Q03-RT|Q03-FILE|R51|OD02|W08|E03|L2|NC05|CANDIDATE)$")


def _id(ref, path):
    return ref + ":" + path


def check(out, packet):
    errors = []
    if out["baseline_commit"] != packet["head"]:
        errors.append("wrong_snapshot")
    live_missing = packet.get("snapshot_mode") != "fixed" and packet.get("live_rechecked") is not True
    if live_missing or packet.get("conflicts") or packet.get("gaps"):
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
    review = out["review"]
    if review["status"] == "independently_revised":
        ids = {(review[k] or "").strip().casefold() for k in ("drafter", "reviewer")}
        if len(ids) != 2 or "" in ids or not review["changes"]:
            errors.append("independent_seats_missing")
    rows = out.get("decisions", [])
    if out["next"] is not None:
        if not rows or not evidence or not out["facts"]:
            errors.append("empty_decision")
        if len({r["unit"] for r in rows}) != len(rows):
            errors.append("duplicate_unit")
        active = [r for r in rows if r["action"] not in ("wait", "owner_decision")]
        if (out["next"]["status"] == "wait") == bool(active):
            errors.append("routing_conflict")
        if out["next"]["status"] == "wait" and packet.get("delta_status") == "unknown":
            errors.append("wait_without_delta")
    for row in rows:
        unit = row["unit"].strip().upper()
        prohibited = {key.upper(): val for key, val in packet.get("gate_records", {}).items()}
        action_effect = row["action"] in ("implement", "integrate")
        if UNIT.fullmatch(unit) and unit in prohibited and action_effect:
            errors.append("explicit_hold_conflict:" + unit)
        current_path = packet.get("completed_record", {}).get("receipt")
        if isinstance(current_path,str) and not current_path.startswith(".handoff/"):
            current_path=".handoff/"+current_path
        def same_scope(r):
            task=r.get("task")
            return isinstance(task,str) and (task.upper()==unit or
                (UNIT.fullmatch(unit) and re.search(r"(?<![A-Z0-9])"+re.escape(unit)+r"(?![A-Z0-9])",task.upper())))
        def negative(r):
            gates=r.get("reported_gates",{})
            return (gates.get("formal",{}).get("accepted") is False
                    or any(gates.get(k,{}).get("formal_acceptance")=="HOLD" for k in ("formal","acceptance")))
        current = [r for r in records if r.get("indexed") and r.get("path")==current_path and same_scope(r)]
        cited = [r for pair,r in by_ref.items() if _id(*pair) in row["refs"] and same_scope(r)]
        if row["acceptance"] in ("limited","accepted") and (any(map(negative,current))
                                                           or (cited and all(map(negative,cited)))):
            errors.append("contradicts_explicit_nonacceptance:"+unit)
        if (unit == "W07" and row["acceptance"] == "accepted"
                and packet.get("completed_record", {}).get("whole_W07_closed") is not True):
            errors.append("contradicts_W07_closure")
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
    errors = check(out, json.loads(args.packet.read_text(encoding="utf-8-sig")))
    print(json.dumps(dict(diagnostics=errors, execution_authorized=False, independent_review_proven=False)))
    raise SystemExit(2 if errors else 0)
