"""Read-only Q02 catalog for a trusted Windows operator's approved FILE snapshots.

Labels are logical, not filesystem paths. Admission is an explicitly pinned,
already-delivered catalog, not authority to discover, deliver, or run files.
Loading calls FILE's full ledger audit; later queries use only memory.
"""
import ast
from dataclasses import dataclass
from hashlib import sha256
from io import StringIO
import json
import re
import tokenize
from types import MappingProxyType

from .file_personal import FileInstallation, FilePersonal

_PROFILE = "DF.W07.Q02.PERSONAL.LOCAL-CONTEXT/1.0"
_FILE_PROFILE = "DistillFlow.Personal/30.1"
_MAX_ENTRIES = 8
_MAX_VERSION = 8192
_HEX = re.compile(r"[0-9a-f]{64}")
_TASK = re.compile(r"p30:[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
_LABEL = re.compile(r"(?:[A-Za-z_][A-Za-z_0-9]*/)*[A-Za-z_][A-Za-z_0-9]*\.py")
_COOKIE = re.compile(r"^[ \t\f]*#.*?coding[:=]")
_MODULE = re.compile(r"[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*)*")
_OUTER = frozenset(("version", "status", "measurement_qualified", "coverage", "LogBuffersLost",
                    "state", "task", "project", "store", "expected_sha256", "expected_bytes",
                    "receipt", "receipt_sha256"))


class LocalContextError(ValueError):
    """Refusal; does not authorize retrial of any FILE task."""


def _require(ok, reason):
    if not ok:
        raise LocalContextError(reason)


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False)


def _digest(data):
    return sha256(data).hexdigest()


def _hex(value):
    return type(value) is str and _HEX.fullmatch(value) is not None


def _label(value):
    return type(value) is str and len(value) <= 256 and _LABEL.fullmatch(value) is not None


@dataclass(frozen=True)
class LocalVersion:
    """Immutable copy of the audited DELIVERED envelope."""
    delivery_json: str

    @classmethod
    def from_delivery(cls, delivery):
        _require(type(delivery) is dict, "DELIVERY_REQUIRED")
        try:
            raw = _wire(delivery)
        except (TypeError, ValueError, OverflowError, RecursionError) as exc:
            raise LocalContextError("INVALID_DELIVERY") from exc
        _require(len(raw) <= 8192, "DELIVERY_ENVELOPE_LIMIT")
        return cls(raw)


@dataclass(frozen=True)
class LocalEntry:
    label: str
    current: LocalVersion
    previous: LocalVersion | None = None


def _parse_version(version, pin):
    _require(type(version) is LocalVersion and type(version.delivery_json) is str
             and len(version.delivery_json) <= 8192, "VERSION")
    try:
        proof = json.loads(version.delivery_json)
        _require(_wire(proof) == version.delivery_json and type(proof) is dict
                 and proof.keys() == _OUTER, "DELIVERY_ENVELOPE")
    except (TypeError, ValueError, RecursionError) as exc:
        raise LocalContextError("INVALID_DELIVERY") from exc
    task, size, digest = proof["task"], proof["expected_bytes"], proof["expected_sha256"]
    _require(proof["version"] == _FILE_PROFILE
             and proof["status"] == proof["state"] == "DELIVERED"
             and proof["measurement_qualified"] is False and proof["coverage"] == "UNKNOWN"
             and proof["LogBuffersLost"] is None and proof["project"] == pin.project
             and proof["store"] == pin.store and type(task) is str and _TASK.fullmatch(task)
             and task != pin.project and type(size) is int and 0 <= size <= _MAX_VERSION
             and _hex(digest) and _hex(proof["receipt_sha256"]), "DELIVERY_SCOPE_OR_LIMIT")
    inner = proof["receipt"]
    _require(type(inner) is dict and _hex(inner.get("reservation")), "DELIVERY_RECEIPT")
    expected = dict(version=_FILE_PROFILE, project=pin.project, store=pin.store, task=task,
                    reservation=inner["reservation"], expected_sha256=digest,
                    expected_bytes=size, actual_sha256=digest, actual_bytes=size,
                    state="DELIVERED")
    receipt_wire = _wire(expected)
    _require(_wire(inner) == receipt_wire and _digest(receipt_wire.encode("ascii"))
             == proof["receipt_sha256"], "DELIVERY_RECEIPT")
    return proof


def _catalog(pin, entries):
    _require(type(pin) is FileInstallation
             and all(type(s) is str and 0 < len(s) <= 32767 for s in
                     (pin.database, pin.principal_id, pin.project_id, pin.salt, pin.store))
             and type(entries) is tuple and 1 <= len(entries) <= _MAX_ENTRIES, "CATALOG")
    names, tasks = set(), set()
    rows = []
    for entry in entries:
        _require(type(entry) is LocalEntry and _label(entry.label)
                 and entry.label.casefold() not in names, "LABEL")
        names.add(entry.label.casefold())
        current = _parse_version(entry.current, pin)
        previous = None if entry.previous is None else _parse_version(entry.previous, pin)
        for proof in (current, previous):
            if proof is not None:
                task = proof["task"]
                _require(task not in tasks, "DUPLICATE_TASK")
                tasks.add(task)
        rows.append((entry.label, current, previous))
    body = [_PROFILE, [pin.database, pin.principal_id, pin.project_id, pin.salt, pin.store], rows]
    return _digest(_wire(body).encode("ascii")), rows


def manifest_sha256(retained_installation, entries):
    """Operator pins a reviewed catalog separately; not discovery/authentication."""
    return _catalog(retained_installation, entries)[0]


def _declarations(raw):
    # Reuse R26 bounded syntax-only analysis; never import or execute user code.
    try:
        src = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
        if any(_COOKIE.match(line) for line in src.split("\n", 2)[:2]):
            return None
        for number, token in enumerate(tokenize.generate_tokens(StringIO(src).readline)):
            if number >= 512 or token.type == tokenize.ERRORTOKEN:
                return None
        tree = ast.parse(src, filename="<selected>", mode="exec")
    except (SyntaxError, UnicodeError, ValueError, tokenize.TokenError, RecursionError, OverflowError):
        return None
    symbols, imports = [], []
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append((node.name, node.lineno, node.end_lineno))
        elif isinstance(node, ast.Import):
            imports.extend((a.name, node.lineno) for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            imports.append(("." * node.level + (node.module or ""), node.lineno))
    return (tuple(symbols), tuple(imports))


def _change(before, after):
    # R26's single minimal contiguous replacement, byte offsets, end excluded.
    n = 0
    while n < min(len(before), len(after)) and before[n] == after[n]:
        n += 1
    i, j = len(before), len(after)
    while min(i, j) > n and before[i - 1] == after[j - 1]:
        i -= 1
        j -= 1
    return dict(changed=before != after, previous=(n, i), current=(n, j))


@dataclass(frozen=True)
class _Snapshot:
    raw: bytes
    task: str
    sha256: str
    receipt_sha256: str
    declarations: tuple | None

    def provenance(self):
        return dict(task=self.task, sha256=self.sha256, receipt_sha256=self.receipt_sha256,
                    snapshot_bytes=len(self.raw))


class LocalContext:
    """Bounded in-process snapshot. Reopen from the same separately retained pins."""

    __slots__ = ("_views", "_manifest", "_installation")

    def __init__(self):
        raise LocalContextError("USE_OPEN")

    @classmethod
    def open(cls, files, *, retained_installation, entries, expected_manifest_sha256):
        _require(type(files) is FilePersonal and type(retained_installation) is FileInstallation
                 and files.installation == retained_installation, "INSTALLATION_SCOPE")
        observed, rows = _catalog(retained_installation, entries)
        _require(_hex(expected_manifest_sha256) and observed == expected_manifest_sha256,
                 "CATALOG_PIN_MISMATCH")

        by_receipt = {}

        def load(proof):
            key = proof["receipt_sha256"]
            if key not in by_receipt:
                raw = files.read(proof)
                _require(type(raw) is bytes and len(raw) == proof["expected_bytes"]
                         and _digest(raw) == proof["expected_sha256"], "CONTENT_MISMATCH")
                by_receipt[key] = _Snapshot(raw, proof["task"], proof["expected_sha256"], key,
                                            _declarations(raw))
            return by_receipt[key]

        views = {label: (load(current), None if previous is None else load(previous))
                 for label, current, previous in rows}
        self = object.__new__(cls)
        self._views = MappingProxyType(views)
        self._manifest = observed
        self._installation = retained_installation
        return self

    def close(self):
        """Stop future access through this handle; prior returned bytes remain."""
        self._views = None

    def __enter__(self):
        _require(self._views is not None, "CONTEXT_CLOSED")
        return self

    def __exit__(self, *_):
        self.close()

    def _row(self, label):
        views = self._views
        _require(views is not None, "CONTEXT_CLOSED")
        _require(_label(label) and label in views, "OUTSIDE_APPROVED_CATALOG")
        return views[label]

    def _result(self, **facts):
        return dict(profile=_PROFILE, manifest_sha256=self._manifest, scope="APPROVED_SNAPSHOTS",
                    coverage_elsewhere="UNKNOWN", live_source_state="UNKNOWN",
                    physical_io="UNKNOWN", tokens="NOT_OBSERVED", costs="NOT_OBSERVED", **facts)

    def find(self, *, label=None, symbol=None, imported=None):
        """Exact matches over syntax, not runtime or workspace-wide answers."""
        views = self._views
        _require(views is not None, "CONTEXT_CLOSED")
        if label is not None:
            self._row(label)
        _require(all(x is None or (type(x) is str and 0 < len(x) <= 256)
                     for x in (symbol, imported)), "FILTER")
        found, unparsed = [], []
        for name, (current, _) in views.items():
            if label is not None and name != label:
                continue
            decls = current.declarations
            if decls is None:
                unparsed.append(name)
                if symbol is not None or imported is not None:
                    continue
            else:
                if symbol is not None and not any(x[0] == symbol for x in decls[0]):
                    continue
                if imported is not None and not any(x[0] == imported for x in decls[1]):
                    continue
            found.append(dict(label=name, current=current.provenance(),
                              syntax="UNKNOWN" if decls is None else "TOP_LEVEL_SYNTAX_ONLY",
                              symbols=() if decls is None else decls[0],
                              imports=() if decls is None else decls[1]))
        return self._result(rows=tuple(found), unparsed=tuple(unparsed))

    def diff(self, label):
        current, previous = self._row(label)
        if previous is None:
            return self._result(label=label, status="UNKNOWN_NO_PREVIOUS")
        return self._result(label=label, status="MATCHED_RETAINED_PAIR",
                            current=current.provenance(), previous=previous.provenance(),
                            order="OPERATOR_SELECTED", change=_change(previous.raw, current.raw))

    def read(self, label, *, offset, length, previous=False):
        """Exact bounded byte slice; no implicit short read or new source read."""
        views = self._row(label)
        _require(type(previous) is bool, "VERSION_SELECTOR")
        selected = views[int(previous)]
        _require(selected is not None, "UNKNOWN_NO_PREVIOUS")
        _require(type(offset) is int and type(length) is int and 0 <= offset <= len(selected.raw)
                 and 0 <= length <= len(selected.raw) - offset, "RANGE")
        body = selected.raw[offset:offset + length]
        return self._result(label=label, data=body, offset=offset, returned_context_bytes=len(body),
                            sha256=_digest(body), snapshot=selected.provenance())

    def prefetch(self, label, *, max_bytes):
        """Direct absolute imports only, exact approved module labels, no execution."""
        views = self._views
        _require(views is not None, "CONTEXT_CLOSED")
        snapshot, _ = self._row(label)
        _require(type(max_bytes) is int and 0 <= max_bytes <= _MAX_ENTRIES * _MAX_VERSION,
                 "PREFETCH_BUDGET")
        if snapshot.declarations is None:
            return self._result(status="UNKNOWN_SYNTAX", items=(), unknown=(), omitted=(),
                                returned_context_bytes=0)
        items, unknown, omitted, seen = [], [], [], set()
        used = 0
        for name, _ in snapshot.declarations[1]:
            if name in seen:
                continue
            seen.add(name)
            target = name.replace(".", "/") + ".py"
            if not _MODULE.fullmatch(name) or target not in views:
                unknown.append(name)
                continue
            other = views[target][0]
            if len(other.raw) > max_bytes - used:
                omitted.append(target)
                continue
            items.append(dict(label=target, snapshot=other.provenance(), data=other.raw))
            used += len(other.raw)
        return self._result(status="BOUNDED_DIRECT_SYNTAX", items=tuple(items),
                            unknown=tuple(unknown), omitted=tuple(omitted),
                            returned_context_bytes=used)
