"""AEM-04/05: bounded original lookup and recovery, no ambient discovery.

Use only trusted, independently pinned source metadata. Candidate.source is
a unique opaque source key assigned by the authorized reader (not supplied
by a file); pin its project, task, version, digest, length and release class.
The caller must authorize each source and any sink. No network, expansion,
or execution of artifacts. Scope misses never establish global absence.
"""
from dataclasses import dataclass, field
from hashlib import sha256
import os
from pathlib import Path
import re
from typing import Optional


@dataclass(frozen=True)
class Pin:
    project: str
    task: str
    version: str
    sha256: str
    size: int
    visibility: str = "private"

    def __post_init__(self):
        if not (all(type(x) is str and x.strip() for x in
                    (self.project, self.task, self.version))
                and type(self.sha256) is str
                and re.fullmatch("[a-f0-9]{64}", self.sha256)
                and type(self.size) is int and self.size >= 0
                and self.visibility in ("public", "private")):
            raise ValueError("invalid trusted pin")

    def matches(self, data):
        return (type(data) is bytes and len(data) == self.size
                and sha256(data).hexdigest() == self.sha256)


@dataclass(frozen=True)
class Candidate:
    source: str = field(repr=False)
    pin: Pin = field(repr=False)
    kind: str = "original"
    data: Optional[bytes] = field(default=None, repr=False)
    status: str = "read"


def from_v1(locator, root, relative_path, source, pin, kind="original"):
    """Reuse trusted archived w07_locator.find_originals, not its private manifest.

    Caller provides imported module, explicitly authorized path and stable
    local project directory. No untrusted or concurrently movable trees.
    Re-read actual bytes after HASH_MATCH; recover() checks them again.
    """
    root = Path(root)
    if (not root.is_absolute() or ".." in root.parts or root == Path(root.anchor)
            or str(root).startswith(("//", "\\\\"))):
        raise ValueError("invalid root")
    item = dict(id="aem", relative_path=relative_path, sha256=pin.sha256)
    (_, parts, expected), = list(locator.plan({"schema": 1, "items": [item]}))
    status, digest = locator.inspect(root, parts, expected)
    data = None
    if status == "HASH_MATCH" and digest == expected:
        try:
            path = root.joinpath(*parts)
            before = locator.tag(locator.checked(path, False))
            with path.open("rb") as fp:
                if before != locator.tag(os.fstat(fp.fileno())):
                    raise ValueError("changed")
                data = fp.read(min(pin.size, locator.LIMIT) + 1)
                if before != locator.tag(os.fstat(fp.fileno())):
                    raise ValueError("changed")
            if before != locator.tag(locator.checked(path, False)):
                raise ValueError("changed")
            status = "read"
        except (ValueError, OSError):
            status, data = "unknown", None
    else:
        status = {"NOT_FOUND_AT_LISTED_PATH": "absent_in_scope",
                  "HASH_MISMATCH": "content_conflict"}.get(status, "unknown")
    return Candidate(source, pin, kind, data, status)


def _classify(pin, c, target):
    if not isinstance(c.pin, Pin):
        return "unknown"
    if (pin.project, pin.task) != (c.pin.project, c.pin.task):
        return "binding_conflict"
    if c.pin.version != pin.version:
        return "version_conflict"
    if target == "public" and "private" in (pin.visibility, c.pin.visibility):
        return "publication_forbidden"
    if c.kind in ("derived", "extracted", "sanitized", "extract", "redacted"):
        return "non_original" if c.status == "read" and c.pin.matches(c.data) else "unknown"
    if c.kind != "original":
        return "unknown"
    if (pin.sha256, pin.size) != (c.pin.sha256, c.pin.size):
        return "content_conflict"
    if c.status == "read":
        if c.data is None:
            return "unknown"
        return "exact" if pin.matches(c.data) else "content_conflict"
    if c.data is not None:
        return "unknown"
    # 'exists_denied' requires positive existence metadata from the trusted
    # reader. A generic 403 or v1 UNAVAILABLE_OR_REFUSED is not that evidence.
    if c.status in ("exists_denied", "access_denied", "reference_only",
                    "absent_in_scope", "content_conflict"):
        return c.status
    return "unknown"


def recover(pin, candidates, allowed, *, sink=None, target="private"):
    """Return redacted findings keyed implicitly by input position.

    Allowed is the complete set of approved source keys for this lookup.
    Optional sink provides visibility, create_once(pin, bytes) (atomic,
    create-only; FileExistsError on duplicates), read(pin) -> bytes.
    After ambiguous failure reconcile read-only, never automatically retry.
    An exact recovery is not provenance, review, or task closure.
    """
    if (not isinstance(pin, Pin) or target not in ("public", "private")
            or not isinstance(allowed, (set, frozenset))
            or any(type(x) is not str or not x for x in allowed)):
        raise ValueError("invalid lookup policy")
    seen = set()
    result = dict(findings=[], status="unknown", readback=False,
                  provenance_verified=False, close_allowed=False)
    exact = None
    for candidate in candidates:
        if candidate.source not in allowed or candidate.source in seen:
            raise ValueError("unapproved or duplicate source")
        seen.add(candidate.source)
        code = _classify(pin, candidate, target)
        result["findings"].append(code)
        if code == "exact":
            exact = candidate.data
    if seen != allowed:
        result["findings"].append("unknown")
    codes = set(result["findings"])
    result["scope_complete"] = bool(allowed) and seen == allowed and not (
        codes & {"unknown", "access_denied", "exists_denied", "publication_forbidden"})
    if target == "public" and ("publication_forbidden" in codes or pin.visibility == "private"):
        result["status"] = "publication_forbidden"
        return result
    if target == "public" and codes != {"exact"}:
        if exact is not None:
            result["status"] = "public_review_required"
            return result
    if exact is None:
        for code in ("publication_forbidden", "exists_denied", "access_denied",
                     "unknown", "binding_conflict", "version_conflict",
                     "content_conflict", "non_original", "reference_only",
                     "absent_in_scope"):
            if code in codes:
                result["status"] = code
                break
        return result
    result["status"] = "exists_unstaged"
    if sink is None:
        return result
    if getattr(sink, "visibility", None) != target:
        result["status"] = "destination_denied"
        return result
    try:
        sink.create_once(pin, exact)
        result["write"] = "created"
    except FileExistsError:
        result["write"] = "already_exists"
    except OSError:
        result["write"] = "uncertain"
    try:
        data = sink.read(pin)
    except OSError:
        result["status"] = "hold_readback_only"
        return result
    if not pin.matches(data):
        result["status"] = "destination_conflict"
        return result
    result.update(status="archived_bytes_verified", readback=True)
    return result


class StoreSink:
    """AEM-06 adapter: default private, never publishes, existing tier immutable."""
    def __init__(self, store, visibility="private"):
        self.store = store
        self.visibility = visibility

    def create_once(self, pin, data):
        import sqlite3
        from storage import Hold
        try:
            event = self.store.put(data, pin.sha256, pin.size, self.visibility)
        except (sqlite3.Error, Hold) as exc:
            raise OSError("CAS hold") from exc
        if not event["inserted"]:
            raise FileExistsError("CAS duplicate")

    def read(self, pin):
        import sqlite3
        from storage import Hold
        try:
            return self.store._read(pin.sha256, pin.size, self.visibility)
        except (sqlite3.Error, Hold) as exc:
            raise OSError("CAS hold") from exc
