"""Bounded read-only locator for exact project artifacts (Python 3.9+)."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

LIMIT = 64 * 1024 * 1024
PART = re.compile(r"[A-Za-z0-9_. -]+")
DEV = {"CON", "PRN", "AUX", "NUL"} | {
    f"{p}{i}" for p in ("COM", "LPT") for i in range(10)
}

def checked(path, directory):
    s = path.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s, "st_file_attributes", 0) & 0x400:
        raise ValueError("link_or_reparse_point")
    if not (stat.S_ISDIR if directory else stat.S_ISREG)(s.st_mode):
        raise ValueError("wrong_object_type")
    return s

def tag(s):
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns

def inspect(root, parts, expected):
    phase = "root"
    try:
        for parent in reversed((root, *root.parents)):
            checked(parent, True)
        phase = "artifact"
        path = root
        for part in parts[:-1]:
            path /= part
            checked(path, True)
        path /= parts[-1]
        before = checked(path, False)
        if before.st_size > LIMIT:
            return "SIZE_LIMIT", None
        h = hashlib.sha256()
        with path.open("rb") as f:
            if tag(os.fstat(f.fileno())) != tag(before):
                return "CHANGED_DURING_READ", None
            remaining = before.st_size
            while remaining:
                block = f.read(min(1024 * 1024, remaining))
                if not block:
                    return "CHANGED_DURING_READ", None
                h.update(block)
                remaining -= len(block)
            if f.read(1) or tag(os.fstat(f.fileno())) != tag(before):
                return "CHANGED_DURING_READ", None
        if tag(checked(path, False)) != tag(before):
            return "CHANGED_DURING_READ", None
        actual = h.hexdigest()
        return ("HASH_MATCH" if actual == expected else "HASH_MISMATCH"), actual
    except FileNotFoundError:
        return ("ROOT_UNAVAILABLE" if phase == "root" else "NOT_FOUND_AT_LISTED_PATH"), None
    except (ValueError, OSError):
        return "UNAVAILABLE_OR_REFUSED", None

def plan(manifest):
    if not isinstance(manifest, dict) or set(manifest) != {"schema", "items"} or manifest["schema"] != 1:
        raise ValueError("invalid manifest schema")
    items = manifest["items"]
    if not isinstance(items, list) or not 1 <= len(items) <= 32:
        raise ValueError("expected 1 to 32 items")
    seen = set()
    for item in items:
        if not isinstance(item, dict) or set(item) != {"id", "relative_path", "sha256"}:
            raise ValueError("invalid item shape")
        name, rel, digest = (item[k] for k in ("id", "relative_path", "sha256"))
        if not all(isinstance(x, str) for x in (name, rel, digest)):
            raise ValueError("invalid item fields")
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name) or name in seen:
            raise ValueError("invalid or duplicate item ID")
        seen.add(name)
        parts = rel.split("/")
        if len(rel) > 220 or any(
            not PART.fullmatch(p) or p in (".", "..") or p.endswith((" ", "."))
            or p.startswith(" ") or p.split(".")[0].rstrip(" ").upper() in DEV
            for p in parts
        ):
            raise ValueError("relative path is unsafe or unsupported")
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("expected lowercase SHA-256")
        yield name, parts, digest

def unique(pairs):
    result = {}
    for k, v in pairs:
        if k in result:
            raise ValueError("duplicate JSON key")
        result[k] = v
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    root = args.root
    if (not root.is_absolute() or ".." in root.parts or root == Path(root.anchor)
            or str(root).startswith(("//", "\\\\"))):
        parser.error("use an absolute, non-root local project directory")
    try:
        with args.manifest.open("rb") as f:
            raw = f.read(65537)
        if len(raw) > 65536:
            raise ValueError("manifest too large")
        entries = list(plan(json.loads(raw, object_pairs_hook=unique)))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"manifest error: {type(exc).__name__}", file=sys.stderr)
        return 2
    rows = []
    for name, parts, expected in entries:
        status, actual = inspect(root, parts, expected)
        rows.append({"id":name, "status":status, "sha256":actual})
    print(json.dumps({"scope":"explicit_paths_only", "provenance_verified":False,
                      "items":rows}, indent=2))
    return 0 if all(row["status"] == "HASH_MATCH" for row in rows) else 1

if __name__ == "__main__":
    sys.exit(main())
