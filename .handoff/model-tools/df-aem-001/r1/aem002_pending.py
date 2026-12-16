"""Carry receipt obligations, not authority, across AEM coverage cuts.

The packet is an index only. Re-read public bytes and rebind task identities at
every new cut. Never interpret a successful publication as a reconciliation.
"""
import re
from hashlib import sha256
from urllib.parse import quote

import aem002_delta as delta
from aem002_evidence import diagnostic, PRIVATE
import strategy

LIMIT = strategy.DELTA_CONTENT_LIMIT
PIN = re.compile("[a-f0-9]{64}")


def key(item):
    return item["task"], item["path"], item["sha256"]


def obligations(machine):
    """Recover R1 obligations from the two receipt lists AND the read pins."""
    live = machine["head"]
    hashes = {r["path"]: r.get("sha256") for r in machine.get("read_manifest", [])
              if r.get("ref") == live and r.get("status") == "fetched"}
    rows = {}
    for name in ("other_receipts", "receipt_records"):
        for r in machine.get(name, []):
            if r.get("assessment") != "needs_reconciliation":
                continue
            path = r["path"]
            match = delta.RECEIPT.fullmatch(path)
            if (not match or match[1] != r["task"] or r["ref"] != live
                    or not PIN.fullmatch(hashes.get(path) or "")):
                raise ValueError("unbound pending receipt")
            rows[path] = dict(task=r["task"], path=path, sha256=hashes[path], source_ref=live)
    if "receipt_continuity" in machine:
        retained = machine["receipt_continuity"]["pending"]
        if len(retained) != len(rows):
            raise ValueError("pending receipt projection mismatch")
        seen = set()
        for old in retained:
            path = old["path"]
            if (path in seen or key(old) != key(rows[path]) or old["ref"] != live
                    or not delta.sha(old["source_ref"])):
                raise ValueError("invalid pending receipt binding")
            rows[path]["source_ref"] = old["source_ref"]
            seen.add(path)
    if len(rows) > LIMIT:
        raise ValueError("unresolved receipt limit reached")
    return rows


def publication(reads, head, base):
    """Only use publication present at this exact cut, never today's live pack."""
    import aem002_refresh as refresh

    def read(ref, path):
        try:
            return reads.get(strategy.RAW + ref + "/" + quote(path, safe="/"))
        except OSError as exc:
            if getattr(exc, "code", None) == 404:
                raise FileNotFoundError(path) from exc
            raise

    try:
        previous = refresh.prior(read, head)
    except (KeyError, TypeError, AttributeError, OSError, ValueError):
        return None, (), "prior_publication_unverified"
    if not previous:
        return None, (), None
    coverage = previous["coverage_commit"]
    extra = set(previous["pending"])
    # If the caller supplies another baseline, it is not a waiver of receipts
    # added *after* the last verified coverage but before that baseline.
    if base and base != coverage and coverage != head:
        try:
            changes, issues = delta.compare_data(delta.strict_json(reads.get(
                strategy.API + "compare/" + coverage + "..." + head)), coverage, head)
            extra.update(r["path"] for r in changes if delta.RECEIPT.fullmatch(r["path"]))
            if issues or len(extra) > LIMIT:
                raise ValueError("unverified publication delta")
        except (OSError, TypeError, ValueError):
            return previous, sorted(previous["pending"]), "publication_ancestry_or_inventory_unverified"
    return previous, sorted(extra), None


def eligible(record, s, n):
    """A current, paired, source-bound registration resolves discovery ONLY."""
    task = delta.obj(s.get("current_task"))
    return (bool(s) and task == n.get("current_w07_personal")
            and not str(record.get("task")).startswith("DF-AEM-")
            and task.get("task_id") == record.get("task")
            and delta.checkpoint_path(task.get("receipt")) == record.get("path")
            and record.get("role") == "current" and record.get("indexed") is True
            and record.get("assessment") == "source_bound_report"
            and all(c.get("binding") == "matches_index" and c.get("commit_status") == "resolved"
                    for c in record.get("candidate_records", [])))


# The immutable R2 receipt omitted verification.report and its trials predate
# per-trial passed. Bind this exception to BOTH entire Git files, not a directory
# convention. The report hash pins the exact cut/base pairs and check names.
_R2_ROOT = ".handoff/checkpoints/DF-AEM-002-R2/"
_R2_RECEIPT = dict(task="DF-AEM-002-R2", path=_R2_ROOT + "integration-receipt.json",
                   source_ref="15766ec9113529ae7b0ecdb64b02ff217c415b76",
                   sha256="44de88a638aa0dff8e83e3ac82d3cd634a3061a58a612ff1334f15202f577a06")
_R2_REPORT = (_R2_ROOT + "replay-results.json",
              "2f6f9889c86f71f8404f9cb104fda169dbf990eb0d84c8d4f13c711550ed13a2")


def _positive_report(data, legacy):
    if ("cases" in data) == ("trials" in data) or data.get("passed", True) is not True:
        return False
    runs = data.get("trials", data.get("cases"))
    if not isinstance(runs, list) or not runs:
        return False
    count = 0
    for run in runs:
        checks = delta.obj(delta.obj(run).get("checks"))
        if (not checks or not all(v is True for v in checks.values())
                or run.get("passed", legacy) is not True):
            return False
        count += len(checks)
    total = data.get("assertions", count)
    if type(total) is not int or total != count:
        return False
    if legacy:
        pairs = {(name, mode) for name in ("r49", "pre_r53", "executed_r53", "aem002", "aem002_r1")
                 for mode in ("brief", "full")}
        pairs.add(("r1_live_recollection", "brief"))
        return (data.get("passed") is True and data.get("assertions") == 111
                and len(runs) == len(pairs) and {(r["slice"], r["mode"]) for r in runs} == pairs)
    return True


def nonproduct(old, head, s, n, fetch):
    """Optional explicit per-cut archive disposition; never a product decision.

    A review must be independently recorded outside the receipt, hash-pinned
    by both navigation mirrors and already present by this cut. A digest of a
    machine publication or a free-standing "reviewed" flag cannot resolve it.
    """
    nav = delta.obj(s.get("strategy_navigation"))
    pins = nav.get("reconciled_receipts")
    if (not isinstance(pins, list) or len(pins) > LIMIT or nav != n.get("strategy_navigation")
            or not old["task"].startswith("DF-AEM-")):
        return None
    listed = [x for x in pins if delta.obj(x).get("path") == old["path"]]
    if len(listed) != 1 or any(listed[0].get(k) != v for k, v in old.items()):
        return None
    locator = delta.obj(listed[0].get("review"))
    path, digest = locator.get("path"), locator.get("sha256")
    if (not delta.repo_path(path) or PRIVATE.search(path) or not path.endswith(".json")
            or not path.startswith(old["path"].rsplit("/",1)[0] + "/")
            or path == old["path"] or not isinstance(digest,str) or not PIN.fullmatch(digest)):
        return None
    try:
        def fixed(ref, path, digest):
            raw = fetch(ref, path)
            raw = raw.encode() if isinstance(raw,str) else raw
            if not isinstance(raw,bytes) or sha256(raw).hexdigest() != digest:
                raise ValueError("source mismatch")
            return delta.obj(delta.strict_json(raw))
        original = fixed(old["source_ref"],old["path"],old["sha256"])
        review = fixed(head,path,digest)
        bound = delta.receipt_record(old["path"],old["source_ref"],original,old["task"])
        result = delta.obj(review.get("independent_verification"))
        counters = [value for field,value in delta.obj(original.get("boundary")).items()
                    if field in ("W07_formal_acceptance_delta", "new_W07_formal_acceptances")]
        if (bound["assessment"] != "needs_reconciliation" or bound["candidate_records"]
                or not counters or any(type(c) is not int or c != 0 for c in counters)
                or set(review) != {"receipt","disposition","formal_W07_acceptance_delta","independent_verification"}
                or review["receipt"] != old or review["disposition"] != "outside_W07"
                or type(review["formal_W07_acceptance_delta"]) is not int
                or review["formal_W07_acceptance_delta"] != 0
                or set(result) != {"verified","path","sha256"} or result["verified"] is not True):
            return None
        # Require the separately archived result referenced by this *original*
        # receipt, not an ad hoc test file created by the disposition itself.
        report = result["path"]
        root = old["path"].rsplit("/",1)[0] + "/"
        if (not delta.repo_path(report) or PRIVATE.search(report) or not report.startswith(root)
                or report in (path,old["path"]) or not report.endswith(".json")):
            return None
        legacy = old["task"] == _R2_RECEIPT["task"]
        if legacy:
            if old != _R2_RECEIPT or (report, result["sha256"]) != _R2_REPORT:
                return None
        else:
            # R1 names its replay under artifacts.before_after. Do not allow
            # a retained run or other sidecar to substitute for a named report.
            declared = delta.obj(original.get("verification")).get("report")
            if declared is None and old["task"] == "DF-AEM-002-R1":
                declared = delta.obj(original.get("artifacts")).get("before_after")
            if declared not in (report, report[len(root):]):
                return None
        data = fixed(old["source_ref"], report, result["sha256"])
        if not _positive_report(data, legacy):
            return None
        return {"ref":head, "path":path, "sha256":digest,
                "result":{"ref":old["source_ref"],"path":report,"sha256":result["sha256"]}}
    except (KeyError, OSError, TypeError, ValueError):
        return None


def merge(previous, problem, prev, reads, s, n, diagnostics):
    """Retain original pins on damage. No old body enters the current record."""
    head = prev["head"]
    inherited = previous["pending"] if previous else {}
    state = {"covered_at": previous["coverage_commit"] if previous else None,
             "pending": [], "reconciled": []}

    def hold(code, path=None, task=None):
        diagnostics.append(diagnostic(code, "conflict", "receipt_continuity",
                                      ref=head, path=path, task_id=task))
    if problem:
        hold(problem)
    lookup = {row["path"]: row for row in prev["receipt_records"]}
    hashes = {x["path"]: x.get("sha256") for x in prev["read_manifest"]
              if x.get("ref") == head and x.get("status") == "fetched"}
    intact = (not problem and prev["delta_status"] in ("equal", "compared")
              and not prev["conflicts"] and not prev["gaps"])
    for path, old in inherited.items():
        row = lookup.get(path, {})
        matches = row.get("task") == old["task"] and hashes.get(path) == old["sha256"]
        if intact and matches and eligible(row, s, n):
            state["reconciled"].append(dict(old, ref=head, basis="paired_current_receipt_binding"))
        elif matches and row.get("assessment") == "needs_reconciliation":
            def fetch(ref, p):
                return reads.public(ref, p, "reviewed_receipt_binding", role="receipt",
                                    required="conditional", claim="receipt_continuity", task_id=old["task"])
            evidence = nonproduct(old, head, s, n, fetch) if intact else None
            if evidence:
                state["reconciled"].append(dict(old,ref=head,basis="paired_nonproduct_review",review=evidence))
                prev["other_receipts"].remove(row)
                row.update(assessment="reviewed_nonproduct", role="archive_only")
            else:
                state["pending"].append(dict(old, ref=head))
        else:
            # Preserve the prior reference even for deletion/rename. The new
            # bytes, if any, are a different claim, never an implicit replacement.
            hold("pending_receipt_changed_or_unverified", path, old["task"])
            ref = old["source_ref"]
            reads.public(ref, path, "unresolved_original", role="receipt", required="required",
                         claim="receipt_continuity", task_id=old["task"],
                         expected={"sha256":old["sha256"]})
            state["pending"].append(dict(old, ref=ref))
    prior_keys = {key(r) for r in state["pending"]}
    for row in prev["other_receipts"]:
        if row["assessment"] != "needs_reconciliation":
            continue
        path = row["path"]
        if path not in hashes:
            hold("pending_receipt_not_read", path, row.get("task"))
            continue
        entry = dict(ref=head, source_ref=head, path=path, task=row["task"], sha256=hashes[path])
        if key(entry) not in prior_keys:
            state["pending"].append(entry)
    if len(state["pending"]) > LIMIT:
        hold("pending_receipt_overflow")
    for entries in state["pending"], state["reconciled"]:
        entries.sort(key=key)
    return state


def publication_preserves(previous, packet, read):
    """Check even a substitutable archive collect callback before publishing."""
    expected = obligations(packet)
    if not previous or not previous["pending"]:
        return True
    inherited = previous["pending"]
    releases = packet.get("receipt_continuity", {}).get("reconciled", [])
    remaining = {p: item for p, item in inherited.items() if p not in expected}
    if any(expected[p] != old for p, old in inherited.items() if p in expected):
        return False
    if len(remaining) != len(releases):
        return False
    if remaining:
        ref = packet["head"]
        s, n = [delta.strict_json(read(ref, ".handoff/" + leaf + ".json")) for leaf in ("STATE","NEXT_TASK")]
        for item in releases:
            old = remaining.pop(item["path"])
            if (key(item) != key(old) or item["source_ref"] != old["source_ref"] or item["ref"] != ref
                    or item["basis"] not in ("paired_current_receipt_binding", "paired_nonproduct_review")):
                return False
            record = next((r for r in packet["receipt_records"] if r["path"] == item["path"]), {})
            valid = eligible(record, s, n)
            if item["basis"] == "paired_nonproduct_review":
                proof = nonproduct(old, ref, s, n, read)
                valid = bool(proof and proof == item.get("review") and record.get("assessment") == "reviewed_nonproduct")
            if (record.get("task") != old["task"] or not valid
                    or not any(r.get("path") == old["path"] and r.get("ref") == ref
                               and r.get("status") == "fetched" and r.get("sha256") == old["sha256"]
                               for r in packet["read_manifest"])):
                return False
    return True
