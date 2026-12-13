"""AEM fixed-target, idempotent GitHub publication. Python stdlib only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

REPO = "eleancorleone-png/DistillFlow"
REMOTE = "https://github.com/" + REPO + ".git"
API = "https://api.github.com/repos/" + REPO
TARGET = "aem/repository-index"
REF = "/git/ref/heads/" + TARGET
UPDATE = "/git/refs/heads/" + TARGET
FILES = ("AEM-INDEX.md", "repository-index.json")
SOURCES = ("main", "dev-handoff", "w06-r1", "experiment/chatagent-runtime",
           "personal/token-and-migration-r1", "personal/w07-cloud-q01-q04-r1", "personal/w07-cloud-dual-r1", "personal/w07-cloud-dual-r2",
           "personal/w07-cloud-mainline-final-r1",
           "personal/w07-cloud-vertical-r1",
           "personal/w07-cloud-wread-r1",
           "personal/w07-cloud-wread-r2",
           "personal/w07-cloud-wread-r3",
           "research/mita-r1", "research-papers")

class Hold(RuntimeError):
    pass


def sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]{40}", value):
        raise Hold("invalid Git object identity")
    return value


def blob_id(content):
    return hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()


def git(*args, missing_ok=False):
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args],
                       check=False, capture_output=True, text=True, timeout=90,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if p.returncode == 0:
        return p.stdout.strip()
    if missing_ok and p.returncode == 1:
        return None
    raise Hold("git metadata operation failed")


def source_heads(remote):
    if git("remote", "get-url", "origin") != REMOTE:
        raise Hold("incorrect repository origin")
    if not remote:
        result = {}
        for name in SOURCES:
            value = git("rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{name}", missing_ok=True)
            if value is not None:
                result[name] = sha(value)
        return result
    requested = {"refs/heads/" + name: name for name in SOURCES}
    result = {}
    for line in git("ls-remote", "--refs", "origin", *requested).splitlines():
        parts = line.split("\t")
        if len(parts) != 2 or parts[1] not in requested or requested[parts[1]] in result:
            raise Hold("unexpected source head listing")
        result[requested[parts[1]]] = sha(parts[0])
    if set(result) != set(SOURCES):
        raise Hold("at least one configured public source ref is missing")
    return result


def fetch_sources():
    expected = source_heads(True)
    if source_heads(False):
        raise Hold("source fetch requires a fresh metadata checkout")
    git("fetch", "--filter=blob:none", "--no-tags", "--no-write-fetch-head", "--depth=1", "origin",
        *(f"refs/heads/{name}:refs/remotes/origin/{name}" for name in expected))
    if source_heads(False) != expected:
        raise Hold("source heads changed during fetch")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise Hold("unexpected GitHub redirect")


def request_factory(token):
    opener = build_opener(NoRedirect)
    def request(method, path, payload=None):
        req = Request(API + path, headers={"Accept": "application/vnd.github+json",
                      "Authorization": "Bearer " + token, "User-Agent": "distillflow-aem-index",
                      "Content-Type": "application/json"}, method=method,
                      data=None if payload is None else json.dumps(payload).encode())
        try:
            with opener.open(req, timeout=20) as r:
                data = r.read(1_000_001)
            if len(data) > 1_000_000:
                raise Hold("GitHub response exceeds limit")
            obj = json.loads(data)
            if not isinstance(obj, dict):
                raise Hold("unexpected GitHub response shape")
            return obj
        except HTTPError as exc:
            raise Hold(f"GitHub rejected {method} ({exc.code}); inspect target before any rerun") from None
        except (URLError, TimeoutError, ValueError) as exc:
            raise Hold(f"GitHub {method} outcome unavailable; inspect target before any rerun") from None
    return request


def target_head(api):
    row = api("GET", REF)
    if row.get("ref") != "refs/heads/" + TARGET or row.get("object", {}).get("type") != "commit":
        raise Hold("target ref response mismatches fixed branch")
    return sha(row["object"].get("sha"))


def root_tree(api, commit):
    obj = api("GET", "/git/commits/" + commit)
    if obj.get("sha") != commit:
        raise Hold("commit readback mismatch")
    return sha(obj.get("tree", {}).get("sha"))


def read_entries(api, tree, *, required=False):
    obj = api("GET", "/git/trees/" + tree)
    if obj.get("sha") != tree or obj.get("truncated") is not False or not isinstance(obj.get("tree"), list):
        raise Hold("target tree unavailable or truncated")
    entries = {}
    for entry in obj["tree"]:
        path = entry.get("path")
        if not isinstance(path, str) or path in entries:
            raise Hold("invalid or duplicate target tree path")
        if path in FILES and (entry.get("type"), entry.get("mode")) != ("blob", "100644"):
            raise Hold("managed output path is not a regular file")
        entries[path] = (entry.get("type"), entry.get("mode"), sha(entry.get("sha")))
    if required and not all(name in entries for name in FILES):
        raise Hold("index file missing after publication")
    return entries


def publish(api, outputs, source_unchanged):
    if set(outputs) != set(FILES) or any(type(data) is not bytes or not (0 < len(data) <= 131072) for data in outputs.values()):
        raise Hold("generated output does not match the two fixed files")
    head = target_head(api)
    tree = root_tree(api, head)
    old = read_entries(api, tree)
    desired = {name: ("blob", "100644", blob_id(outputs[name])) for name in FILES}
    entries = {**old, **desired}
    if not source_unchanged():
        raise Hold("source heads changed; no branch update")
    if old == entries:
        if target_head(api) != head:
            raise Hold("target moved during no-op verification")
        return "unchanged", head
    changes = [{"path": name, "mode": "100644", "type": "blob", "content": outputs[name].decode("utf-8")}
               for name in FILES if old.get(name) != desired[name]]
    new_tree = sha(api("POST", "/git/trees", {"base_tree": tree, "tree": changes}).get("sha"))
    if read_entries(api, new_tree, required=True) != entries:
        raise Hold("prepared tree changed paths outside publication contract")
    new_head = sha(api("POST", "/git/commits", {"message": "chore(aem): refresh repository index", "tree": new_tree,
                                               "parents": [head]}).get("sha"))
    if root_tree(api, new_head) != new_tree or not source_unchanged() or target_head(api) != head:
        raise Hold("source or destination changed before publication; no branch update")
    api("PATCH", UPDATE, {"sha": new_head, "force": False})
    if target_head(api) != new_head or root_tree(api, new_head) != new_tree or read_entries(api, new_tree, required=True) != entries:
        raise Hold("published ref or tree failed readback; do not replay")
    return "updated", new_head


def main():
    import runpy
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("fetch", "publish"))
    args = parser.parse_args()
    if args.command == "fetch":
        fetch_sources()
        return 0
    token = os.environ.pop("AEM_GITHUB_TOKEN", "")
    if not token or os.environ.get("GITHUB_REPOSITORY") != REPO or os.environ.get("GITHUB_REF") not in (
        "refs/heads/main",
    ):
        raise Hold("fixed publication worker context or token unavailable")
    expected = source_heads(False)
    if os.environ.get("GITHUB_REF") == "refs/heads/main" and git("rev-parse", "HEAD") != expected.get("main"):
        raise Hold("main workflow commit is no longer current")
    generator = runpy.run_path(str(Path(__file__).with_name("github_inventory.py")))["generate"]
    outputs = generator(Path.cwd())
    status, commit = publish(request_factory(token), outputs, lambda: source_heads(True) == expected)
    print(f"AEM_INDEX {status} {commit} readback=verified target={TARGET} files={len(FILES)}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (Hold, subprocess.TimeoutExpired, ValueError, OSError) as exc:
        print(f"AEM_INDEX HOLD: {exc}", file=sys.stderr)
        raise SystemExit(1)
