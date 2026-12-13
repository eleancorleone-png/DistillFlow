"""Offline, read-only proof of an R3 source link, NOT live origin or release.
Python 3.10+: python -I -B verify_source_link_r2.py PRIVATE_ZIP MANIFEST
No repository checkout, extraction, source import, credential or network access.
Use only trusted, preselected private input files; no live object identity inferred.
"""
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

# Frozen public receipts: cd05e7f198c28522c8b2b7ea9d470c435cb69f52 (source recovery)
# and 66110ffb62af88aa54c59a987dc3a09c3733c119 (candidate-invocation-static-manifest-R1.json).
ZIP_SHA = "24a94f4413703d8467f30a4599c56b1bbd59297a444806f3bd685b1cd108528b"
MAN_SHA = "c7c49453aa5e864baea3aa1480be5295ee46bcfdcaa669f5ec944976db464618"
TREE = "a21e5cb20d30725c846a30e5b6897934778453d9"
PREFIX = "DF6-W07-R3/"
LINK = "q04.source-link.r2"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git_object(kind, data):
    # Git compatibility only; not an authentication algorithm.
    return hashlib.sha1(kind + b" " + str(len(data)).encode() + b"\0" + data).digest()


def tree(files):
    entries = {}
    for name, data in files.items():
        folder, sep, rest = name.partition("/")
        if sep:
            entries.setdefault(folder + "/", {})[rest] = data
        else:
            entries[name] = data
    rows = []
    for key, data in sorted(entries.items()):
        if isinstance(data, dict):
            rows.append(b"40000 " + key[:-1].encode() + b"\0" + tree(data))
        else:
            rows.append(b"100644 " + key.encode() + b"\0" + git_object(b"blob", data))
    return git_object(b"tree", b"".join(rows))


def receipt(state, **counts):
    return dict(schema=LINK, status=state, **counts, live_origin_verified=False,
                authorization=False, private_retention_verified=False,
                candidate_execution="not_run", personal_acceptance=False,
                formal_acceptance=False, retry=False)


def check_links(files, targets, expected_tree):
    if not targets or not files or not expected_tree:
        return "HOLD_UNKNOWN"
    if not targets.keys() <= files.keys():
        return "HOLD_MEMBER_MISSING"
    if any(sha(files[k]) != digest for k, digest in targets.items()):
        return "HOLD_MEMBER_MISMATCH"
    if tree(files).hex() != expected_tree:
        return "HOLD_TREE_MISMATCH"
    return "LINK_ONLY"


def verify(archive, manifest):
    if not archive or not manifest:
        return receipt("HOLD_UNKNOWN")
    if len(archive) != 96400 or sha(archive) != ZIP_SHA:
        return receipt("HOLD_ARCHIVE_PIN")
    if len(manifest) != 2940 or sha(manifest) != MAN_SHA:
        return receipt("HOLD_MANIFEST_PIN")
    metadata = json.loads(manifest)
    targets = metadata["source_hashes"]
    if (metadata["status"] != "HOLD_CANDIDATE_UNCOMMISSIONED"
            or len(targets) != 7 or metadata["archived_tree"] != TREE):
        return receipt("HOLD_LINEAGE")
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        rows = z.infolist()
        if (len(rows) != 60 or len({i.filename for i in rows}) != 60
                or any(not i.filename.startswith(PREFIX) for i in rows)
                or sum(i.file_size for i in rows) != 299107
                or z.testzip() is not None):
            return receipt("HOLD_LAYOUT")
        files = {i.filename[len(PREFIX):]: z.read(i) for i in rows if not i.is_dir()}
    if len(files) != 54:
        return receipt("HOLD_COUNT")
    verdict = check_links(files, targets, TREE)
    if verdict != "LINK_ONLY":
        return receipt(verdict)
    # Bind the member map without printing names, paths, source or private identifiers.
    rows = [[PREFIX + name, sha(files[name])] for name in sorted(targets)]
    digest = sha(json.dumps([LINK, ZIP_SHA, MAN_SHA, TREE, rows],
                            separators=(",", ":"), ensure_ascii=True).encode("ascii"))
    return receipt("OFFLINE_SOURCE_LINK_ONLY", source_link_sha256=digest,
                   archive_sha256=ZIP_SHA, manifest_sha256=MAN_SHA,
                   zip_entries=60, files=54, source_hashes_verified=7,
                   git_tree_sha1=TREE, mode_projection="100644_not_observed",
                   admission="HOLD_CANDIDATE_UNCOMMISSIONED")


def read_selected(path, limit):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        return None
    with p.open("rb") as f:
        return f.read(limit + 1)


if __name__ == "__main__":
    result = receipt("HOLD_UNKNOWN")
    if len(sys.argv) == 3:
        try:
            result = verify(read_selected(sys.argv[1], 96400), read_selected(sys.argv[2], 2940))
        except (OSError, ValueError, KeyError, zipfile.BadZipFile):
            result = receipt("HOLD_UNREADABLE")
    print(json.dumps(result, sort_keys=True, separators=(",", ":")))
    sys.exit(0 if result["status"] == "OFFLINE_SOURCE_LINK_ONLY" else 2)
