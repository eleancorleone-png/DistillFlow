"""Safely export exact bytes of only the fixed public AEM prepare products."""
from base64 import b64encode
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import sys

PREFIX = ".handoff/governance/prompt-workflow/"
PATHS = {
    "phone": PREFIX + "aem-facts.md",
    "machine": PREFIX + "aem-facts.json",
    "meta": PREFIX + "aem-facts-meta.json",
}
MAX_TOTAL = 600 * 1024
WIDTH = 720


def require(ok):
    if not ok:
        raise ValueError("export binding or boundary")


def parse(raw):
    def pairs(items):
        out = {}
        for key, value in items:
            require(key not in out)
            out[key] = value
        return out

    def invalid(_):
        raise ValueError("invalid JSON number")

    out = json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid)
    require(type(out) is dict)
    return out


def digest(raw):
    return sha256(raw).hexdigest()


def main():
    _, fresh_file, plan_file, source, tool = sys.argv
    require(all(re.fullmatch(r"[0-9a-f]{40}", pin) for pin in (source, tool)))
    fresh = parse(Path(fresh_file).read_bytes())
    plan = parse(Path(plan_file).read_bytes())
    require(fresh.get("observed_head") == source and
            fresh.get("execution_authorized") is False)
    status = plan["status"]
    require(isinstance(status, str) and bool(re.fullmatch(r"[A-Z_]{2,64}", status)))
    print("AEM_STATUS", source, tool, status, flush=True)
    if status == "NO_RELEVANT_CHANGE":
        require(not plan.get("files") and plan.get("writes") is False and
                plan.get("execution_authorized") is False)
        return 0
    if status != "READY_TO_ARCHIVE":
        require(not plan.get("files"))
        # In particular, never print GOVERNANCE_SYNC_REQUIRED state_text/diff.
        return 2
    require(plan.get("expected_head") == plan.get("source") == plan.get("coverage_commit")
            == source and plan.get("tool_commit") == tool
            and plan.get("writes") is False and plan.get("execution_authorized") is False)
    files = plan["files"]
    require(set(files) == set(PATHS.values()) and all(type(v) is str for v in files.values()))
    bodies = {kind: files[path].encode("utf-8", "strict") for kind, path in PATHS.items()}
    require(all(bodies.values()) and sum(map(len, bodies.values())) <= MAX_TOTAL)
    meta, machine = parse(bodies["meta"]), parse(bodies["machine"])
    require(meta["coverage_commit"] == source and meta["tool_commit"] == tool
            and meta["archive_parent_at_prepare"] == source)
    require(meta["payload_sha256"] == {PATHS[k]: digest(bodies[k]) for k in ("phone", "machine")})
    require(machine["head"] == source and machine["execution_authorized"] is False
            and machine["phase"] == "independent_first" and not machine.get("originals"))
    private = machine["private_sources"]
    require(type(private) is dict and all(type(x) is dict and x.get("embedded") is False
            and set(x) <= {"embedded", "status", "expected_sha256"} for x in private.values()))

    for kind, body in bodies.items():
        encoded = b64encode(body).decode("ascii")
        chunks = [encoded[i:i + WIDTH] for i in range(0, len(encoded), WIDTH)]
        blob = sha1(("blob " + str(len(body)) + "\0").encode("ascii") + body,
                    usedforsecurity=False).hexdigest()
        print("AEM_BEGIN", kind, len(chunks), len(body), digest(body), blob)
        for index, chunk in enumerate(chunks):
            print("AEM_CHUNK", kind, index, chunk)
    print("AEM_END", source, tool, len(bodies), flush=True)
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        print("AEM_EXPORT_HOLD", file=sys.stderr)
        code = 2
    raise SystemExit(code)
