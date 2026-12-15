"""Local cross-turn range reuse. Callers own current-version and authority checks."""
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from types import MappingProxyType
from contextlib import closing
import re
import sqlite3


class Hold(RuntimeError):
    """No context may be used for this turn."""


@dataclass(frozen=True)
class Scope:
    project: str
    task: str
    recipient: str
    authority_epoch: str


@dataclass(frozen=True)
class Source:
    version: str
    size: int


@dataclass(frozen=True)
class Request:
    label: str
    start: int
    end: int


@dataclass(frozen=True)
class Slice:
    label: str
    start: int
    end: int
    data: bytes
    reused_bytes: int
    loaded_bytes: int


_SCHEMA = """CREATE TABLE IF NOT EXISTS ranges(
  project TEXT NOT NULL, task TEXT NOT NULL, recipient TEXT NOT NULL,
  epoch TEXT NOT NULL, label TEXT NOT NULL, version TEXT NOT NULL,
  source_size INTEGER NOT NULL, lo INTEGER NOT NULL, hi INTEGER NOT NULL,
  content BLOB NOT NULL, digest TEXT NOT NULL,
  PRIMARY KEY(project,task,recipient,epoch,label,version,source_size,lo,hi)
) WITHOUT ROWID"""
_MATCH = """project=? AND task=? AND recipient=? AND epoch=? AND
 label=? AND version=? AND source_size=?"""
_MAX_TURN_BYTES = 8 * 1024 * 1024


def _text(value):
    return type(value) is str and 0 < len(value) <= 4096 and "\x00" not in value


class TurnStore:
    def __init__(self, path):
        # Caller supplies a local project-private SQLite path, not a shared cache.
        self.path = Path(path)

    def read(self, scope, sources, requests, *, authorize, load):
        """Reuse exact-version ranges and load only uncovered ranges.

        authorize checks the live exact scope and current pinned versions before and
        after acquisition. load must read the indicated immutable source version,
        never an unversioned live path. This is not send authorization.
        """
        try:
            return self._read(scope, sources, requests, authorize, load)
        except Hold:
            raise
        except Exception:
            raise Hold("HOLD_CONTEXT_STATE_UNAVAILABLE") from None

    def _read(self, scope, sources, requests, authorize, load):
        if type(scope) is not Scope:
            raise Hold("HOLD_INVALID_SCOPE")
        identity = (scope.project, scope.task, scope.recipient, scope.authority_epoch)
        if not all(map(_text, identity)):
            raise Hold("HOLD_INVALID_SCOPE")
        requests = tuple(requests)
        if not 0 < len(requests) <= 1024:
            raise Hold("HOLD_INVALID_RANGE")
        sources = dict(sources)
        used = {}
        total = 0
        for req in requests:
            if type(req) is not Request or not _text(req.label):
                raise Hold("HOLD_INVALID_RANGE")
            src = sources.get(req.label)
            if (type(src) is not Source or type(src.version) is not str
                    or not re.fullmatch("[0-9a-f]{64}", src.version)
                    or type(src.size) is not int or not 0 <= src.size < 2**63
                    or type(req.start) is not int or type(req.end) is not int
                    or not 0 <= req.start < req.end <= src.size):
                raise Hold("HOLD_INVALID_RANGE")
            used[req.label] = src
            total += req.end - req.start
            if total > _MAX_TURN_BYTES:
                raise Hold("HOLD_TURN_BOUND")
        pinned = MappingProxyType(used)
        if authorize(scope, requests, pinned) is not True:
            raise Hold("HOLD_AUTHORITY_OR_VERSION")
        with closing(sqlite3.connect(self.path, timeout=5)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(_SCHEMA)
            result = []
            for req in requests:
                src = pinned[req.label]
                key = identity + (req.label, src.version, src.size)
                rows = db.execute(
                    "SELECT lo,hi,content,digest FROM ranges WHERE " + _MATCH
                    + " AND hi>? AND lo<? ORDER BY lo", key + (req.start, req.end)
                )
                pos = req.start
                pieces = []
                loaded = 0
                previous_end = None

                def gap(end):
                    nonlocal loaded, pos
                    data = load(req.label, src, pos, end)
                    if type(data) is not bytes or len(data) != end - pos:
                        raise Hold("HOLD_INCOMPLETE_SNAPSHOT")
                    db.execute("INSERT INTO ranges VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                               key + (pos, end, data, sha256(data).hexdigest()))
                    loaded += len(data)
                    pieces.append(data)
                    pos = end

                for lo, hi, data, digest in list(rows):
                    if (type(lo) is not int or type(hi) is not int
                            or not 0 <= lo < hi <= src.size
                            or (previous_end is not None and lo < previous_end)
                            or type(data) is not bytes or hi - lo != len(data)
                            or sha256(data).hexdigest() != digest):
                        raise Hold("HOLD_CORRUPT_RANGE")
                    previous_end = hi
                    if pos < lo:
                        gap(lo)
                    left, right = max(pos, lo), min(req.end, hi)
                    if left < right:
                        pieces.append(data[left-lo:right-lo])
                        pos = right
                if pos < req.end:
                    gap(req.end)
                result.append(Slice(req.label, req.start, req.end, b"".join(pieces),
                                    req.end - req.start - loaded, loaded))
            if authorize(scope, requests, pinned) is not True:
                raise Hold("HOLD_AUTHORITY_OR_VERSION")
        return tuple(result)
