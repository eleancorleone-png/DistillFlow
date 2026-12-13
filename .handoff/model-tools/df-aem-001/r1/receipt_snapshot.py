"""Private R1 CAS + receipt_capture_v1 checkpoint. No publication or task closure.

Use trusted local paths and quiescent writers as for storage.Store.restore.
Keep the latest pin separately outside the rollback domain. Never mint a pin
from a backup for recovery: local consistency is not provenance or freshness.
Dot reservations may predate part capture; commit them even if incomplete.
This does NOT validate a complete Dot roster or authorize redelivery. Only
the adapter's read-only reconcile with a trusted source can attest a match.
External CAR outbox state is not part of this local database.
A failed copy must remain quarantined, never promoted or retried in place.
"""
from contextlib import closing
from hashlib import sha256
import json
import re
import sqlite3

import receipt_capture as rc
from storage import Hold, Store, _SCHEMA, _check, _validate


def _schema(db):
    return db.execute('SELECT type,name,tbl_name,sql FROM sqlite_master '
                      'ORDER BY type,name').fetchall()


def _receipt(db, key, data, pin):
    if type(data) is not bytes or len(data) > 8192 or rc._sha(data) != pin:
        raise Hold('BAD_MANIFEST_BYTES')
    m = json.loads(data)
    meta = {name: m[name] for name in rc.FIELDS}
    # Reconstruct key only. No authority is derived from self-reported metadata.
    scope = tuple(meta[x] for x in ('project', 'task', 'source', 'stream_id'))
    if rc._binding(meta, scope) != key:
        raise Hold('BAD_EVENT_BINDING')
    digest, size = m['sha256'], m['size']
    _validate(digest, size, 'private')
    expected = dict(meta, schema='aem.receipt_capture.v1', sha256=digest,
                    size=size, tier='private', source_binding='adapter_asserted',
                    historical_identity='not_asserted', task_closed=False)
    if not 0 < size <= rc.LIMIT or data != rc._json(expected):
        raise Hold('BAD_MANIFEST_FIELDS')
    obj = db.execute('SELECT size,tier,body FROM objects WHERE sha=?', (digest,)).fetchone()
    if not obj or obj[:2] != (size, 'private'):
        raise Hold('PRIVATE_OBJECT_MISMATCH')
    _check(obj[2], digest, size)
    if meta['kind'] != 'original_file':
        obj[2].decode('utf-8', errors='strict')


def checkpoint(store):
    """Read a single consistent snapshot; require at least one intake index."""
    try:
        with store._db() as db, closing(sqlite3.connect(':memory:')) as ref:
            db.execute('BEGIN')
            names = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            capture = 'receipt_capture_v1' in names
            dot = 'dot_event_v1' in names
            if not (capture or dot):
                raise Hold('NO_INTAKE_INDEX')
            ref.executescript(_SCHEMA)
            if capture:
                ref.executescript(rc.DDL)
            if dot:
                from dot_receipt_adapter import _DDL
                ref.executescript(_DDL)
            if _schema(db) != _schema(ref):
                raise Hold('NOT_R1_RECEIPT_SCHEMA')
            if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise Hold('CORRUPT_DB')
            ids = db.execute('SELECT id FROM identity').fetchall()
            if len(ids) != 1 or not re.fullmatch('[a-f0-9]{32}', ids[0][0]):
                raise Hold('BAD_STORE_ID')
            identity = ids[0][0]
            h = sha256(('aem.receipt_snapshot.v1:' + identity).encode('ascii'))
            objects = receipts = 0
            for seq, digest, size, tier, body in db.execute(
                    'SELECT seq,sha,size,tier,body FROM objects ORDER BY seq'):
                objects += 1
                if seq != objects:
                    raise Hold('GENERATION_GAP')
                _validate(digest, size, tier)
                _check(body, digest, size)
                h.update(rc._json(['blob', seq, digest, size, tier]))
            h.update(rc._json(['indexes', capture, dot]))
            if dot:
                for key, digest in db.execute('SELECT k,envelope_sha FROM dot_event_v1 ORDER BY k'):
                    _validate(key, 0, 'private')
                    _validate(digest, 0, 'private')
                    h.update(rc._json(['dot-reservation', key, digest]))
            rows = db.execute(
                    'SELECT k,manifest,manifest_sha FROM receipt_capture_v1 ORDER BY k') if capture else ()
            for key, data, pin in rows:
                _receipt(db, key, data, pin)
                receipts += 1
                h.update(rc._json(['event', key, pin]))
            return dict(schema='aem.receipt_snapshot.v1', store=identity,
                        objects=objects, receipts=receipts, head=h.hexdigest())
    except (ImportError, sqlite3.Error, OSError, TypeError, ValueError, KeyError, RecursionError) as exc:
        raise Hold('INVALID_RECEIPT_STORE') from exc


def verify(store, *, latest):
    current = checkpoint(store)
    if (type(latest) is not dict or type(latest.get('objects')) is not int
            or type(latest.get('receipts')) is not int or current != latest):
        raise Hold('MISSING_OR_MISMATCHED_RECEIPT_PIN')
    return current


def backup(store, destination, *, latest):
    verify(store, latest=latest)
    store.backup(destination)  # R1 blob-only return value is NOT a receipt pin.
    return verify(Store(destination), latest=latest)


def restore(backup_path, destination, *, latest):
    backup(Store(backup_path), destination, latest=latest)
    return Store(destination)  # fresh path, no public export grants
