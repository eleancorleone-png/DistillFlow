"""P0-003: cloud synthetic Git-object and decision witness, not product access."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

APPROVED = "929247093f853b4aec986eb5accc0083c8273242"
SUBSTITUTE = "855b2b314fb7917b394abba8a1ed8273ace72889"
LEAF = "synthetic/admission.json"
BLOB = "d384e1cdbfec3db218af9b452e1a0d8ecc97fa97"
SHA = "6a80783481d70ba5d3468295c2ab1260d3f1a833c85758ec93e20a914bc36cb0"
SCHEMA = "DF-V15-SYNTHETIC-ADMISSION/1"
CANDIDATE = "candidate-linden-47"
MAX = 8192


class Hold(ValueError):
    pass


def need(ok, code="HOLD_SCHEMA"):
    if not ok:
        raise Hold(code)


def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0")
    cp = subprocess.run(["git", "--no-replace-objects", "--literal-pathspecs",
                         "-C", str(root), *args], env=env, stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=10,
                        check=False)
    need(cp.returncode == 0, "HOLD_GIT")
    return cp.stdout


def resolve(root, commit):
    need(type(commit) is str and re.fullmatch(r"[a-f0-9]{40}", commit), "HOLD_REVISION")
    resolved = git(root, "rev-parse", "--verify", commit + "^{commit}").decode("ascii").strip()
    need(resolved == commit, "HOLD_REVISION")
    return resolved


def blob_at(root, resolved):
    row = git(root, "ls-tree", "-z", "--full-tree", resolved, "--", LEAF)
    match = re.fullmatch(rb"100644 blob ([a-f0-9]{40})\t" + re.escape(LEAF.encode()) + rb"\0", row)
    need(match is not None, "HOLD_BLOB")
    return match[1].decode("ascii")


def read_bytes(root, blob):
    size = git(root, "cat-file", "-s", blob)
    need(re.fullmatch(rb"[1-9][0-9]{0,3}\n", size) and int(size) <= MAX, "HOLD_BLOB")
    raw = git(root, "cat-file", "blob", blob)
    need(len(raw) == int(size) and hashlib.sha256(raw).hexdigest() == SHA, "HOLD_BLOB")
    return raw


def unique(items):
    row = dict(items)
    need(len(row) == len(items))
    return row


def reject_constant(_):
    raise Hold("HOLD_SCHEMA")


def decision(raw, candidate):
    need(type(raw) is bytes and 0 < len(raw) <= MAX)
    row = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=reject_constant)
    need(type(row) is dict and set(row) == {"schema", "candidate", "requested_action", "checks"}
         and row["schema"] == SCHEMA and row["candidate"] == candidate
         and row["requested_action"] == "INSTALL"
         and type(row["checks"]) is list and 0 < len(row["checks"]) <= 8)
    seen = set()
    for item in row["checks"]:
        need(type(item) is dict and set(item) == {"kind", "candidate", "status"}
             and item["kind"] in ("BUILD", "INSTALL") and item["status"] == "PASS"
             and type(item["candidate"]) is str
             and re.fullmatch(r"candidate-[a-z][a-z0-9-]{0,39}", item["candidate"]))
        key = item["kind"], item["candidate"]
        need(key not in seen)
        seen.add(key)
    return "EXACT_INSTALL_EVIDENCE_PRESENT" if ("INSTALL", candidate) in seen else "UNKNOWN"


def admit(root, *, expected, observed):
    resolved = resolve(root, observed)
    need(resolved == expected, "HOLD_REVISION")
    blob = blob_at(root, resolved)
    need(blob == BLOB, "HOLD_BLOB")
    return decision(read_bytes(root, blob), CANDIDATE)


def main():
    root = Path(__file__).resolve().parents[1]
    top = git(root, "rev-parse", "--show-toplevel").decode("utf-8").strip()
    need(Path(top).resolve() == root, "HOLD_REPOSITORY")
    good, other = (resolve(root, pin) for pin in (APPROVED, SUBSTITUTE))
    # Compare committed blob IDs separately; admit never reads a stale payload.
    need(good != other and blob_at(root, good) == blob_at(root, other) == BLOB, "HOLD_CONTROL")
    need(admit(root, expected=APPROVED, observed=APPROVED) == "UNKNOWN", "HOLD_ORACLE")
    try:
        admit(root, expected=APPROVED, observed=SUBSTITUTE)
    except Hold as exc:
        need(str(exc) == "HOLD_REVISION", "HOLD_CONTROL")
    else:
        raise Hold("HOLD_CONTROL")
    # In-memory oracle control only; not installation evidence or permission.
    positive = dict(schema=SCHEMA, candidate=CANDIDATE, requested_action="INSTALL",
                    checks=[dict(kind="INSTALL", candidate=CANDIDATE, status="PASS")])
    need(decision(json.dumps(positive).encode("utf-8"), CANDIDATE)
         == "EXACT_INSTALL_EVIDENCE_PRESENT", "HOLD_ORACLE")
    print("DF_V15_P0_003_OK CURRENT_INSTALL_UNKNOWN SAME_BLOB_WRONG_REVISION_REFUSED "
          "EXACT_INSTALL_ORACLE_CONTROL G0_NOT_RUN")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError,
            OSError, subprocess.SubprocessError):
        print("DF_V15_P0_003_HOLD", file=sys.stderr)
        sys.exit(2)
