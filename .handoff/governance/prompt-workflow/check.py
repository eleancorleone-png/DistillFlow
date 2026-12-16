"""Cross-field checks after structural validation. Never certifies truth or identity."""
import argparse
import json
from pathlib import Path


def check(out, packet):
    errors = []
    if out["baseline_commit"] != packet["head"]:
        errors.append("wrong_snapshot")
    if packet.get("live_rechecked") is not True or packet.get("conflicts") or packet.get("gaps"):
        errors.append("partial_packet_review_affected_claims")
    available = {(r["ref"], r["path"]) for r in packet["read_manifest"] if r["status"] == "fetched"}
    evidence = {(e["ref"], e["path"]) for e in out["evidence"]}
    if not evidence <= available:
        errors.append("unbound_source")
    refs = {r + ":" + p for r, p in evidence}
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
        if (row["unit"].strip().upper() == "W07" and row["acceptance"] == "accepted"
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
        for doc in packet.get("other_receipts", []):
            if (doc["ref"], doc["path"]) not in evidence:
                errors.append("omitted_receipt")
        for doc in packet["prompt_records"]:
            if doc["status"] == "document_only" and (doc["ref"], doc["path"]) not in evidence:
                errors.append("omitted_prompt")
            elif doc["status"] == "document_only" and not any(
                    doc["ref"] + ":" + doc["path"] in row["refs"] for row in rows):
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
