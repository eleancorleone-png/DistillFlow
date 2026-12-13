"""Task-scoped Dot/subagent ingress. No listener, discovery, network or platform ACK.

The trusted host supplies one authorized (project, task, source, stream_id)
grant and a transport. On a supported receipt notification call
DotReceiptAdapter(store, transport, grant).on_event(event_id). The only input
from the notification is its stable transport ID, never model-authored JSON.
The transport must authenticate the caller/source, enforce current permission
and event designation, and supply the complete immutable receipt roster via
describe(grant, event_id) -> Receipt. read(grant, event_id, part_id, byte_limit)
must enforce bounds at source and return Delivery for that exact part. Do not
derive routing, pins, completeness, or IDs from the body; if unavailable HOLD.
'body' is the reserved exact reader text (Dot source_text, subagent
native_result_text); all other keys are immutable attachment IDs, raw bytes.

Only a returned ACK means every listed part was read back in the private local
store. R1 schema initialization is separate; roster, capture rows and CAS
data commit atomically. On any Hold do not auto-retry: reconcile(event_id)
is read-only. An absent pin alone cannot resolve an ambiguous commit.
Requires the R1 trusted local Store, exclusive protocol for these source
streams, and trusted transport code, not a model-supplied transport. No claim
of historical identity, authenticity outside that boundary, or task closure.
"""
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
import sqlite3

import receipt_capture as aem
from storage import Hold

MAX_PARTS = 16
MAX_BYTES = 8 * 1024 * 1024
_BODY = {'dot': 'source_text', 'subagent': 'native_result_text'}
_DDL = """CREATE TABLE IF NOT EXISTS dot_event_v1(
    k TEXT PRIMARY KEY NOT NULL, envelope_sha TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS dot_event_no_edit BEFORE UPDATE ON dot_event_v1
BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS dot_event_no_delete BEFORE DELETE ON dot_event_v1
BEGIN SELECT RAISE(ABORT,'append only'); END;"""


@dataclass(frozen=True)
class Part:
    part_id: str
    kind: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Receipt:
    grant: tuple
    event_id: str
    parts: tuple
    designated: bool
    complete: bool


@dataclass(frozen=True)
class Delivery:
    grant: tuple
    event_id: str
    part_id: str
    kind: str
    complete: bool
    payload: object = field(repr=False)


def _id(value):
    return type(value) is str and aem.ID.fullmatch(value) is not None


def _grant(g):
    return (type(g) is tuple and len(g) == 4 and all(map(_id, g))
            and g[2] in _BODY)


def _hash(value):
    return sha256(json.dumps(value, separators=(',', ':')).encode('ascii')).hexdigest()


def _roster(r, grant, event):
    if (type(r) is not Receipt or not _grant(r.grant) or r.grant != grant
            or not _id(r.event_id) or r.event_id != event
            or r.designated is not True or r.complete is not True):
        raise Hold('UNBOUND_OR_INCOMPLETE_RECEIPT')
    if type(r.parts) is not tuple or not 1 <= len(r.parts) <= MAX_PARTS:
        raise Hold('INVALID_PART_COUNT')
    seen = set()
    total = 0
    for p in r.parts:
        if (type(p) is not Part or not _id(p.part_id) or p.part_id in seen
                or type(p.kind) is not str
                or p.kind != (_BODY[grant[2]] if p.part_id == 'body' else 'original_file')
                or type(p.size) is not int or not 0 < p.size <= aem.LIMIT
                or type(p.sha256) is not str or not re.fullmatch('[a-f0-9]{64}', p.sha256)):
            raise Hold('INVALID_RECEIPT_PART')
        seen.add(p.part_id)
        total += p.size
    if total > MAX_BYTES:
        raise Hold('RECEIPT_TOO_LARGE')
    return sorted(r.parts, key=lambda p: p.part_id)


def _bytes(d, grant, event, p):
    if (type(d) is not Delivery or not _grant(d.grant) or d.grant != grant
            or not _id(d.event_id) or d.event_id != event
            or not _id(d.part_id) or d.part_id != p.part_id
            or type(d.kind) is not str or d.kind != p.kind or d.complete is not True):
        raise Hold('UNBOUND_OR_INCOMPLETE_DELIVERY')
    data = d.payload
    if p.kind != 'original_file':
        if type(data) is not str or len(data) > p.size:
            raise Hold('INVALID_READER_TEXT')
        try:
            data = data.encode('utf-8', errors='strict')
        except UnicodeError:
            raise Hold('INVALID_READER_TEXT') from None
    if type(data) is not bytes or len(data) != p.size or sha256(data).hexdigest() != p.sha256:
        raise Hold('PART_BYTES_MISMATCH')
    return data


def _manifest(meta, p):
    return dict(meta, schema='aem.receipt_capture.v1', size=p.size,
                tier='private', sha256=p.sha256, task_closed=False,
                historical_identity='not_asserted', source_binding='adapter_asserted')


def _insert(db, store, grant, meta, p, data):
    # Mirror R1 capture's insert invariants inside the caller's transaction.
    # capture() manages its own COMMIT and cannot be nested.
    key = aem._binding(meta, grant)
    store._authorize(p.sha256, p.size, 'private')
    manifest = aem._json(_manifest(meta, p))
    row = (manifest, sha256(manifest).hexdigest())
    prior = db.execute('SELECT manifest,manifest_sha FROM receipt_capture_v1 WHERE k=?',
                       (key,)).fetchone()
    if prior is not None and prior != row:
        raise Hold('EVENT_CONFLICT')
    obj = db.execute('SELECT size,tier,body FROM objects WHERE sha=?', (p.sha256,)).fetchone()
    if obj is None and prior is None:
        db.execute('INSERT INTO objects(sha,size,tier,body) VALUES (?,?,?,?)',
                   (p.sha256, p.size, 'private', data))
    elif obj != (p.size, 'private', data):
        raise Hold('PRIVATE_CAS_CONFLICT')
    if prior is None:
        db.execute('INSERT INTO receipt_capture_v1 VALUES (?,?,?)', (key, *row))


def _commit(store, key, digest, grant, records):
    with store._db(write=True) as db:
        # executescript commits any active transaction. Initialize BOTH
        # schemas first, and only then begin the single event transaction.
        db.executescript(aem.DDL + _DDL)
        db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT envelope_sha FROM dot_event_v1 WHERE k=?', (key,)).fetchone()
        if row is not None:
            if row != (digest,):
                raise Hold('EVENT_PIN_MISSING_OR_CONFLICT')
            return  # duplicate: no writes or repairs, readback only
        db.execute('INSERT INTO dot_event_v1 VALUES (?,?)', (key, digest))
        for meta, p, data in records:
            _insert(db, store, grant, meta, p, data)
        db.commit()


class DotReceiptAdapter:
    def __init__(self, store, trusted_transport, grant):
        if not _grant(grant):
            raise Hold('INVALID_DOT_GRANT')
        self._store = store
        self._transport = trusted_transport
        self._grant = grant

    def on_event(self, event_id):
        return self._handle(event_id, reserve=True)

    def reconcile(self, event_id):
        return self._handle(event_id, reserve=False)

    def _handle(self, event, *, reserve):
        if not _id(event):
            raise Hold('INVALID_EVENT_ID')
        g, store = self._grant, self._store
        try:
            receipt = self._transport.describe(g, event)
        except Exception:
            raise Hold('DESCRIPTOR_UNAVAILABLE') from None
        parts = _roster(receipt, g, event)
        # Pin the complete set, not just independent CAS blobs. A task
        # reassignment within the same transport stream is also a conflict.
        key = _hash(['dot-event-v1', g[2], g[3], event])
        digest = _hash([g, event, [[p.part_id, p.kind, p.size, p.sha256] for p in parts]])
        records = []
        for p in parts:
            try:
                d = self._transport.read(g, event, p.part_id, p.size)
            except Exception:
                raise Hold('PART_UNAVAILABLE') from None
            meta = dict(project=g[0], task=g[1], source=g[2], stream_id=g[3],
                        event_id=event, part_id=p.part_id, kind=p.kind)
            records.append((meta, p, _bytes(d, g, event, p)))
        try:
            if reserve:
                _commit(store, key, digest, g, records)
            with store._db() as db:
                row = db.execute('SELECT envelope_sha FROM dot_event_v1 WHERE k=?',
                                 (key,)).fetchone()
                if row != (digest,):
                    raise Hold('EVENT_PIN_MISSING_OR_CONFLICT')
            captures = []
            for meta, p, data in records:
                manifest, raw = aem.readback(store, meta, trusted_grant=g)
                expected = _manifest(meta, p)
                if (type(raw) is not bytes or raw != data or type(manifest) is not dict
                        or manifest != expected or manifest['task_closed'] is not False
                        or type(manifest['size']) is not int):
                    raise Hold('EVENT_READBACK_MISMATCH')
                captures.append(_hash([*g, event, p.part_id]))
        except (sqlite3.Error, OSError, KeyError, TypeError, ValueError, RecursionError):
            raise Hold('STORE_UNAVAILABLE_VERIFY_ONLY') from None
        return dict(status='ack', envelope_sha=digest, capture_ids=captures, tier='private',
                    readback='verified_local', scope='local_only', task_closed=False)
