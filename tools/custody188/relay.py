"""Bounded private transport for one S3 receipt. age CLI, not a storage client."""
import base64
import binascii
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

MAX_CLEAR = 4096
MAX_CIPHER = 8192
FIELDS = frozenset(("schema", "source", "run", "occurrence", "key",
                    "version", "version_sha256", "size", "sha256"))


class Hold(ValueError):
    """Sanitized input, binding, or local encryption failure."""


def require(ok):
    if not ok:
        raise Hold("RELAY_REJECTED")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def fmt(pattern, value):
    return type(value) is str and re.fullmatch(pattern, value) is not None


def unique(items):
    answer = dict(items)
    require(len(answer) == len(items))
    return answer


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def validate(record, *, source, run, occurrence, key, size, sha256, version_sha256):
    require(type(record) is dict and record.keys() == FIELDS)
    require(record["schema"] == "DF188-EXACT-1")
    require(fmt("[a-f0-9]{40}", source) and fmt("[1-9][0-9]{0,19}", run))
    require(fmt("[a-f0-9]{32,64}", occurrence) and key == f"synthetic/{run}.json")
    require(type(size) is int and 0 < size <= 65536)
    require(fmt("[a-f0-9]{64}", sha256) and fmt("[a-f0-9]{64}", version_sha256))
    for name, expected in dict(source=source, run=run, occurrence=occurrence, key=key,
                               size=size, sha256=sha256, version_sha256=version_sha256).items():
        require(type(record[name]) is type(expected) and record[name] == expected)
    version = record["version"]
    require(fmt("[A-Za-z0-9._~+/=-]{1,1024}", version) and version != "null")
    require(digest(version.encode("ascii")) == version_sha256)
    return version


def invoke(tool, args, payload, limit):
    path = Path(tool)
    require(path.is_absolute() and path.is_file() and not path.is_symlink())
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR") if k in os.environ}
    try:
        p = subprocess.run([str(path), *args], env=env, input=payload,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=10, check=False)
    except (OSError, subprocess.TimeoutExpired):
        raise Hold("RELAY_TOOL_FAILED") from None
    require(p.returncode == 0 and not p.stderr and 0 < len(p.stdout) <= limit)
    return p.stdout


def wrap(tool, recipient, record, **expected):
    validate(record, **expected)
    require(fmt("age1pq1[0-9a-z]{1952}", recipient))
    raw = canonical(record)
    require(len(raw) <= MAX_CLEAR)
    ciphertext = invoke(tool, ["-r", recipient], raw, MAX_CIPHER)
    return base64.urlsafe_b64encode(ciphertext).decode("ascii")


def decode_record(tool, identity, wire):
    require(fmt("AGE-SECRET-KEY-PQ-1[0-9A-Z]{58}", identity))
    require(fmt("[A-Za-z0-9_=-]{1,10924}", wire))
    try:
        ciphertext = base64.b64decode(wire, altchars=b"-_", validate=True)
    except (ValueError, binascii.Error):
        raise Hold("RELAY_REJECTED") from None
    require(0 < len(ciphertext) <= MAX_CIPHER)
    require(base64.urlsafe_b64encode(ciphertext).decode("ascii") == wire)
    # Private key is stdin only. The temporary file contains ciphertext only.
    with tempfile.TemporaryDirectory(prefix="df188-relay-") as directory:
        path = Path(directory) / "receipt.age"
        path.write_bytes(ciphertext)
        raw = invoke(tool, ["-d", "-i", "-", str(path)],
                     (identity + "\n").encode("ascii"), MAX_CLEAR)
    try:
        record = json.loads(raw.decode("ascii"), object_pairs_hook=unique)
        require(canonical(record) == raw)
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise Hold("RELAY_REJECTED") from None
    return record


def unwrap(tool, identity, wire, **expected):
    record = decode_record(tool, identity, wire)
    validate(record, **expected)
    return record
