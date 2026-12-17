"""One synthetic W08 publication reviewed after process restart, not a writer.

W02 preview_backup remains same-project and read-only. An injected current
FixtureAuthority and an independently retained fixture checkpoint jointly
decide whether its exact bytes may be mediated to the fixed fixture recipient.
The archive is evidence, never the authority. No DB restore, takeover, real
cross-project authorization, production persistence or global rollback claim.

The keeper is injected by the fixture controller: one serialized writer and
an authoritative, read-after-write current() are caller obligations, not
keeper-side CAS or concurrent-writer guarantees. W02 CAS is not reused for
keeper storage. If an attempted UNKNOWN write definitely does not commit,
no durable revocation has begun: the submitting instance is locally fenced,
but a fresh reader can still use the keeper's ACTIVE publication. If UNKNOWN
was retained and its acknowledgement was lost, fresh readers deny.
"""
import json
import re

from .fixture_shared_memory import (
    FixtureSharedMemory, Publication, PublicationDenied, ROUTES,
    _check, _epoch, _id, _pin, _session,
)
from .recovery import preview_backup
from .state import FixtureAuthority, Session, StateError, canonical, digest


_PROFILE = "DF-W08-SYNTHETIC-RESTART/1"
_FIELDS = {
    "lineage", "backup_sha256", "artifact_id", "source_sha256", "publisher",
    "recipient", "purpose", "publication_epoch", "acl_epoch",
}
_STATUS = ("ACTIVE", "UNKNOWN", "REVOKED")
_DENIED = "FIXTURE_PUBLICATION_UNAVAILABLE"


def _same(left, right):
    return canonical(left) == canonical(right)


def _copy(value):
    return json.loads(canonical(value))


def _parse_session(value):
    _check(type(value) is list and len(value) == 2)
    result = Session(*value)
    _check(_session(result))
    return result


def _parse_binding(value):
    _check(type(value) is dict and set(value) == _FIELDS)
    publisher = _parse_session(value["publisher"])
    recipient = _parse_session(value["recipient"])
    _check(publisher.project_id != recipient.project_id
           and type(value["lineage"]) is str
           and re.fullmatch(r"[0-9a-f]{32}", value["lineage"]) is not None
           and _pin(value["backup_sha256"]) and _pin(value["source_sha256"])
           and _id(value["artifact_id"]) and _id(value["purpose"])
           and _epoch(value["publication_epoch"]) and value["publication_epoch"] > 0
           and _epoch(value["acl_epoch"]))
    return publisher, recipient


def _held(current):
    _check(callable(current))
    try:
        value = current()
    except Exception:
        raise PublicationDenied(_DENIED) from None
    if value is None:
        return None
    _check(type(value) is dict and set(value) == {"profile", "binding", "status", "current_epoch"}
           and type(value["profile"]) is str and value["profile"] == _PROFILE
           and type(value["status"]) is str and value["status"] in _STATUS
           and _epoch(value["current_epoch"]))
    _parse_binding(value["binding"])
    _check(value["current_epoch"] == value["binding"]["publication_epoch"]
           + (value["status"] != "ACTIVE"))
    return _copy(value)


def _persist(retain, current, checkpoint):
    _check(callable(retain))
    try:
        retain(_copy(checkpoint))
    except Exception:
        raise PublicationDenied(_DENIED) from None
    _check(_same(_held(current), checkpoint))


def _binding(publication, lineage, backup_pin):
    return {
        "lineage": lineage, "backup_sha256": backup_pin,
        "artifact_id": publication.artifact_id, "source_sha256": publication.source_sha256,
        "publisher": [publication.publisher.principal_id, publication.publisher.project_id],
        "recipient": [publication.recipient.principal_id, publication.recipient.project_id],
        "purpose": publication.purpose, "publication_epoch": publication.epoch,
        "acl_epoch": publication.acl_epoch,
    }


def seal(memory, actor, publication, *, current, retain):
    """Freeze only unlimited publications. This format has no live clock."""
    _check(type(memory) is FixtureSharedMemory and _session(actor)
           and type(publication) is Publication and actor == memory._publisher
           and publication.deadline_ns is None)
    with memory._authority._lock:
        # No keeper callbacks, backup, or enrollment for a finite record,
        # even if still live or presented without its public deadline.
        _check(_id(publication.artifact_id) and publication.artifact_id not in memory._windows)
        live = memory._approved(publication.recipient, publication, publication.purpose)
        _check((live.artifact_id, live.epoch) not in memory._restart_required and _held(current) is None)
        memory._source(live.artifact_id, live.source_sha256)
        try:
            backup = memory._state.backup_project(actor)
        except (StateError, ValueError):
            raise PublicationDenied(_DENIED) from None
        binding = _binding(live, memory._state.lineage, digest(canonical(backup)))
        _parse_binding(binding)
        checkpoint = {"profile": _PROFILE, "binding": binding, "status": "ACTIVE",
                      "current_epoch": live.epoch}
        # Enroll before invoking external retention. An uncertain write cannot
        # leave a direct local revoke path that bypasses the external HOLD.
        memory._restart_required.add((live.artifact_id, live.epoch))
        _persist(retain, current, checkpoint)
        return {"profile": _PROFILE, "binding": _copy(binding), "backup": backup}


def revoke(memory, actor, publication, *, current, retain):
    """Retain UNKNOWN before local revocation; acknowledge only retained revoke."""
    _check(type(memory) is FixtureSharedMemory and _session(actor)
           and type(publication) is Publication and actor == memory._publisher
           and _id(publication.artifact_id))
    with memory._authority._lock:
        memory._live()
        active = _held(current)
        _check(active is not None and active["status"] == "ACTIVE"
               and (publication.artifact_id, publication.epoch) in memory._restart_required
               and memory._records.get(publication.artifact_id) is publication
               and memory._authority.permits(actor, "write")
               and _same(active["binding"], _binding(publication, memory._state.lineage,
                                                     active["binding"]["backup_sha256"])))
        pending = dict(active, status="UNKNOWN", current_epoch=publication.epoch + 1)
        memory._restart_fenced.add((publication.artifact_id, publication.epoch))
        _persist(retain, current, pending)
        _check(memory._revoke(actor, artifact_id=publication.artifact_id,
                             expected_epoch=publication.epoch) == pending["current_epoch"])
        revoked = dict(pending, status="REVOKED")
        _persist(retain, current, revoked)
        return _copy(revoked)


class RestartReview:
    """Re-derive fresh references only while the exact current fixture remains active."""
    def __init__(self, authority, archive, *, current):
        _check(type(authority) is FixtureAuthority and callable(current)
               and type(archive) is dict and set(archive) == {"profile", "binding", "backup"}
               and type(archive["profile"]) is str and archive["profile"] == _PROFILE)
        self._authority = authority
        self._publisher, self._recipient = _parse_binding(archive["binding"])
        # Freeze the entire archive; a held checkpoint and an archive (even an
        # exact old copy) are distinct inputs with different responsibilities.
        try:
            self._archive = _copy(archive)
        except (TypeError, ValueError, RecursionError):
            raise PublicationDenied(_DENIED) from None
        self._current = current

    def _approve(self, actor, purpose):
        a = self._authority
        binding = self._archive["binding"]
        active = _held(self._current)
        _check(_session(actor) and actor == self._recipient and _id(purpose)
               and purpose == binding["purpose"] and active is not None
               and active["status"] == "ACTIVE" and _same(active["binding"], binding)
               and a.acl_revision == binding["acl_epoch"]
               and a.permits(actor, "read")
               and all(a.permits(self._publisher, action)
                       for action in ("read", "export", "backup")))
        return binding

    def _read(self, actor, purpose):
        binding = self._approve(actor, purpose)
        backup = self._archive["backup"]
        try:
            view = preview_backup(backup, self._authority, self._publisher,
                                  expected_digest=binding["backup_sha256"])
            _check(backup["manifest"]["lineage_id"] == binding["lineage"])
            rows = view.preview(self._publisher, "user_data")
            row = next((r for r in rows if r.get("type") == "artifact"
                        and r.get("id") == binding["artifact_id"]), None)
            _check(row is not None and row["retention_class"] == "synthetic_exportable"
                   and row["source"] == "fixture-w08")
            raw = bytes.fromhex(row["bytes_hex"])
            _check(digest(raw) == row["digest"] == binding["source_sha256"])
        except (StateError, TypeError, ValueError, KeyError, RecursionError):
            raise PublicationDenied(_DENIED) from None
        self._approve(actor, purpose)
        return raw

    def _reference(self, route):
        _check(type(route) is str and route in ROUTES)
        return {"profile": _PROFILE, "route": route,
                "binding_sha256": digest(canonical(self._archive["binding"]))}

    def derive(self, actor, *, purpose, route):
        reference = self._reference(route)
        with self._authority._lock:
            self._read(actor, purpose)
            return reference

    def consume(self, actor, reference, *, purpose, route):
        expected = self._reference(route)
        _check(type(reference) is dict and set(reference) == set(expected)
               and all(type(v) is str for v in reference.values()) and reference == expected)
        with self._authority._lock:
            return self._read(actor, purpose)
