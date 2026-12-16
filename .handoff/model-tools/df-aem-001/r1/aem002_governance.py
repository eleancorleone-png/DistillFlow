"""Deterministic reads and guarded proposals for DistillFlow governance mirrors.

AGENTS' explicit current table is a locator, not itself proof of new authority.
Policy bytes at their declared fixed refs must agree with the snapshot copy,
where there is a snapshot copy. Read-only inspection never consults a live
branch. Only the pre-existing C/F STATE mirror fields can be proposed for
sync. Callers write through their existing expected-parent archive path.
"""
from __future__ import annotations

from difflib import unified_diff
from hashlib import sha256
import json
import re
from collections.abc import Callable

AGENTS = ".handoff/AGENTS.md"
STATE = ".handoff/STATE.json"
NEXT = ".handoff/NEXT_TASK.json"
WORKFLOW = ".handoff/governance/prompt-workflow/workflow.json"
WORKFLOW_README = ".handoff/governance/prompt-workflow/README.md"
AEM_ENTRY = ".handoff/model-tools/v1/source/df_tool_registry/README.md"
BASE = ".handoff/governance/"
POLICIES = {
    "A": "history/DF-AGENT-LIFECYCLE-PROMPTS-001.md",
    "B": "history/DF-AGENT-LIFECYCLE-PROMPTS-001.md",
    "C": BASE + "prompt-generation-policy.md",
    "D": BASE + "dynamic-parallelism-and-blocker-resolution-policy.md",
    "E": BASE + "contract-challenge-and-constraint-deadlock-policy.md",
    "F": BASE + "global-awareness-and-direction-calibration-policy.md",
    "PHILOSOPHY": BASE + "core-design-philosophy.md",
}
DEFAULT_REPO = "eleancorleone-png/DistillFlow"
_HEX = r"[0-9a-f]{40}"
_ID = r"[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+"
_VER = r"\d+(?:\.\d+)+"
_TABLE_VERSION = re.compile(r"(?i)(?:DF-PHILOSOPHY-001\s+)?v(" + _VER + r")\b")
_BODY_VERSION = re.compile(r"^\s*(?:-\s+)?版本[：:]\s*(" + _VER + r")(?=\s|[（(]|$)", re.M)
_FIXED_LINK = re.compile(r"\[" + chr(96) + r"([^" + chr(96) + r"]+)" + chr(96)
                         + r"\s*@\s*" + chr(96) + r"(" + _HEX + r")" + chr(96)
                         + r"\]\(https://github\.com/(" + _ID + r")/blob/("
                         + _HEX + r")/([^()]+)\)")
_STRATEGY_REQUIRED = ("covered_through", "workflow", "receipt", "execution_authorized")
_MAX_BYTES = 1024 * 1024


def _raw(value):
    if isinstance(value, str):
        value = value.encode("utf-8")
    if not isinstance(value, bytes) or not value or len(value) > _MAX_BYTES:
        raise ValueError("empty, unsupported or excessive response")
    if value.startswith(b"GitHub API error "):
        raise ValueError("connector returned an error, not an artifact")
    return value


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def _json(body):
    def reject(_):
        raise ValueError("non-finite number")

    obj = json.loads(body, object_pairs_hook=_unique_pairs, parse_constant=reject)
    if not isinstance(obj, dict):
        raise ValueError("not an object")
    return obj


def _get(obj, *path):
    for key in path:
        if not isinstance(obj, dict):
            return None
        obj = obj.get(key)
    return obj


def _series(clause, body):
    if clause in ("E", "F"):
        expr = rf"^[ \t]*(?:#[#]{{1,5}}[ \t]+)?{clause}\.(\d+)(?:[ \t]|$)"
    elif clause in ("C", "D"):
        expr = r"^##[ \t]+(\d+)\.[ \t]"
    else:
        return []
    return sorted({int(x) for x in re.findall(expr, body, re.M)})


def _label_versions(clause, label, body):
    """Recognise the existing version and section conventions; ambiguity holds."""
    series = _series(clause, body)
    if clause in ("C", "D", "E", "F"):
        if not series or series != list(range(1, series[-1] + 1)):
            return None
    if clause in ("E", "F"):
        range_expr = rf"(?<![\w.]){clause}\.1\s*[-–—~]\s*{clause}\.(\d+)\b"
        matches = re.findall(range_expr, label)
        if matches != [str(series[-1])]:
            return None
    if clause == "F":
        if _BODY_VERSION.search(body):
            return None  # An unregistered new version convention requires review.
        return f"F.1–F.{series[-1]}"
    if clause == "C":
        scope = re.findall(r"§\s*1\s*[-–—~]\s*(\d+)\b", label)
        if scope and scope != [str(series[-1])]:
            return None
    if clause == "D":
        scope = re.findall(r"§\s*(\d+)\b", label)
        if scope and scope != [str(series[-1])]:
            return None
    label_match = _TABLE_VERSION.match(label)
    actual = _BODY_VERSION.findall(body)
    if not label_match or actual != [label_match[1]]:
        return None
    if clause in ("A", "B") and not (
        "DF-AGENT-LIFECYCLE-PROMPTS-001" in body and re.search(rf"^## {clause}\.", body, re.M)
    ):
        return None
    if clause == "PHILOSOPHY" and "DF-PHILOSOPHY-001" not in body:
        return None
    return label_match[1]


def audit(read: Callable, snapshot: str, repository: str = DEFAULT_REPO, *,
          observed_head: str | None = None) -> dict:
    """Read pinned artifacts; read(ref, path) returns exact UTF-8 bytes/text.

    A failed/missing optional surface is reported, not silently considered
    consistent; authority disputes are blockers, not automatic sync inputs.
    No URLs are followed from prose. Only explicit same-repo governance rows
    and known cross-surface roles are retrieved.
    """
    if not isinstance(snapshot, str) or not re.fullmatch(_HEX, snapshot):
        raise ValueError("snapshot must be an immutable 40-hex commit")
    if not isinstance(repository, str) or not re.fullmatch(_ID, repository):
        raise ValueError("invalid repository")
    findings, authorities, patch, dependencies = [], {}, [], []
    cache: dict[tuple[str, str], bytes | None] = {}

    def finding(code, path, severity, **detail):
        findings.append({"code": code, "path": path, "severity": severity, **detail})

    def fetch(ref, path):
        key = (ref, path)
        if key not in cache:
            try:
                data = _raw(read(ref, path))
                data.decode("utf-8")
                cache[key] = data
            except Exception:
                cache[key] = None
        return cache[key]

    def as_json(path, required=True):
        data = fetch(snapshot, path)
        if data is None:
            finding("READ_UNAVAILABLE", path, "blocking" if required else "unverified")
            return {}
        try:
            return _json(data)
        except (UnicodeError, ValueError):
            finding("INVALID_JSON", path, "blocking")
            return {}

    if observed_head is not None and observed_head != snapshot:
        finding("HEAD_MOVED", "dev-handoff", "blocking", expected=snapshot, observed=observed_head)

    state, next_task = as_json(STATE), as_json(NEXT)
    body = fetch(snapshot, AGENTS)
    if body is None:
        finding("READ_UNAVAILABLE", AGENTS, "blocking")
        agents = ""
    else:
        agents = body.decode()

    rows: dict[str, list[tuple[str, str]]] = {name: [] for name in POLICIES}
    for line in agents.splitlines():
        cells = [cell.strip() for cell in line.strip().split("|")]
        if len(cells) > 4 and cells[0] == "":
            clause = "PHILOSOPHY" if cells[1] == "核心设计" else cells[1]
            if clause in rows:
                rows[clause].append((cells[2], cells[3]))

    for clause, items in rows.items():
        canonical = POLICIES[clause]
        dependencies.append({"clause": clause, "path": canonical, "surfaces": [AGENTS, STATE]
                             if clause in ("C", "F") else [AGENTS]})
        if len(items) != 1:
            finding("AUTHORITY_ROW_MISSING_OR_AMBIGUOUS", AGENTS, "blocking", clause=clause,
                    row_count=len(items))
            continue
        label, link = items[0]
        match = _FIXED_LINK.fullmatch(link)
        if not match or match[1] != canonical or match[5] != canonical or match[2] != match[4] or (
            match[3].lower() != repository.lower()
        ):
            finding("AUTHORITY_REF_PATH_OR_REPOSITORY_MISMATCH", AGENTS, "blocking", clause=clause)
            continue
        pin = match[4]
        data = fetch(pin, canonical)
        if data is None:
            finding("AUTHORITY_ORIGINAL_UNAVAILABLE", canonical, "blocking", clause=clause, ref=pin)
            continue
        version = _label_versions(clause, label, data.decode())
        if version is None:
            finding("AUTHORITY_VERSION_OR_SECTION_MISMATCH", canonical, "blocking", clause=clause,
                    ref=pin, declared=label)
            continue
        # A and B are explicitly fixed external-to-dev-handoff lifecycle
        # originals. Other rows describe files also present on dev-handoff.
        if clause not in ("A", "B"):
            current = fetch(snapshot, canonical)
            if current is None or current != data:
                finding("AUTHORITY_SNAPSHOT_DIVERGES_OR_UNAVAILABLE", canonical, "blocking",
                        clause=clause, declared_ref=pin,
                        pinned_sha256=sha256(data).hexdigest(),
                        snapshot_sha256=sha256(current).hexdigest() if current is not None else None)
                continue
        authorities[clause] = {
            "version": version, "ref": pin, "path": canonical, "sha256": sha256(data).hexdigest(),
            "verification": "pinned_lifecycle_original" if clause in ("A", "B")
            else "pinned_original_matches_snapshot",
        }

    if {"A", "B"}.issubset(authorities) and (
        authorities["A"]["ref"] != authorities["B"]["ref"]
        or authorities["A"]["sha256"] != authorities["B"]["sha256"]
    ):
        finding("LIFECYCLE_ROWS_DISAGREE", AGENTS, "blocking")
    if "C" in authorities:
        calls = re.findall(r"(?i)\[Clause C v(" + _VER + r")\b[^\]]*\]\(\./governance/"
                           r"prompt-generation-policy\.md\)", agents)
        if any(value != authorities["C"]["version"] for value in calls):
            finding("CURRENT_C_PROSE_DISAGREES", AGENTS, "blocking")

    source = _get(state, "global_state", "baseline", "governance")
    if not isinstance(source, dict):
        finding("GOVERNANCE_MIRROR_UNAVAILABLE", STATE, "unverified")
    else:
        unified = source.get("unified_entry")
        if unified is not None and (
            not isinstance(unified, str) or unified.partition("#")[0] != AGENTS
        ):
            finding("GOVERNANCE_ENTRYPOINT_DISAGREES", STATE, "blocking")
        for clause in ("C", "F"):
            key = f"current_clause_{clause}"
            old = source.get(key)
            if clause not in authorities:
                continue
            if key not in source:
                finding("GOVERNANCE_MIRROR_FIELD_NOT_REGISTERED", STATE, "unverified", clause=clause)
                continue
            if not isinstance(old, dict) or any(k not in old for k in ("version", "ref", "path")):
                finding("GOVERNANCE_MIRROR_SCHEMA_UNRECOGNISED", STATE, "blocking", clause=clause)
                continue
            for field in ("version", "ref", "path"):
                value = authorities[clause][field]
                if old[field] != value:
                    pointer = f"/global_state/baseline/governance/{key}/{field}"
                    finding("DERIVED_GOVERNANCE_DRIFT", STATE, "needs_sync", clause=clause,
                            field=field, observed=old[field], expected=value)
                    patch.append({"path": STATE, "pointer": pointer, "old": old[field], "new": value})

    sn, nn = state.get("strategy_navigation"), next_task.get("strategy_navigation")
    if isinstance(sn, dict) and isinstance(nn, dict):
        for field in _STRATEGY_REQUIRED:
            if field in sn and field in nn and sn[field] != nn[field]:
                finding("STRATEGY_NAVIGATION_DISAGREES", NEXT, "blocking", field=field)
        for p, value in ((STATE, sn), (NEXT, nn)):
            if value.get("workflow") not in (None, "governance/prompt-workflow/README.md"):
                finding("WORKFLOW_ENTRYPOINT_DISAGREES", p, "blocking")
            if "execution_authorized" in value and value["execution_authorized"] is not False:
                finding("NAVIGATION_CLAIMS_AUTHORIZATION", p, "blocking")

    workflow = as_json(WORKFLOW, required=False)
    readme, tool_guide = fetch(snapshot, WORKFLOW_README), fetch(snapshot, AEM_ENTRY)
    if workflow:
        live_paths = _get(workflow, "live", "paths")
        if (_get(workflow, "live", "ref") != "dev-handoff"
            or not isinstance(live_paths, list)
            or any(not isinstance(item, str) for item in live_paths)
            or sorted(live_paths) != sorted((STATE, NEXT, AGENTS))):
            finding("WORKFLOW_LIVE_NAVIGATION_DISAGREES", WORKFLOW, "blocking")
        aem_ref, aem_path = _get(workflow, "aem", "ref"), _get(workflow, "aem", "path")
        if not (isinstance(aem_ref, str) and isinstance(aem_path, str)
                and re.fullmatch(r"[A-Za-z0-9_/-]+", aem_ref)
                and re.fullmatch(r"[A-Za-z0-9_/-]+\.md", aem_path)):
            finding("WORKFLOW_AEM_LOCATOR_INVALID", WORKFLOW, "blocking")
        else:
            for surface, material in ((WORKFLOW_README, readme), (AEM_ENTRY, tool_guide)):
                if material is None:
                    finding("READ_UNAVAILABLE", surface, "unverified")
                    continue
                # Compare locator declarations only. Resolving a floating AEM
                # branch during a historical replay would contaminate it.
                urls = re.findall(r"https://github\.com/" + re.escape(repository)
                                  + r"/blob/(aem/[^)\s]+)/([^/)\s]+\.md)", material.decode())
                if not urls:
                    finding("AEM_LOCATOR_NOT_FOUND", surface, "unverified")
                elif any(aem_ref != ref or aem_path != path for ref, path in urls):
                    finding("AEM_LOCATOR_DISAGREES", surface, "blocking")
        for field in ("entry", "check"):
            path = _get(workflow, "strategy", field)
            if not isinstance(path, str) or not re.fullmatch(r"\.handoff/[A-Za-z0-9_./-]+\.py", path
                ) or any(part in ("", ".", "..") for part in path[len(".handoff/"):].split("/")):
                finding("WORKFLOW_TOOL_LOCATOR_INVALID", WORKFLOW, "blocking", field=field)
            elif fetch(snapshot, path) is None:
                finding("WORKFLOW_TOOL_UNAVAILABLE", path, "unverified", field=field)

    # Returning a proposal is not permission to choose an ambiguous authority.
    blocking = any(item["severity"] == "blocking" for item in findings)
    manifest = [{"ref": ref, "path": path, "status": "read" if data is not None else "unverified",
                 "range": "whole", "sha256": sha256(data).hexdigest() if data is not None else None}
                for (ref, path), data in sorted(cache.items())]
    return {"snapshot": snapshot, "authorities": authorities, "checks": findings,
            "blocking": blocking, "patch": [] if blocking else patch, "dependencies": dependencies,
            "manifest": manifest, "authorization_granted": False, "writes": False,
            "scope": "pinned public governance metadata; does not infer applicability or adoption"}


def prepare_update(read: Callable, expected_head: str, actual_head: Callable[[], str],
                   repository: str = DEFAULT_REPO) -> dict:
    """Produce reviewable mirror-only patch for the caller's existing CAS write.

    Read live HEAD before and after verification, then return expected parent,
    original STATE SHA-256, proposed bytes as text, and unified diff. The
    receiving writer must again enforce the parent/head and original bytes
    at publish, use no force update and perform fixed readback. No liveness,
    write, governance adoption or execution authority is provided here.
    """
    if not isinstance(expected_head, str) or not re.fullmatch(_HEX, expected_head):
        raise ValueError("expected_head must be a full immutable commit")
    result = {"expected_head": expected_head, "path": STATE, "updated_text": None,
              "diff": None, "writes": False}
    def head_status():
        try:
            head = actual_head()
        except Exception:
            return "HEAD_UNVERIFIED"
        if not isinstance(head, str) or not re.fullmatch(_HEX, head):
            return "HEAD_UNVERIFIED"
        return "HEAD_MOVED" if head != expected_head else None

    if status := head_status():
        return {**result, "status": status}
    report = audit(read, expected_head, repository)
    failure = head_status()
    if failure:
        return {**result, "status": failure}
    if report["blocking"]:
        return {**result, "status": "AUTHORITY_HOLD", "checks": report["checks"]}
    if not report["patch"]:
        status = "READ_INCOMPLETE" if any(c["severity"] == "unverified" for c in report["checks"]
                                          ) else "NO_CHANGE"
        return {**result, "status": status}
    # Prevent mirroring in an archive whose downstream/navigation permission
    # surfaces couldn't be read. Analysis still reports the confirmed drift.
    if any(item["severity"] == "unverified" for item in report["checks"]):
        return {**result, "status": "READ_INCOMPLETE", "checks": report["checks"]}
    try:
        before = _raw(read(expected_head, STATE))
        obj = _json(before)
    except Exception:
        return {**result, "status": "STATE_CHANGED_OR_UNAVAILABLE"}
    expected_digest = next(item["sha256"] for item in report["manifest"]
                           if item["ref"] == expected_head and item["path"] == STATE)
    if sha256(before).hexdigest() != expected_digest:
        return {**result, "status": "STATE_CHANGED_OR_UNAVAILABLE"}
    for entry in report["patch"]:
        parent = _get(obj, *entry["pointer"].split("/")[1:-1])
        field = entry["pointer"].split("/")[-1]
        if parent[field] != entry["old"]:
            return {**result, "status": "STATE_CHANGED_OR_UNAVAILABLE"}
        parent[field] = entry["new"]
    updated = json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if status := head_status():
        return {**result, "status": status}
    diff = "".join(unified_diff(before.decode().splitlines(keepends=True),
                                updated.splitlines(keepends=True), STATE, STATE + " (proposed)"))
    return {**result, "status": "READY_FOR_REVIEWED_CAS", "expected_sha256": expected_digest,
            "updated_text": updated, "diff": diff, "patch": report["patch"]}
