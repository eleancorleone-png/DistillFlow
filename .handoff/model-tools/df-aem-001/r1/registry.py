"""AEM-03/07: offline, pinned-snapshot archive policy. No mutation or acceptance.

Inputs are PRIVATE. Keep snapshots and gate receipts in the protected tier.
An authorized dispatcher must supply the CURRENT canonical snapshot digest and
a separately authenticated independent review receipt digest, not derive pins
from the submitted files. The reader must enforce access and read the target
object at its pinned location, not a producer cache. No CLI takes arbitrary
paths from untrusted manifests. These functions neither authenticate issuers
nor establish storage/OS independence, rollback protection, or formal acceptance.
"""
import hashlib
import json
import re


def canonical(obj):
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def decode(data):
    def pairs(items):
        obj = dict(items)
        require(len(obj) == len(items), "duplicate_field")
        return obj
    return json.loads(data, object_pairs_hook=pairs)


def require(ok, code):
    if not ok:
        raise ValueError(code)


def text(s):
    return type(s) is str and s.strip() == s and 0 < len(s) <= 4096


def names(xs):
    return type(xs) is list and all(map(text, xs)) and len(xs) == len(set(xs))


def sha(s):
    return text(s) and re.fullmatch("[0-9a-f]{64}", s) is not None


def index(records):
    """Build the global private registry, reverse dependency and version indexes."""
    require(type(records) is list, "bad_records")
    by_id, downstream, superseded = {}, {}, {}
    for r in records:
        require(type(r) is dict and set(r) == set(
            "id project task version source location sha256 size kind deps access safety "
            "supersedes recovery_source".split()), "bad_record_fields")
        require(all(text(r[f]) for f in "id project task version source location".split())
                and sha(r["sha256"]) and type(r["size"]) is int and r["size"] >= 0
                and names(r["deps"]) and names(r["supersedes"])
                and (r["recovery_source"] is None or text(r["recovery_source"])), "bad_record")
        require(r["kind"] in ("original", "extract", "derived", "redacted"), "bad_kind")
        require((r["access"], r["safety"]) in (("public", "public_safe"),
                ("private", "restricted"), ("private", "public_safe")), "unsafe_tier")
        i = r["id"]
        require(i not in by_id, "duplicate_id")
        by_id[i] = r
        for dep in r["deps"]:
            downstream.setdefault(dep, []).append(i)
        for prev in r["supersedes"]:
            require(prev not in superseded, "forked_version")
            superseded[prev] = i
    for prev, new in superseded.items():
        require(prev in by_id and all(by_id[new][k] == by_id[prev][k]
                for k in ("project", "task")) and by_id[new]["version"] != by_id[prev]["version"],
                "bad_history")
    done = set()
    for node in superseded:
        chain = set()
        while node in superseded and node not in done:
            require(node not in chain, "history_cycle")
            chain.add(node)
            node = superseded[node]
        done.update(chain)
    return by_id, downstream, superseded


def closure(by_id, superseded, roots, project):
    seen, active = set(), set()
    todo = [(i, False) for i in roots]
    while todo:
        i, finished = todo.pop()
        if finished:
            active.remove(i)
            seen.add(i)
        elif i not in seen:
            require(i in by_id, "missing_dependency")
            require(i not in superseded, "stale_version")
            require(i not in active, "dependency_cycle")
            r = by_id[i]
            require(r["project"] in (project, "AEM"), "wrong_project")
            active.add(i)
            todo.append((i, True))
            todo.extend((j, False) for j in r["deps"])
    return sorted(seen)


def observe(r, read, source_read=None):
    """Source lookups are diagnostics only. No filename/hash-only substitutions."""
    result = {"public": "prohibited" if r["access"] != "public" else "declared_public_metadata_only",
              "target": "unverified", "state": "unknown"}

    def inspect(reader, where):
        try:
            data = reader(dict(r, deps=list(r["deps"]), supersedes=list(r["supersedes"])))
        except PermissionError:
            result[where] = "access_denied"
            return None
        except FileNotFoundError:
            result[where] = "not_found_in_scope"
            return None
        except OSError:
            result[where] = "unavailable"
            return None
        require(type(data) is bytes, "reader_not_bytes")
        h = digest(data)
        result[where + "_sha256"], result[where + "_size"] = h, len(data)
        if h != r["sha256"] or len(data) != r["size"]:
            result[where] = "mismatch"
            return None
        result[where] = "verified"
        return data

    raw = inspect(read, "target")
    if r["kind"] != "original":
        result["state"] = "non_original_only" if raw is not None else "unknown"
    elif raw is not None:
        result["state"] = "archived_verified"
    elif source_read is not None and inspect(source_read, "source") is not None:
        result["state"] = ("present_inaccessible" if result["target"] == "access_denied"
                           else "present_not_transferred" if result["target"] == "not_found_in_scope"
                           else "source_verified_target_unresolved")
    elif result["target"] == "access_denied" or result.get("source") == "access_denied":
        result["state"] = "access_denied_existence_unknown"
    elif result["target"] == "not_found_in_scope":
        result["state"] = "reference_only"
    return result, raw


def gate(document, phase, read, *, pin, review_pin=None, source_read=None):
    """Return a fresh decision, never consume AI status as evidence. Errors fail closed."""
    out = dict(phase=phase, allowed=False, technical_status="unverified", archive_status="HOLD",
               errors=[], observations={}, downstream={}, review_scope=None,
               formal_acceptance=False, independence="unverified")
    try:
        require(phase in ("start", "review", "close"), "bad_phase")
        packed = canonical(document)
        require(sha(pin) and digest(packed) == pin, "snapshot_pin_mismatch")
        d = decode(packed)
        require(type(d) is dict and set(d) == set(
            "project task version generation inputs outputs receipt technical_status records".split())
            and all(text(d[k]) for k in ("project", "task", "version"))
            and type(d["generation"]) is int and d["generation"] > 0
            and names(d["inputs"]) and d["inputs"] and names(d["outputs"])
            and not set(d["inputs"]).intersection(d["outputs"])
            and (d["receipt"] is None or text(d["receipt"]))
            and d["technical_status"] in ("unverified", "not_run", "blocked", "static_pass",
                                          "actual_run", "failed", "qualified"), "bad_document")
        out.update(technical_status=d["technical_status"], snapshot_pin=pin)
        records, reverse, old = index(d["records"])
        out["downstream"] = reverse
        roots = d["inputs"][:]
        if phase != "start":
            require(d["outputs"], "missing_outputs")
            roots.extend(d["outputs"])
            for i in d["outputs"]:
                require(i in records and all(records[i][k] == d[k] for k in
                    ("project", "task", "version")), "wrong_output")
        needed = closure(records, old, roots, d["project"])
        require(d["receipt"] not in needed, "circular_receipt")
        scope = {k: d[k] for k in ("project", "task", "version", "inputs", "outputs", "technical_status")}
        scope["records"] = [records[i] for i in needed]
        for i in needed:
            result, _ = observe(records[i], read, source_read)
            out["observations"][i] = result
            if result["state"] != "archived_verified":
                out["errors"].append("original_unverified")
        require(not out["errors"], "chain_unverified")
        if phase != "start":
            out["review_scope"] = digest(canonical(scope))
        if phase == "close":
            i = d["receipt"]
            require(i in records and i not in old, "missing_current_receipt")
            r = records[i]
            require(all(r[k] == d[k] for k in ("project", "task", "version"))
                    and set(r["deps"]) == set(roots), "receipt_binding")
            obs, raw = observe(r, read)
            out["observations"][i] = obs
            require(obs["state"] == "archived_verified" and sha(review_pin)
                    and review_pin == digest(raw), "receipt_unverified")
            receipt = decode(raw)
            require(type(receipt) is dict and receipt == {
                "schema": "aem-review-v1", "scope": out["review_scope"],
                "reviewer": receipt.get("reviewer"), "decision": "pass"}
                and text(receipt.get("reviewer")), "review_rejected")
            require(d["technical_status"] in ("actual_run", "static_pass", "qualified"),
                    "technical_hold")
        out.update(allowed=True, archive_status=phase + "_eligible")
    except (ValueError, TypeError, KeyError, RecursionError, OSError, OverflowError) as e:
        code = str(e) if type(e) is ValueError and re.fullmatch("[a-z_]{1,48}", str(e)) else "invalid"
        out["errors"].append(code)
    return out
