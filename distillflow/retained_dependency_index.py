"""Bounded in-process enrollment for dependency-first retained context."""
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from weakref import WeakSet
import json

from ._ollama import digest, wire
from .cross_turn import CrossTurn, LocalTurnAuthority
from .local_context import LocalContext, _Snapshot, _declarations
from .python_selection import _catalog_index, _plan_catalog, _validate_plan
from .turn_reuse import Hold

_ENROLLED = WeakSet()


@dataclass(frozen=True, eq=False)
class DependencyEnrollment:
    _raw: bytes = field(repr=False)
    enrollment_reads: int
    enrollment_bytes: int

    @property
    def sha256(self):
        return digest(self._raw)


def _check(session, allowed):
    if (type(session) is not CrossTurn or session._source_root is not None
            or type(session._authority) is not LocalTurnAuthority
            or type(allowed) is not tuple or not 1 <= len(allowed) <= 8
            or any(type(x) is not str for x in allowed) or len(set(allowed)) != len(allowed)):
        raise Hold("INDEX_SCOPE")


def enroll_dependencies(session, *, allowed):
    """Read verified approved snapshots once, separately from the cold turn."""
    _check(session, allowed)
    source = session._source
    with session._grant("read", allowed) as approved:
        if approved is not True:
            raise Hold("CURRENT_READ_NOT_AUTHORIZED")
        before_reads, before_bytes = source.custody_reads, source.custody_bytes
        pins = {x: source.provenance(x) for x in allowed}
        snapshots = {}
        for label, pin in pins.items():
            size = pin["snapshot_bytes"]
            if not size:
                raise Hold("EMPTY_SOURCE")
            raw = source.load(label, 0, size)
            if len(raw) != size or digest(raw) != pin["sha256"]:
                raise Hold("CONTEXT_INTEGRITY")
            snapshots[label] = (_Snapshot(raw, pin["task"], pin["sha256"],
                    pin["receipt_sha256"], _declarations(raw)), None)
        view = object.__new__(LocalContext)
        view._installation = source.installation
        view._manifest = source.manifest_sha256
        view._views = MappingProxyType(snapshots)
        data = dict(profile="Q02-RETAINED-DEPENDENCIES/1", allowed=allowed,
                    manifest=source.manifest_sha256, pins=pins,
                    index=_catalog_index(view, allowed))
        index = DependencyEnrollment(wire(data), source.custody_reads-before_reads,
                                     source.custody_bytes-before_bytes)
        _ENROLLED.add(index)
        return index


def prepare_indexed(session, *, index, retained_index_sha256, allowed, roots,
                    required=(), task, **options):
    """Plan from trusted metadata, then retrieve only the retained closure.

    This never accepts an imported graph solely because its bytes hash to a pin.
    In-process enrollment must have been performed via the supported entry point.
    """
    _check(session, allowed)
    _validate_plan(allowed, roots, required, task)
    with session._grant("read", allowed) as approved:
        if approved is not True:
            raise Hold("CURRENT_READ_NOT_AUTHORIZED")
        if (type(index) is not DependencyEnrollment or index not in _ENROLLED
                or retained_index_sha256 != index.sha256):
            raise Hold("INDEX_PIN_MISMATCH")
        source = session._source
        data = json.loads(index._raw)
        pins = {x: source.provenance(x) for x in allowed}
        if (data["profile"] != "Q02-RETAINED-DEPENDENCIES/1"
                or tuple(data["allowed"]) != allowed or data["manifest"] != source.manifest_sha256
                or data["pins"] != pins):
            raise Hold("INDEX_CATALOG_MISMATCH")
        if "dependencies" in data["index"]:
            data["index"]["dependencies"] = {k: tuple(v) for k,v in data["index"]["dependencies"].items()}
        plan = _plan_catalog(data["index"], allowed, roots, required, task)
        if not task.strip() or len(task.encode("utf-8")) > 8192:
            raise Hold("TURN_PLAN")
        chosen = tuple(row[0] for row in plan["optimized"])
        result = session.prepare(strategy="full", task=task, allowed=chosen, roots=roots, **options)
        return replace(result, preview=replace(result.preview, fallback_reason=plan["fallback_reason"]))