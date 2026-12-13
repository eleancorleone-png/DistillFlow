"""W07 archive-only preflight, never a launcher. Python 3.10+, no network."""
import hashlib
import json
import sys
from pathlib import Path

MANIFEST_SHA = "831f21a10b46d92c90c952e0d1008925ac88cee89430e730163b759303e2bd9c"
LIMIT = 64 * 1024
GAPS = {
 "q01": ("HOLD_NO_LINK", "Original sealed backend links its five storage primitives; exact registered roles, original approval and same-attempt protected terminal/ACK"),
 "q02": ("HOLD_SOURCE_SCOPE", "Source-side scoping and approved original mapping; exact same-generation file/event and protected decoder input"),
 "q03_file": ("HOLD_NO_POSITIVE_FILE_LOSS", "Native positive LogBuffersLost with same-generation original FILE evidence and independent observation"),
 "q03_rt": ("HOLD_NO_POSITIVE_RT_LOSS", "Native positive RealTimeBuffersLost, strict raw mode/target proof and independent time/terminal observation"),
 "q04": ("HOLD_ORIGINAL_COMMISSIONING_DISABLED", "Registered original K/W identities, scoped single-use authority with revocation, same-object read lease and durable private original receipt")
}

def digest(b):
    return hashlib.sha256(b).hexdigest()

def small(path):
    with path.open("rb") as f:
        b = f.read(LIMIT + 1)
    if len(b) > LIMIT:
        raise ValueError("oversize")
    return b

def report(root, manifest=Path(__file__).with_name("pins.json")):
    root = Path(root).resolve(strict=True)
    raw = small(manifest)
    if digest(raw) != MANIFEST_SHA:
        raise ValueError("manifest_digest")
    m = json.loads(raw)
    output = []
    for lane, (gate, next_input) in GAPS.items():
        checks = []
        for e in m["files"]:
            if e["lane"] != lane:
                continue
            path = root/e["path"]
            try:
                target = path.resolve(strict=True)
                if target != path or not target.is_relative_to(root) or not target.is_file():
                    status = "DISALLOWED_PATH"
                else:
                    status = "PIN_MATCH" if digest(small(target)) == e["sha256"] else "WRONG_BYTES"
            except (ValueError, OSError, RuntimeError):
                status = "MISSING_OR_UNREADABLE"
            checks.append({"source":e["path"], "status":status})
        evidence_ok = bool(checks) and all(x["status"]=="PIN_MATCH" for x in checks)
        output.append({"lane":lane,"archive_inputs_match":evidence_ok,
            "decision":gate if evidence_ok else "HOLD_ARCHIVE_DRIFT",
            "required_next_original_observation":next_input,
            "checks":checks})
    return {"scope":"PINNED_ARCHIVE_OFFLINE_ONLY","reference_commit":m["snapshot"],
            "all_archive_inputs_match":all(x["archive_inputs_match"] for x in output),
            "owner_resume_required":True,"original_host_probed":False,"dispatch_authorized":False,
            "release_authorized":False,"personal_acceptance":False,"formal_acceptance":False,
            "lanes":output}

def main():
    if len(sys.argv)!=2:
        print(json.dumps({"error":"ONE_REPOSITORY_ROOT_REQUIRED","dispatch_authorized":False}))
        return 2
    try:
        r=report(sys.argv[1])
    except (OSError, ValueError, RuntimeError):
        print(json.dumps({"error":"HOLD_ROOT_OR_MANIFEST","dispatch_authorized":False}))
        return 2
    print(json.dumps(r,indent=2,sort_keys=True))
    # Code zero means byte verification only, not admission.
    return 0 if r["all_archive_inputs_match"] else 2

if __name__ == "__main__":
    raise SystemExit(main())
