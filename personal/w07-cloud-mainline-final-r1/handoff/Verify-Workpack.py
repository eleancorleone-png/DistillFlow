"""Check the closed, portable handoff inventory. Never runs bundled code."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat

MANIFEST = "SHA256SUMS.json"
MAX_FILE = 8_000_000
MAX_TOTAL = 32_000_000
MAX_PATHS = 1200
SAFE = re.compile(r"[A-Za-z0-9_.@+() -]+")
DEVICE = re.compile(r"(?i)(CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])")

def path_key(name):
    p = PurePosixPath(name)
    if not p.parts or p.as_posix() != name:
        raise ValueError("non-canonical path")
    for part in p.parts:
        if (not SAFE.fullmatch(part) or part in (".", "..")
                or part != part.rstrip(" .")
                or DEVICE.fullmatch(part.split(".", 1)[0].rstrip())):
            raise ValueError("non-portable path")
    return tuple(s.casefold() for s in p.parts)

def add_path(seen, name, is_file):
    key = path_key(name)
    for n in range(1, len(key) + 1):
        prefix = key[:n]
        spelling = "/".join(name.split("/")[:n])
        pair = (spelling, is_file and n == len(key))
        if prefix in seen and seen[prefix] != pair:
            raise ValueError("alias or type conflict")
        seen[prefix] = pair
    return key

def plain(p, want_file):
    info = p.lstat()
    if getattr(info, "st_file_attributes", 0) & 0x400:
        raise ValueError("reparse object")
    if want_file:
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError("not a normal standalone file")
    elif not stat.S_ISDIR(info.st_mode):
        raise ValueError("not a normal directory")
    return info

def strict_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result

def verify(root):
    plain(root, False)
    manifest = root / MANIFEST
    if not 1 <= plain(manifest, True).st_size <= 350_000:
        raise ValueError("manifest size")
    doc = json.loads(manifest.read_bytes(), object_pairs_hook=strict_object)
    if (set(doc) != {"schema", "dispatch_authorized", "files"}
            or doc["schema"] != "w07-mainline-handoff.v2"
            or doc["dispatch_authorized"] is not False
            or not 1 <= len(doc["files"]) <= MAX_PATHS):
        raise ValueError("manifest schema")
    expected, seen, total = {}, {}, 0
    add_path(seen, MANIFEST, True)
    for row in doc["files"]:
        name, size, digest = (row[k] for k in ("path", "bytes", "sha256"))
        if name == MANIFEST or name in expected:
            raise ValueError("duplicate or reserved path")
        add_path(seen, name, True)
        if type(size) is not int or not 0 <= size <= MAX_FILE or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("invalid digest or size")
        total += size
        expected[name] = (size, digest)
    if total > MAX_TOTAL:
        raise ValueError("excess size")
    actual = set()
    stack = [(root, "")]
    while stack:
        directory, prefix = stack.pop()
        for path in directory.iterdir():
            name = prefix + path.name
            if name == MANIFEST:
                continue
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                plain(path, False)
                if seen.get(path_key(name)) != (name, False):
                    raise ValueError("unexpected directory")
                stack.append((path, name + "/"))
                continue
            size, digest = expected[name]
            if plain(path, True).st_size != size:
                raise ValueError("file size")
            with path.open("rb") as stream:
                data = stream.read(size + 1)
            if len(data) != size or hashlib.sha256(data).hexdigest() != digest:
                raise ValueError("file bytes")
            actual.add(name)
    if actual != set(expected):
        raise ValueError("missing file")
    return len(expected)

if __name__ == "__main__":
    try:
        count = verify(Path(__file__).absolute().parent)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError):
        print('{"status":"HOLD_PACKAGE_INTEGRITY","dispatch_authorized":false}')
        raise SystemExit(2)
    print(json.dumps({"status":"PACKAGE_BYTES_MATCH","files":count,"dispatch_authorized":False}))
