"""DF-AEM-001 local index and state. No remote/actions/acceptance authority.
Input heads must be refreshed externally from GitHub before each current use.
Example: python nav.py heads.json (branch->full commit SHA JSON object).
The SQLite journal belongs in a private local directory, not a public commit.
"""
import argparse
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from urllib.parse import quote

REPO = "eleancorleone-png/DistillFlow"
BASELINES = {
    "W07": ("dev-handoff", "90f5eab9e87855ec9292960e1dd166309566e2ed"),
    "CAR": ("experiment/chatagent-runtime", "f13bc41b4082b5f1ea314289d0a1d95ddd40b07f"),
}
HISTORICAL = [".handoff/STATE.json", ".handoff/NEXT_TASK.json"]
NAV_SOURCE = ".handoff/MAINLINE-AUDIT-NAVIGATION-20261212.md"
TECH = ("not_run", "blocked", "actual_run", "static_pass", "unverified", "failed")
ARCHIVE = ("pending", "blocked", "unverified", "readback_pending", "review_pending", "gate_pending")


def _check(value, pattern):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise ValueError("invalid identifier")
    return value


def _sha(value):
    return _check(value, "[a-f0-9]{40}")


def _url(sha):
    return "https://github.com/" + REPO + "/tree/" + _sha(sha)


def index(heads):
    """All observed branches, with explicit missing tracks and historical pins."""
    if not isinstance(heads, dict):
        raise ValueError("branch map required")
    tracks = {}
    for project, (branch, pin) in BASELINES.items():
        tracks[project] = dict(branch=branch, audit=pin, audit_url=_url(pin),
                               observed=heads.get(branch), available=branch in heads)
    return dict(repository=REPO, tracks=tracks, historical_only=HISTORICAL[:],
                prior_navigation=_url(BASELINES["W07"][1]) + "/" + NAV_SOURCE,
                branches=[dict(branch=b, commit=s, url=_url(s)) for b, s in sorted(heads.items())],
                execution_authorized=False)


def select(heads, project, version, path=""):
    branch, audit = BASELINES[project]
    if version == "audit":
        sha = audit
    elif version == "observed":
        sha = _sha(heads[branch])
    else:
        raise ValueError("choose audit or observed; no default")
    url = _url(sha)
    if path:
        if "\\" in path or any(p in ("", ".", "..") for p in path.split("/")):
            raise ValueError("invalid path")
        url += "/" + quote(path, safe="/")
    return dict(project=project, branch=branch, commit=sha, version=version, url=url,
                historical_only=version == "audit" or path in HISTORICAL,
                existence_verified=False, execution_authorized=False)


def _event(db, project, heads):
    route = select(heads, project, "observed")
    previous = "0" * 64
    last = None
    seq = 0
    for n, raw, digest in db.execute(
            "SELECT seq,body,digest FROM journal WHERE project=? ORDER BY seq", (project,)):
        event = json.loads(raw)
        if (n != seq + 1 or event["revision"] != n or event["previous"] != previous
                or event["project"] != project or event["branch"] != route["branch"]
                or hashlib.sha256(raw.encode()).hexdigest() != digest):
            raise ValueError("journal integrity failure")
        last, seq, previous = event, n, digest
    return dict(revision=seq, token=previous, state=last,
                stale=bool(last and last["commit"] != route["commit"]),
                observed=route["commit"], execution_authorized=False, closed=False)


def _db(path):
    db = sqlite3.connect(path, timeout=5)
    db.execute("CREATE TABLE IF NOT EXISTS journal(project TEXT,seq INTEGER,body TEXT,"
               "digest TEXT,PRIMARY KEY(project,seq))")
    return db


def status(path, project, heads):
    """Local snapshot only; stale snapshots are never a current NEXT_TASK."""
    with closing(_db(path)) as db:
        out = _event(db, project, heads)
        out["next_task"] = None if out["stale"] or not out["state"] else out["state"]["next_task"]
        return out


def publish(path, heads, project, expected_commit, expected_token, task, next_task,
            technical, archive):
    """Local CAS. Reconcile stale data before updating. No close operation by design.
    A commit change requires a fresh caller-supplied head and prior journal token.
    Hash chain detects accidental corruption, not privileged edits or truncation.
    """
    route = select(heads, project, "observed")
    if route["commit"] != _sha(expected_commit):
        raise ValueError("branch moved")
    if technical not in TECH or archive not in ARCHIVE:
        raise ValueError("no terminal grant or unknown status")
    for ident in (task, next_task):
        _check(ident, r"[a-zA-Z0-9][a-zA-Z0-9_:.\-]{0,159}")
    payload = dict(project=project, branch=route["branch"], commit=expected_commit,
                   task=task, next_task=next_task, technical=technical, archive=archive)
    with closing(_db(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        before = _event(db, project, heads)
        old = before["state"]
        if old and all(old[k] == v for k, v in payload.items()) and expected_token in (
                before["token"], old["previous"]):
            return before
        if before["token"] != expected_token:
            raise ValueError("concurrent state change")
        seq = before["revision"] + 1
        payload.update(revision=seq, previous=expected_token)
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        db.execute("INSERT INTO journal VALUES(?,?,?,?)",
                   (project, seq, raw, hashlib.sha256(raw.encode()).hexdigest()))
        return _event(db, project, heads)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("heads")
    parser.add_argument("--state", help="local journal for both projects")
    args = parser.parse_args()
    with open(args.heads, encoding="utf-8") as src:
        refs = json.load(src)
    output = index(refs)
    if args.state:
        output["snapshots"] = {p: status(args.state, p, refs) for p in BASELINES}
    print(json.dumps(output, sort_keys=True, indent=2))
