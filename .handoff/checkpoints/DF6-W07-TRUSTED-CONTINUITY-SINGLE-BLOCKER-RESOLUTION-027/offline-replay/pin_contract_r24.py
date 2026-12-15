"""Reject malformed or changed immutable replay pins before any checkout access."""
from hashlib import sha256
import json
import re

OID = re.compile(r"[0-9a-f]{40}", re.ASCII)
DIGEST = re.compile(r"[0-9a-f]{64}", re.ASCII)

def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("duplicate key in replay pin document")
        obj[key] = value
    return obj

def _hex(pattern, value, name):
    if type(value) is not str or not pattern.fullmatch(value):
        raise ValueError("invalid replay pin: " + name)

def verify_manifest(raw, expected_sha, w06_commit, w06_tree):
    _hex(OID, w06_commit, "w06 commit")
    _hex(OID, w06_tree, "w06 tree")
    _hex(DIGEST, expected_sha, "manifest digest")
    canonical = raw.replace(b"\r\n", b"\n")
    pins = json.loads(canonical.decode("utf-8"), object_pairs_hook=_unique)
    if type(pins) is not dict or set(pins) != {"dev", "file"}:
        raise ValueError("invalid replay manifest lanes")
    for lane in ("dev", "file"):
        row = pins[lane]
        if type(row) is not dict or set(row) != {"commit", "tree", "sha256"}:
            raise ValueError("invalid replay manifest row: " + lane)
        for field in ("commit", "tree"):
            _hex(OID, row[field], lane + " " + field)
        if type(row["sha256"]) is not dict or not row["sha256"]:
            raise ValueError("missing replay source digests: " + lane)
        for value in row["sha256"].values():
            _hex(DIGEST, value, lane + " source digest")
    if sha256(canonical).hexdigest() != expected_sha:
        raise ValueError("replay manifest does not match pinned digest")
    return pins
