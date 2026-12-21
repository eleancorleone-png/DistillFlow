"""Verify the optional editor runtime manifest without launching or authorizing it."""
from hashlib import sha256
import json
import re

_LEAVES = frozenset({
    "async_local_lifecycle.py", "async_native_register_v2.py",
    "local_lifecycle.py", "native_register_v2.py", "production_owned_stdio.py",
    "production_read_session.py", "windows_inherited_byte_pipe.py",
    "windows_pipe_writer.py",
})
_SCHEMA = "DF-EDITOR-RUNTIME-CLOSURE/1"
_SHA256 = re.compile(r"[a-f0-9]{64}")
_COMMIT = re.compile(r"[a-f0-9]{40}")


def _unique(items):
    row = dict(items)
    if len(row) != len(items):
        raise ValueError("duplicate runtime manifest key")
    return row


def verify_editor_runtime_closure(*, manifest, expected_manifest_sha256, source_commit, members):
    """Check exact complete bytes supplied by a trusted package reader.

    No names or authority come from the working directory, product requests,
    or environment. This does not verify filesystem origin, execute helpers,
    access user content, or stand in for native approval.
    """
    if (type(manifest) is not bytes or not 0 < len(manifest) <= 8192
            or type(expected_manifest_sha256) is not str
            or not _SHA256.fullmatch(expected_manifest_sha256)
            or sha256(manifest).hexdigest() != expected_manifest_sha256
            or type(source_commit) is not str or not _COMMIT.fullmatch(source_commit)
            or type(members) is not dict or members.keys() != _LEAVES):
        return "HOLD"
    try:
        body = json.loads(manifest.decode("utf-8"), object_pairs_hook=_unique)
        if (type(body) is not dict or body.keys() != {"schema", "source_commit", "files"}
                or body["schema"] != _SCHEMA or body["source_commit"] != source_commit
                or type(body["files"]) is not dict or body["files"].keys() != _LEAVES):
            return "HOLD"
        total = 0
        for name in _LEAVES:
            raw, pin = members[name], body["files"][name]
            if (type(raw) is not bytes or not 0 < len(raw) <= 131072
                    or type(pin) is not str or not _SHA256.fullmatch(pin)
                    or sha256(raw).hexdigest() != pin):
                return "HOLD"
            total += len(raw)
            if total > 524288:
                return "HOLD"
    except (ValueError, TypeError, KeyError, RecursionError, UnicodeError):
        return "HOLD"
    return "EDITOR_RUNTIME_CLOSURE_MATCH"
