"""Deterministically pack only explicit, hash-pinned input bytes; no deployment."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import zipfile

verify = runpy.run_path(str(Path(__file__).with_name("Verify-Workpack.py")))
MANIFEST = verify["MANIFEST"]

def pack(root, out, pin):
    rows = []
    seen = {}
    verify["add_path"](seen, MANIFEST, True)
    if not pin or len(pin) > verify["MAX_PATHS"]:
        raise ValueError("bad pin count")
    total = 0
    for name, digest in sorted(pin.items()):
        verify["add_path"](seen, name, True)
        if name == MANIFEST:
            raise ValueError("reserved manifest")
        path = root / name
        if path.resolve(strict=True) != path.absolute():
            raise ValueError("aliased input")
        info = verify["plain"](path, True)
        if info.st_size > verify["MAX_FILE"]:
            raise ValueError("oversize input")
        with path.open("rb") as stream:
            data = stream.read(info.st_size + 1)
        if len(data) != info.st_size or hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("input pin mismatch")
        total += len(data)
        if total > verify["MAX_TOTAL"]:
            raise ValueError("oversize package")
        rows.append((name, digest, data))
    doc = {"schema": "w07-mainline-handoff.v2", "dispatch_authorized": False,
           "files": [{"path": n, "bytes": len(d), "sha256": h} for n, h, d in rows]}
    manifest = (json.dumps(doc, sort_keys=True, indent=2) + "\n").encode()
    if len(manifest) > 350_000:
        raise ValueError("oversize manifest")
    with zipfile.ZipFile(out, "x") as archive:
        for name, data in sorted([(MANIFEST, manifest)] + [(n,d) for n,_,d in rows]):
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=zipfile.ZIP_STORED)
    return len(rows)

if __name__ == "__main__":
    with Path(sys.argv[2]).open("rb") as stream:
        pins = json.load(stream, object_pairs_hook=verify["strict_object"])
    print(json.dumps({"files": pack(Path(sys.argv[1]).absolute(), Path(sys.argv[3]), pins),
                      "dispatch_authorized": False}))
