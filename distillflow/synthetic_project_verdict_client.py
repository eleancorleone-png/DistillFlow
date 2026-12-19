"""Bounded installed readback for the hosted single synthetic project trial.

The caller supplies independent pins; this consumer neither authenticates a
broker nor obtains a lease. The trusted host connects only two private pipes.
It cannot open a project database, issue authorization, or submit a write.
"""

from hashlib import sha256
import json
import os
import re
import sys

_PROJECT = "synthetic-project"
_SCHEMA = "SYNTHETIC-PROJECT-VERDICT/1"
_LIMIT = 4096


def _unique(pairs):
    row = {}
    for key, value in pairs:
        if key in row:
            raise ValueError("duplicate field")
        row[key] = value
    return row


def _wire(row):
    return (json.dumps(row, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _pin(value, length=64):
    return type(value) is str and re.fullmatch("[0-9a-f]{" + str(length) + "}", value) is not None


def _arguments(args):
    if (len(args) != 7 or args[::2] != ["--project-id", "--occurrence-id",
                                        "--expected-envelope-sha256", "--stdin"]
            or args[1] != _PROJECT or not _pin(args[3]) or not _pin(args[5])):
        raise ValueError("readback scope")
    return args[1], args[3], args[5]


def _request(project, occurrence):
    return _wire(dict(schema="SYNTHETIC-PROJECT-VERDICT-READ/1",
                      project_id=project, occurrence=occurrence))


def _check(raw, project, occurrence, expected, commit):
    if not (0 < len(raw) <= _LIMIT and raw.endswith(b"\n")
            and _pin(expected) and sha256(raw).hexdigest() == expected
            and _pin(commit, 40)):
        raise ValueError("readback pin or length")
    row = json.loads(raw.decode("ascii"), object_pairs_hook=_unique)
    if (type(row) is not dict or row.keys() != {"status", "revision", "association"}
            or row["status"] != "VERDICT_ASSOCIATED" or type(row["revision"]) is not int
            or row["revision"] != 1 or _wire(row) != raw):
        raise ValueError("readback envelope")
    item = row["association"]
    if (type(item) is not dict or item.keys() != {"schema", "project_id", "occurrence",
                                                  "source_commit", "binding_sha256",
                                                  "verdict_sha256", "verdict_status"}
            or item["schema"] != _SCHEMA or item["project_id"] != project
            or item["occurrence"] != occurrence or item["source_commit"] != commit
            or not _pin(item["binding_sha256"]) or not _pin(item["verdict_sha256"])
            or item["verdict_status"] not in ("CANDIDATE_MATCHED", "CANDIDATE_MISMATCH")):
        raise ValueError("readback association")


def _pipe(endpoint):
    import ctypes
    from ctypes import wintypes
    import msvcrt

    kind = ctypes.WinDLL("kernel32", use_last_error=True).GetFileType
    kind.argtypes = (wintypes.HANDLE,)
    kind.restype = wintypes.DWORD
    return kind(msvcrt.get_osfhandle(endpoint.fileno())) == 3


def _hold():
    print("SYNTHETIC_PROJECT_VERDICT_READBACK_UNAVAILABLE", file=sys.stderr)
    return 2


def main(args, *, candidate_commit):
    try:
        project, occurrence, expected = _arguments(args)
        if os.name != "nt" or not _pipe(sys.stdin) or not _pipe(sys.stdout):
            raise ValueError("only controlled Windows pipes")
        sys.stdout.buffer.write(_request(project, occurrence))
        sys.stdout.buffer.flush()
        raw = sys.stdin.buffer.read(_LIMIT + 1)
        _check(raw, project, occurrence, expected, candidate_commit)
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
        return 0
    except (OSError, ValueError, TypeError, OverflowError, RecursionError, KeyboardInterrupt):
        return _hold()
