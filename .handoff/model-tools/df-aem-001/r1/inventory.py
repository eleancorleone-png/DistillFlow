"""Read-only AEM audit of bounded SHA256 manifests against complete pinned Git trees."""
import argparse
import hashlib
import json
import re
from pathlib import Path

SHA = re.compile(r"[0-9a-f]{40}")
ROW = re.compile(r"([0-9a-f]{64}) [ *]([A-Za-z0-9_./-]+)")
LIMIT = 4_000_000

def relative(path):
    return type(path) is str and bool(path) and all(
        x not in ("", ".", "..") and re.fullmatch(r"[A-Za-z0-9_.-]+", x)
        for x in path.split("/"))

def inventory(manifest, tree, pin, prefix):
    if type(manifest) is not bytes or not 0 < len(manifest) <= LIMIT:
        raise ValueError("manifest limit")
    if not SHA.fullmatch(pin) or tree.get("sha") != pin or tree.get("truncated") is not False:
        raise ValueError("unpinned or incomplete tree")
    if not relative(prefix):
        raise ValueError("bad scope")
    expected = {}
    for line in manifest.decode("ascii").splitlines():
        m = ROW.fullmatch(line)
        if not m or not relative(m[2]) or m[2] in expected:
            raise ValueError("ambiguous or invalid manifest member")
        expected[m[2]] = m[1]
    if not expected:
        raise ValueError("empty manifest")
    rows = {}
    for item in tree["tree"]:
        path = item["path"]
        if type(path) is not str or path in rows:
            raise ValueError("ambiguous tree entry")
        rows[path] = item
    report = []
    for path in sorted(expected):
        item = rows.get(prefix + "/" + path)
        status = "NOT_LISTED_AT_PIN" if item is None else (
            "LISTED_REGULAR_BYTES_NOT_READ" if item.get("type") == "blob" and
            item.get("mode") in ("100644", "100755") else "WRONG_OBJECT_TYPE")
        report.append({"path": path, "status": status})
    return {"pinned_commit": pin, "scope_prefix": prefix,
            "tree_origin_policy": "caller_supplied_complete_pinned_tree", "tree_entries": len(rows),
            "manifest_sha256": hashlib.sha256(manifest).hexdigest(),
            "members": len(expected), "listed_regular": sum(r["status"]=="LISTED_REGULAR_BYTES_NOT_READ" for r in report),
            "verified_originals": 0, "actual_readback": False, "ready_to_close": False,
            "visibility": "metadata_only_no_payload_reads", "results": report}

def read(path):
    with Path(path).open("rb") as f:
        data=f.read(LIMIT+1)
    if len(data)>LIMIT:
        raise ValueError("input limit")
    return data

def main():
    p=argparse.ArgumentParser()
    for n in ("manifest","tree","pin","prefix"):
        p.add_argument(n)
    a=p.parse_args()
    print(json.dumps(inventory(read(a.manifest),json.loads(read(a.tree)),a.pin,a.prefix),indent=2))
    return 79  # metadata never qualifies closure

if __name__=="__main__":
    raise SystemExit(main())
