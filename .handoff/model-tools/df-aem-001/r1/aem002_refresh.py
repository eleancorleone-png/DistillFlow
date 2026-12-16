"""DF-AEM-002-R1 archive hook. Read only; the existing archive writer publishes.

A substantive snapshot (possibly an unpushed trusted commit) and the remote
parent are separate pins. Prepare returns only derived file bytes for that
snapshot. Do not overwrite outputs on HOLD. For approved mirror drift, first
stage the verified STATE patch in a child of the source, then prepare from
that fixed child and publish the commit chain in one non-force archive CAS.
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import re
import sys

import aem002_pending as continuity

BASE = ".handoff/governance/prompt-workflow/"
PHONE = BASE + "aem-facts.md"
MACHINE = BASE + "aem-facts.json"
META = BASE + "aem-facts-meta.json"
STATE = ".handoff/STATE.json"
MANAGED = frozenset((PHONE, MACHINE, META))
SCHEMA = "DF-AEM-002-R1/refresh-v1"
PUBLIC = "eleancorleone-png/DistillFlow"
BRANCH_URL = "https://github.com/" + PUBLIC + "/tree/dev-handoff"
PUB_HISTORY = "https://github.com/" + PUBLIC + "/commits/dev-handoff/" + META
LIMIT = 2_000_000


def pin(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{40}", value):
        raise ValueError("full fixed commit required")
    return value


def strict_json(data):
    def distinct(pairs):
        body = {}
        for k, v in pairs:
            if k in body:
                raise ValueError("duplicate JSON key")
            body[k] = v
        return body

    def invalid(_):
        raise ValueError("non-finite JSON value")

    return json.loads(data, object_pairs_hook=distinct, parse_constant=invalid)


def encode(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"


def raw(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    if not isinstance(data, bytes) or not (0 < len(data) <= LIMIT):
        raise ValueError("missing or oversized publication artifact")
    return data


def digest(data):
    return sha256(raw(data)).hexdigest()


def scoped_paths(items):
    out = set()
    if not isinstance(items, (list, tuple, set, frozenset)):
        raise ValueError("malformed path inventory")
    for path in items:
        if (not isinstance(path, str) or len(path) > 500 or "\\" in path
                or any(not p or p in (".", "..") for p in path.split("/"))
                or any(ord(c) < 32 for c in path)):
            raise ValueError("invalid delta path")
        out.add(path)
    return out


def delta(compare, base, source):
    if base == source:
        return set()
    ok, paths = compare(base, source)
    if ok is not True:
        raise ValueError("delta ancestry or inventory unverified")
    return scoped_paths(paths)


def change_kinds(paths):
    """Describe path evidence, never infer product completion from directories."""
    groups = {}
    for path in sorted(paths):
        if path in MANAGED:
            kind = "generated_output"
        elif path in (STATE, ".handoff/NEXT_TASK.json"):
            kind = "state_navigation"
        elif path == ".handoff/AGENTS.md" or (
            path.startswith(".handoff/governance/") and not path.startswith(BASE)
        ):
            kind = "governance"
        elif path.startswith((".handoff/checkpoints/DF-AEM-", ".handoff/model-tools/", BASE)):
            kind = "infrastructure_or_tool_evidence"
        elif path.startswith(".handoff/checkpoints/"):
            kind = "engineering_archive_evidence"
        else:
            kind = "other_changed_repository_input"
        groups.setdefault(kind, []).append(path)
    return groups


def prior(read, ref):
    """Only use a previous coverage claim if actual output bytes match it."""
    try:
        data = read(ref, META)
    except FileNotFoundError:
        # A genuine pre-manifest snapshot may lack these artifacts. A missing
        # manifest next to a managed packet cannot reset its obligations.
        try:
            legacy = strict_json(raw(read(ref, MACHINE)))
        except FileNotFoundError:
            return None
        if not isinstance(legacy,dict) or "publication_context" in legacy:
            raise ValueError("managed packet missing manifest")
        return None
    obj = strict_json(raw(data))
    if not isinstance(obj, dict) or obj.get("schema") != SCHEMA:
        raise ValueError("unknown publication manifest")
    coverage, implementation = pin(obj["coverage_commit"]), pin(obj["tool_commit"])
    expected = obj["payload_sha256"]
    if set(expected) != {PHONE, MACHINE}:
        raise ValueError("manifest must describe the two managed payloads")
    if any(digest(read(ref, path)) != expected[path] for path in (PHONE, MACHINE)):
        raise ValueError("previous published payload differs from manifest")
    machine = strict_json(raw(read(ref, MACHINE)))
    if machine.get("head") != coverage or machine.get("execution_authorized") is not False:
        raise ValueError("machine payload coverage or effect boundary mismatches manifest")
    if machine.get("repository", PUBLIC) != PUBLIC:
        raise ValueError("publication repository mismatch")
    return {"coverage_commit": coverage, "tool_commit": implementation, "manifest": obj,
            "pending": continuity.obligations(machine)}


def frozen_head(head, expected):
    try:
        return pin(head()) == expected
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return False


def status_packet(packet, source):
    if not isinstance(packet, dict) or packet.get("head") != source:
        return "PACKET_SOURCE_MISMATCH"
    if (packet.get("execution_authorized") is not False or packet.get("originals")
            or packet.get("phase") != "independent_first"):
        return "PUBLIC_PACKET_BOUNDARY"
    private = packet.get("private_sources", {})
    if not isinstance(private, dict) or any(
        not isinstance(v, dict) or v.get("embedded") is not False or
        set(v) - {"status", "embedded", "expected_sha256"} for v in private.values()
    ):
        return "PUBLIC_PACKET_BOUNDARY"
    diagnostics = packet.get("diagnostics", [])
    if not isinstance(diagnostics, list) or any(not isinstance(x, dict) for x in diagnostics):
        return "DIAGNOSTICS_MALFORMED"
    # Required-source failures must restrict the published packet. Optional
    # history notices, even if item availability is unknown, are not a veto.
    if any(x.get("severity") in ("blocking", "conflict", "needs_sync") for x in diagnostics):
        return "PACKET_BLOCKED"
    tracked = {x["code"] for x in diagnostics if x.get("severity") in ("advisory", "deferred")
               and isinstance(x.get("code"), str)}
    if set(packet.get("gaps", ())) - tracked or set(packet.get("conflicts", ())) - tracked:
        return "PACKET_BLOCKED"
    g = packet.get("governance")
    if not isinstance(g, dict) or g.get("blocking") or g.get("patch"):
        return "GOVERNANCE_NOT_CLEAR"
    if packet.get("delta", {}).get("status") not in ("compared", "equal"):
        return "DELTA_UNVERIFIED"
    return None


def prepare(*, expected_head, source, implementation, head, read, compare,
            collect, render, governance_plan, bootstrap_base=None):
    """Return a reviewed, fixed-target plan; never writes or chooses authority.

    `read(ref,path)` must distinguish definite FileNotFoundError from transport
    uncertainty; `compare` must validate exact base/head, ancestry and full
    inventory, and include both names when a path moves. `collect` must collect
    immutable `(source, base)` in brief and without private original arguments.
    `governance_plan` receives source plus a callback that rechecks remote head.
    """
    expected_head, source, implementation = map(pin, (expected_head, source, implementation))
    result = {"expected_head": expected_head, "source": source, "tool_commit": implementation,
              "files": {}, "writes": False, "execution_authorized": False}

    def finish(status, **kw):
        if not frozen_head(head, expected_head):
            return {**result, "status": "HEAD_MOVED_OR_UNVERIFIED"}
        return {**result, **kw, "status": status}

    if not frozen_head(head, expected_head):
        return {**result, "status": "HEAD_MOVED_OR_UNVERIFIED"}
    try:
        # No forced rewrite or history fork of the existing archive is allowed.
        if source != expected_head:
            delta(compare, expected_head, source)
        previous = prior(read, expected_head)
        if previous is None and bootstrap_base is None:
            return finish("BOOTSTRAP_BASE_REQUIRED")
        base = previous["coverage_commit"] if previous else pin(bootstrap_base)
        paths = delta(compare, base, source)
        if previous and previous["pending"] and source != expected_head and prior(read, source) != previous:
            return finish("PUBLICATION_INPUT_CHANGED", coverage_commit=base)
        if previous and paths <= MANAGED and previous["tool_commit"] == implementation:
            # A validated current pack's own publication cannot recursively
            # trigger another run. Verify that source did not tamper with it.
            source_previous = previous if source == expected_head else prior(read, source)
            if source_previous == previous:
                return finish("NO_RELEVANT_CHANGE", coverage_commit=base)
        gov = governance_plan(source, lambda: source if frozen_head(head, expected_head) else "")
        gstatus = gov.get("status")
        if gstatus == "READY_FOR_REVIEWED_CAS":
            # Do not render an as-if-governance-synced STATE at the old pin.
            before = raw(read(source, STATE))
            after = raw(gov.get("updated_text"))
            if (gov.get("path") != STATE or digest(before) != gov.get("expected_sha256")
                    or not mirror_only(before, after)
                    or not isinstance(gov.get("diff"), str) or not gov["diff"]):
                return finish("GOVERNANCE_PLAN_MISMATCH")
            return finish("GOVERNANCE_SYNC_REQUIRED", state_path=STATE,
                          expected_state_sha256=digest(before), state_text=after.decode("utf-8"),
                          review_diff=gov["diff"], coverage_commit=base)
        if gstatus != "NO_CHANGE":
            return finish("GOVERNANCE_HOLD", reason=gstatus, coverage_commit=base)
        packet = collect(source, base)
        if problem := status_packet(packet, source):
            return finish(problem, coverage_commit=base)
        if not continuity.publication_preserves(previous, packet, read):
            return finish("RECEIPT_CONTINUITY_HOLD", coverage_commit=base)
        meta = {"schema": SCHEMA, "coverage_commit": source, "tool_commit": implementation,
                "previous_coverage_commit": base, "archive_parent_at_prepare": expected_head,
                "latest_engineering_snapshot_at_prepare": source,
                "publication_commit_resolved_from": PUB_HISTORY,
                "live_head_resolved_from": BRANCH_URL,
                "change_kinds": sorted(change_kinds(paths))}
        text = render(packet)
        mobile = (f"> DF-AEM 发布：覆盖 `{source}`；工具 `{implementation}`。"
                  f" [发布记录]({PUB_HISTORY}) · [当前分支]({BRANCH_URL})。"
                  "\n> 静态包仅覆盖所示提交；核实更新与失败后再用于当前判断。\n\n" + text)
        machine = {**packet, "publication_context": meta}
        files = {PHONE: mobile, MACHINE: json.dumps(machine,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n"}
        manifest = {**meta, "payload_sha256": {p: digest(v) for p, v in files.items()}}
        files[META] = encode(manifest)
        return finish("READY_TO_ARCHIVE", files=files, coverage_commit=source,
                      changed=change_kinds(paths))
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        # Previous live outputs remain untouched. A failed read is not a no-op.
        return finish("SOURCE_OR_DELTA_UNVERIFIED")


def mirror_only(before, after):
    """Governance guard independent of the mirror-computation adapter."""
    p, q = strict_json(before), strict_json(after)
    current = ("global_state", "baseline", "governance")
    def drop(obj):
        for part in current:
            obj = obj[part]
        return [obj.pop(k, None) for k in ("current_clause_C", "current_clause_F")]
    first, second = drop(p), drop(q)
    policy = (".handoff/governance/prompt-generation-policy.md",
              ".handoff/governance/global-awareness-and-direction-calibration-policy.md")
    for a, b, expected_path in zip(first, second, policy):
        if a == b:
            continue
        if (not isinstance(a, dict) or not isinstance(b, dict)
                or set(a) != set(b)
                or any(a.get(k) != v for k, v in b.items() if k not in ("version", "ref", "path"))
                or not isinstance(b.get("version"), str) or not b["version"]
                or not isinstance(b.get("ref"), str) or not re.fullmatch(r"[a-f0-9]{40}", b["ref"])
                or b.get("path") != expected_path):
            return False
    return first != second and p == q


def freshness(head, read, compare, locate_publication=None):
    """Verify stable phone input without consuming or modifying it."""
    try:
        snapshot = pin(head())
    except (TypeError, ValueError, KeyError, OSError, RuntimeError):
        return {"observed_head": None, "status": "HEAD_MOVED_OR_UNVERIFIED",
                "publication_commit": None, "execution_authorized": False}
    result = {"observed_head": snapshot, "status": "STALE_OR_UNVERIFIED",
              "publication_commit": None, "execution_authorized": False}
    try:
        previous = prior(read, snapshot)
        if previous is None:
            return {**result, "status": "NO_VERIFIED_PUBLICATION_MANIFEST"}
        coverage = previous["coverage_commit"]
        result.update(coverage_commit=coverage, tool_commit=previous["tool_commit"])
        changes = delta(compare, coverage, snapshot)
        result.update(changed=change_kinds(changes))
        if locate_publication:
            publication = pin(locate_publication(snapshot, META))
            if not delta(compare, publication, snapshot).intersection(MANAGED):
                if prior(read, publication) == previous:
                    result["publication_commit"] = publication
        if not frozen_head(head, snapshot):
            return {**result, "status": "HEAD_MOVED_OR_UNVERIFIED"}
        if changes <= MANAGED:
            return {**result, "status": "COVERED_EXCEPT_VERIFIED_PUBLICATION"}
        return {**result, "status": "CHANGED_SINCE_COVERAGE"}
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return result


def verify_publication(plan, published, *, head, read, compare):
    """Readback helper for the existing non-force writer; never replay a write."""
    if plan.get("status") != "READY_TO_ARCHIVE" or set(plan.get("files", {})) != MANAGED:
        return False
    try:
        pin(published)
        return (frozen_head(head, published)
                and delta(compare, plan["source"], published) <= MANAGED
                and all(raw(read(published, p)) == raw(plan["files"][p]) for p in MANAGED)
                and frozen_head(head, published))
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError, ValueError):
        return False


def main():
    import aem002
    import aem002_delta
    import aem002_governance
    import strategy
    from urllib.parse import quote
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=("prepare", "freshness"))
    p.add_argument("--git-dir", required=True, help="trusted project mirror with pinned objects")
    p.add_argument("--expected-head")
    p.add_argument("--source")
    p.add_argument("--tool")
    p.add_argument("--bootstrap-base")
    args = p.parse_args()
    transport = aem002.git_transport(args.git_dir)
    head = lambda: strategy.remote_head(transport)
    def read(ref, path):
        ref = pin(ref)
        scoped_paths([path])
        if path in (META, MACHINE):
            listing = aem002.git_output(args.git_dir, "ls-tree", "--full-tree", "-z", ref, "--", path)
            if not listing:
                raise FileNotFoundError(path)
            if not listing.startswith(b"100644 blob ") or listing.count(b"\0") != 1:
                raise ValueError("publication manifest is not a single regular file")
        return transport(strategy.RAW + ref + "/" + quote(path, safe="/"))
    def compare(base, source):
        body = strict_json(transport(strategy.API + "compare/" + pin(base) + "..." + pin(source)))
        changes, issues = aem002_delta.compare_data(body, base, source)
        return not issues, sorted({p for row in changes for p in
                                  (row["path"], row.get("previous_path")) if p is not None})
    if args.command == "freshness":
        def locate(snapshot, path):
            return aem002.git_output(args.git_dir, "log", "-1", "--format=%H", snapshot, "--", path).decode().strip()
        result = freshness(head, read, compare, locate)
    else:
        if not (args.expected_head and args.source and args.tool):
            p.error("prepare requires --expected-head, --source and --tool")
        result = prepare(expected_head=args.expected_head, source=args.source,
            implementation=args.tool, head=head, read=read, compare=compare,
            collect=lambda ref, base: aem002.make_packet(at=ref, base=base, read=transport),
            render=aem002.markdown, bootstrap_base=args.bootstrap_base,
            governance_plan=lambda ref, h: aem002_governance.prepare_update(read, ref, h))
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(encode(result))
    return 0 if result["status"] in ("READY_TO_ARCHIVE", "NO_RELEVANT_CHANGE",
           "COVERED_EXCEPT_VERIFIED_PUBLICATION", "GOVERNANCE_SYNC_REQUIRED") else 2


if __name__ == "__main__":
    sys.exit(main())
