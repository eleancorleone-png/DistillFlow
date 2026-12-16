"""Synthetic W08 publication/revocation slice over the W02 fixture state.

Only explicit fixture sessions and synthetic-exportable fixture artifacts are
supported. This is not user authentication, a real public catalogue, a
persistent publication store, or authorization to access another live project.
Revocation applies to future mediated reads, not bytes already disclosed.
"""
from dataclasses import dataclass
import re

from .state import FixtureAuthority, Session, State, StateError, digest


ROUTES = ("ref", "cache", "index", "restore")
_ID = re.compile(r"fixture-[a-z0-9][a-z0-9-]{0,63}")
_SHA = re.compile(r"[0-9a-f]{64}")


class PublicationDenied(Exception):
    """A caller receives no payload or scope details on denial."""


def _check(ok):
    if not ok:
        raise PublicationDenied("FIXTURE_PUBLICATION_UNAVAILABLE")


def _id(value):
    return type(value) is str and _ID.fullmatch(value) is not None


def _session(value):
    return (type(value) is Session and _id(value.project_id)
            and _id(value.principal_id))


def _pin(value):
    return type(value) is str and _SHA.fullmatch(value) is not None


def _epoch(value):
    return type(value) is int and value >= 0


@dataclass(frozen=True)
class Publication:
    artifact_id: str
    source_sha256: str
    publisher: Session
    recipient: Session
    purpose: str
    epoch: int
    acl_epoch: int


@dataclass(frozen=True)
class Reference:
    """This is a lookup reference, never an authority or a cached payload."""
    publication: Publication
    route: str
    _live_instance: object


class FixtureSharedMemory:
    """Publish to one exact fixture recipient/purpose over the W02 ACL lock.

    Entries and tombstones are volatile and are never restored from a product
    backup. Losing the live instance fails closed, including after recreation.
    An unrelated change of the fixture ACL epoch conservatively invalidates
    the active publication. This slice intentionally has no CLI or network.
    """

    def __init__(self, state, *, publisher):
        _check(type(state) is State and type(state.authority) is FixtureAuthority
               and _session(publisher))
        self._state = state
        self._authority = state.authority
        self._publisher = publisher
        self._identity = object()
        self._records = {}
        self._epochs = {}
        self._restart_required = set()
        self._restart_fenced = set()

    def _live(self):
        _check(not self._state._closed)
        try:
            self._state._assert_writer()
        except StateError:
            _check(False)

    def _source(self, artifact_id, expected_sha256):
        """Re-read exact live W02 bytes; never return bytes from a derivative."""
        try:
            raw = self._state.read_artifact(self._publisher, artifact_id)
        except StateError:
            _check(False)
        _check(digest(raw) == expected_sha256)
        return raw

    def publish(self, actor, *, artifact_id, source_sha256, recipient, purpose,
                expected_epoch):
        _check(_session(actor) and actor == self._publisher and _id(artifact_id)
               and _pin(source_sha256) and _session(recipient) and _id(purpose)
               and recipient.project_id != actor.project_id and _epoch(expected_epoch))
        with self._authority._lock:
            self._live()
            _check(expected_epoch == self._epochs.get(artifact_id, 0)
                   and artifact_id not in self._records
                   and all(self._authority.permits(actor, action)
                           for action in ("read", "export", "write"))
                   and self._authority.permits(recipient, "read"))
            # Reuse W02's live metadata, but do not export a project or expose
            # unrelated metadata. Synthetic local-only never becomes publishable.
            try:
                rows = self._state.read_category(actor, "user_data")
            except StateError:
                _check(False)
            metadata = next((row for row in rows
                             if row.get("type") == "artifact"
                             and row.get("id") == artifact_id), None)
            _check(metadata is not None
                   and metadata["retention_class"] == "synthetic_exportable"
                   and metadata["source"] == "fixture-w08")
            self._source(artifact_id, source_sha256)
            record = Publication(artifact_id, source_sha256, actor, recipient, purpose,
                                 expected_epoch + 1, self._authority.acl_revision)
            self._records[artifact_id] = record
            self._epochs[artifact_id] = record.epoch
            return record

    def _approved(self, actor, record, purpose):
        self._live()
        _check(_session(actor) and type(record) is Publication
               and _id(record.artifact_id) and _id(purpose))
        live = self._records.get(record.artifact_id)
        _check(live is record and (record.artifact_id, record.epoch) not in self._restart_fenced
               and actor == live.recipient
               and purpose == live.purpose and live.acl_epoch == self._authority.acl_revision
               and self._authority.permits(actor, "read")
               and self._authority.permits(live.publisher, "read")
               and self._authority.permits(live.publisher, "export"))
        return live

    def derive(self, actor, publication, *, purpose, route):
        _check(type(route) is str and route in ROUTES)
        with self._authority._lock:
            live = self._approved(actor, publication, purpose)
            self._source(live.artifact_id, live.source_sha256)
            return Reference(live, route, self._identity)

    def consume(self, actor, reference, *, purpose, route):
        _check(type(reference) is Reference and reference._live_instance is self._identity
               and type(route) is str and route in ROUTES and route == reference.route)
        with self._authority._lock:
            live = self._approved(actor, reference.publication, purpose)
            return self._source(live.artifact_id, live.source_sha256)

    def revoke(self, actor, *, artifact_id, expected_epoch):
        _check(_id(artifact_id) and _epoch(expected_epoch))
        with self._authority._lock:
            # A captured restart publication uses the out-of-archive retention
            # protocol, which denies reads before any local revocation effects.
            _check((artifact_id, expected_epoch) not in self._restart_required)
            return self._revoke(actor, artifact_id=artifact_id, expected_epoch=expected_epoch)

    def _revoke(self, actor, *, artifact_id, expected_epoch):
        _check(_session(actor) and actor == self._publisher
               and _id(artifact_id) and _epoch(expected_epoch))
        with self._authority._lock:
            self._live()
            live = self._records.get(artifact_id)
            _check(live is not None and live.epoch == expected_epoch
                   and self._authority.permits(actor, "write"))
            del self._records[artifact_id]
            new_epoch = expected_epoch + 1
            self._epochs[artifact_id] = new_epoch
            return new_epoch
