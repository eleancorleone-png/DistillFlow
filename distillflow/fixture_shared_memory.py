"""Synthetic W08 publication/revocation slice over the W02 fixture state.

Only explicit fixture sessions and synthetic-exportable fixture artifacts are
supported. This is not user authentication, a real public catalogue, a
persistent publication store, or authorization to access another live project.
Revocation applies to future mediated reads, not bytes already disclosed.
"""
from dataclasses import dataclass
from math import isfinite
import re
from time import monotonic_ns

from . import control
from .state import FixtureAuthority, Session, State, StateError, digest


ROUTES = ("ref", "cache", "index", "restore")
_ID = re.compile(r"fixture-[a-z0-9][a-z0-9-]{0,63}")
_SHA = re.compile(r"[0-9a-f]{64}")


class PublicationDenied(Exception):
    """A caller receives no payload or scope details on denial."""


def _check(ok):
    if not ok:
        raise PublicationDenied("FIXTURE_PUBLICATION_UNAVAILABLE")


def _tick():
    try:
        value = monotonic_ns()
    except Exception:
        value = None
    _check(type(value) is int and value >= 0)
    return value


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
    deadline_ns: int | None = None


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
        # Finite records only. A reference or a new W03 ticket never sets
        # this clock. Keep the pin separately from caller-visible metadata.
        self._windows = {}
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
                expected_epoch, lifetime_ns=None):
        """Optional positive integer ns; None retains the unlimited fixture.

        The 63-bit duration bound is a local input limit, not a default
        lifetime. Start at publication, after checking the W02 source.
        """
        _check(lifetime_ns is None or
               (type(lifetime_ns) is int and 0 < lifetime_ns < 2**63))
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
            acl_epoch = self._authority.acl_revision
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
            self._live()
            _check(self._authority.acl_revision == acl_epoch
                   and expected_epoch == self._epochs.get(artifact_id, 0)
                   and artifact_id not in self._records)
            deadline = None
            if lifetime_ns is not None:
                start = _tick()
                deadline = start + lifetime_ns
            record = Publication(artifact_id, source_sha256, actor, recipient, purpose,
                                 expected_epoch + 1, acl_epoch, deadline)
            if deadline is not None:
                self._windows[artifact_id] = (record, deadline, start)
            self._records[artifact_id] = record
            self._epochs[artifact_id] = record.epoch
            return record

    def _validity(self, record):
        """Under the W02 lock. Never reconstruct a window from a reference."""
        key = record.artifact_id
        window = self._windows.get(key)
        if window is None:
            _check(record.deadline_ns is None)
            return
        original, deadline, previous = window
        _check(original is record and type(record.deadline_ns) is int
               and record.deadline_ns == deadline and previous < deadline)
        try:
            now = _tick()
            _check(previous <= now < deadline)
        except PublicationDenied:
            # Unknown, regressed or expired: require revoke and a new epoch.
            self._windows[key] = (record, deadline, deadline)
            raise
        self._windows[key] = (record, deadline, now)

    def _approved(self, actor, record, purpose, ticket_deadline=None):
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
        # Optional extra veto from 025, never a source of W08 authority.
        if ticket_deadline is not None:
            _check(type(ticket_deadline) in (int, float) and isfinite(ticket_deadline))
            sample = control.monotonic()
            _check(type(sample) in (int, float) and isfinite(sample)
                   and 0 <= sample < ticket_deadline)
        self._validity(live)
        return live

    def derive(self, actor, publication, *, purpose, route, _ticket_deadline=None):
        _check(type(route) is str and route in ROUTES)
        with self._authority._lock:
            live = self._approved(actor, publication, purpose, _ticket_deadline)
            self._source(live.artifact_id, live.source_sha256)
            ref = Reference(live, route, self._identity)
            self._approved(actor, live, purpose, _ticket_deadline)
            return ref

    def consume(self, actor, reference, *, purpose, route, _ticket_deadline=None):
        _check(type(reference) is Reference and reference._live_instance is self._identity
               and type(route) is str and route in ROUTES and route == reference.route)
        with self._authority._lock:
            live = self._approved(actor, reference.publication, purpose, _ticket_deadline)
            data = self._source(live.artifact_id, live.source_sha256)
            self._approved(actor, live, purpose, _ticket_deadline)
            return data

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
            self._windows.pop(artifact_id, None)
            new_epoch = expected_epoch + 1
            self._epochs[artifact_id] = new_epoch
            return new_epoch
