"""NC05 release selector, offline metadata only. stdin: one UTF-8 JSON object.
CLI: python -I -B nc05_release.py < manifest.json
Exit 0 = descriptor shape only, 2 = rejected. Neither permits execution.
No artifact bytes, signatures, reviewer independence or native facts verified.
"""
from hashlib import sha256
import json
import re
import sys

LIMIT = 16384
FIXED = {
    "schema": "nc05.release.v1",
    "operation": "Q04-PERSONAL-CARRIER-CHAR-NC05-v1",
    "profile_sha256": "d0100cedfe806f81c4b5f3c983dc9964961f655e7258386e397a6b052ad1b978",
    # SHA256 of compact sorted JSON projection: starts, objects, slots, scope_constraints
    "schedule_digest": "7194fb951e4ff76704b9f08da48e6e389817a73bfdd61dba22bd2a5d8e88fc83",
    "authority": "NONE", "install": False, "compile": False, "retry": 0,
}
ROLES = ("controller", "helper", "observer")
FIELDS = set(FIXED) | {"source_commit", "release_artifacts",
                       "loader_closure_digest", "policy_digest"}


def canonical(value):
    # Validated values are ASCII and exact integers only. Artifact order is fixed.
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      allow_nan=False).encode("ascii")


def require(ok):
    if not ok:
        raise ValueError("invalid descriptor")


def unique(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj)
        obj[key] = value
    return obj


def digest(value, width=64):
    require(type(value) is str and len(value) == width and
            value != "0" * width and re.fullmatch("[a-f0-9]+", value))


def select(raw):
    """Use raw bytes, never a pre-parsed mapping that has lost duplicate keys."""
    result = {"status": "HOLD_NO_EFFECT", "authority": "NONE", "eligible": False,
              "descriptor": "rejected", "verification": "unverified",
              "candidate_sha256": None, "envelope_sha256": None}
    try:
        require(type(raw) is bytes and 0 < len(raw) <= LIMIT)
        env = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        require(type(env) is dict and set(env) == {"candidate", "review"})
        c = env["candidate"]
        require(type(c) is dict and set(c) == FIELDS)
        for k, v in FIXED.items():
            require(type(c[k]) is type(v) and c[k] == v)
        digest(c["source_commit"], 40)
        digest(c["loader_closure_digest"])
        digest(c["policy_digest"])
        rows = c["release_artifacts"]
        require(type(rows) is list and len(rows) == len(ROLES))
        for item, role in zip(rows, ROLES):
            require(type(item) is dict and set(item) == {"role", "arch", "size", "sha256"})
            require(item["role"] == role and item["arch"] == "amd64")
            require(type(item["size"]) is int and 1 <= item["size"] <= 2**53 - 1)
            digest(item["sha256"])
        require(len({x["sha256"] for x in rows}) == len(rows))
        pin = sha256(canonical(c)).hexdigest()
        review = env["review"]
        require(type(review) is dict and set(review) == {"candidate_sha256", "review_digest"})
        require(review["candidate_sha256"] == pin)
        digest(review["review_digest"])
        result.update(descriptor="shape_only", candidate_sha256=pin,
                      envelope_sha256=sha256(canonical(env)).hexdigest())
    except (ValueError, RecursionError):
        pass
    return result


def main():
    try:
        raw = sys.stdin.buffer.read(LIMIT + 1) if len(sys.argv) == 1 else b""
    except OSError:
        raw = b""
    result = select(raw)
    print(canonical(result).decode("ascii"))
    return 0 if result["descriptor"] == "shape_only" else 2


if __name__ == "__main__":
    sys.exit(main())
