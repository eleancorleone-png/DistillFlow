"""Trusted-server local CAR outbox, one dedicated private root per registered task.

The server, not a receipt, assigns the grant, event, transport kind and destination.
Map each task to ONE fixed root. Keep role secrets in separate server-controlled
custody outside this DB; never publish them or pass them in receipt JSON. Only
expose the scoped endpoints, never this object, SQLite path or registrar. As for
Store, use a trusted local parent with no untrusted writers. This is application
authorization, not OS separation, an identity service or rollback protection.

Registration pins the resolved private DB path AND Store ID. Migration to
a new path requires separately authorized registration, never implicit repin.
One supported wire: car.synthetic.receipt.v1. Archive pass and fail alike. On
uncertain commit use exact read_original / reconcile_source_ack, never reissue.
"""
from contextlib import contextmanager
import hashlib
import hmac
import json
import re
import secrets
import sqlite3

import car_receipt_adapter as car
import receipt_capture as rc
from storage import Hold, Store


ROLES = ('submit', 'original', 'ack_read', 'ack_write')
DDL = """
CREATE TABLE registration(id INTEGER PRIMARY KEY CHECK(id=1), config BLOB NOT NULL);
CREATE TABLE roles(role TEXT PRIMARY KEY NOT NULL, pin BLOB UNIQUE NOT NULL);
CREATE TABLE sealed(id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL,
                    digest TEXT NOT NULL);
CREATE TABLE confirmed(id INTEGER PRIMARY KEY CHECK(id=1), ack BLOB NOT NULL,
                       FOREIGN KEY(id) REFERENCES sealed(id));
""" + ''.join(
    f"CREATE TRIGGER {table}_{op} BEFORE {op} ON {table} "
    "BEGIN SELECT RAISE(ABORT,'immutable'); END;\n"
    for table in ('registration', 'roles', 'sealed', 'confirmed')
    for op in ('UPDATE', 'DELETE'))


def capability():
    return dict(schema='car.outbox.capability.v1', mode='private_local_sqlite',
                wire='car.synthetic.receipt.v1', task_scope='single_registration',
                roles=list(ROLES), destination='resolved_path_and_store_id', exact_bytes=True, ack='pinned_local_readback_required',
                live_car_site='not_connected', ordinary_chat_api='not_assumed',
                os_isolation='not_asserted', public_export=False,
                task_closed=False, auto_retry=False)


class _PrivateFile(Store):
    """Reuse R1 private parent/file and connection checks, not the AEM schema."""
    def __init__(self, root):
        super().__init__(root)
        self.file = self.root / 'outbox.sqlite'


class _Keys(dict):
    def __repr__(self):
        return '<private CAR role keys>'


def _pin(config, role, key):
    if type(key) is not bytes or len(key) != 32:
        raise Hold('CAR_ROLE_DENIED')
    return hmac.digest(key, b'car.outbox.v1\0' + role.encode('ascii') + b'\0' + config,
                       'sha256')


def _store_id(store):
    with store._db() as db:
        rows = db.execute('SELECT id FROM identity LIMIT 2').fetchall()
    if len(rows) != 1 or type(rows[0][0]) is not str or not re.fullmatch('[0-9a-f]{32}', rows[0][0]):
        raise Hold('INVALID_AEM_DESTINATION')
    return rows[0][0]


def _path(store):
    return str(store.file.resolve(strict=True))


def _metadata(grant, event_id, kind):
    car._grant(grant)
    if type(kind) is not str or kind not in car.KINDS:
        raise Hold('BAD_TRANSPORT_KIND')
    meta = dict(project=grant[0], task=grant[1], source=grant[2], stream_id=grant[3],
                event_id=event_id, part_id='receipt', kind=kind)
    rc._binding(meta, grant)
    return meta


def _packet(meta, raw, digest, grant):
    envelope = dict(meta, complete=True, sha256=digest)
    checked = car._validate(envelope, raw, grant, True)
    return (envelope, raw, True), checked


def _sealed(db, meta, grant):
    row = db.execute('SELECT body,digest FROM sealed WHERE id=1').fetchone()
    if row is None:
        raise Hold('NO_SEALED_RECEIPT')
    return _packet(meta, *row, grant)


class Outbox:
    """Server-side only. Opening never creates or rotates a registration."""
    def __init__(self, root, *, store):
        self._file = _PrivateFile(root)
        self._store = store

    @classmethod
    def register(cls, root, *, grant, event_id, kind, store):
        """Provision once. Secrets returned to trusted server only, not persisted here."""
        box = cls(root, store=store)
        meta = _metadata(grant, event_id, kind)
        keys = _Keys({role: secrets.token_bytes(32) for role in ROLES})
        if len(set(keys.values())) != len(ROLES):
            raise Hold('ROLE_KEY_COLLISION')
        try:
            config = rc._json(dict(meta=meta, store_id=_store_id(store), store_path=_path(store)))
            box._file._reserve()
            with box._file._db(write=True) as db:
                db.executescript('BEGIN IMMEDIATE;\n' + DDL)
                db.execute('INSERT INTO registration VALUES (1,?)', (config,))
                db.executemany('INSERT INTO roles VALUES (?,?)',
                               [(role, _pin(config, role, keys[role])) for role in ROLES])
                db.commit()
        except (OSError, sqlite3.Error) as exc:
            raise Hold('REGISTRATION_UNAVAILABLE_OR_EXISTS') from exc
        return box, keys

    @contextmanager
    def _authorized(self, role, key, *, grant=None, event=None, write=False,
                    pull_keys=None, actual_store=None):
        try:
            with self._file._db(write=write) as db:
                db.execute('PRAGMA foreign_keys=ON')
                db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                row = db.execute('SELECT config,pin FROM registration JOIN roles '
                                 'ON role=? WHERE id=1', (role,)).fetchone()
                if not row or not hmac.compare_digest(row[1], _pin(row[0], role, key)):
                    raise Hold('CAR_ROLE_DENIED')
                config = json.loads(row[0])
                meta = config['meta']
                scope = tuple(meta[k] for k in ('project', 'task', 'source', 'stream_id'))
                if role != 'submit':
                    car._grant(grant)
                    if grant != scope:
                        raise Hold('CAR_SCOPE_DENIED')
                    if pull_keys is None:
                        if type(event) is not str or event != meta['event_id']:
                            raise Hold('CAR_SCOPE_DENIED')
                    else:
                        for needed, secret in zip(('ack_read', 'ack_write'), pull_keys):
                            pin = db.execute('SELECT pin FROM roles WHERE role=?', (needed,)).fetchone()
                            if not pin or not hmac.compare_digest(pin[0], _pin(row[0], needed, secret)):
                                raise Hold('CAR_ROLE_DENIED')
                if pull_keys is not None or role == 'ack_write':
                    destinations = (self._store,) if actual_store is None else (self._store, actual_store)
                    for candidate in destinations:
                        if (_path(candidate) != config['store_path'] or
                                _store_id(candidate) != config['store_id']):
                            raise Hold('WRONG_AEM_DESTINATION')
                yield db, meta, scope, config['store_id']
                if write:
                    db.commit()
        except (OSError, sqlite3.Error, TypeError, ValueError, KeyError, RecursionError) as exc:
            raise Hold('CAR_OUTBOX_UNKNOWN_VERIFY_ONLY') from exc

    def submit(self, key, raw, *, complete):
        """Authenticated server transport supplies complete, not receipt text."""
        if complete is not True or type(raw) is not bytes or not 0 < len(raw) <= 65536:
            raise Hold('BAD_TRANSPORT_INPUT')
        digest = hashlib.sha256(raw).hexdigest()
        with self._authorized('submit', key, write=True) as (db, meta, grant, _):
            _packet(meta, raw, digest, grant)
            prior = db.execute('SELECT body,digest FROM sealed WHERE id=1').fetchone()
            if prior is None:
                db.execute('INSERT INTO sealed VALUES (1,?,?)', (raw, digest))
            elif prior != (raw, digest):
                raise Hold('CAR_SEAL_CONFLICT')
        return dict(event_id=meta['event_id'], sha256=digest, inserted=prior is None,
                    task_closed=False)

    def read_original(self, key, grant, event_id):
        with self._authorized('original', key, grant=grant, event=event_id) as state:
            return _sealed(*state[:3])[0]

    def read_ack(self, key, grant, event_id):
        with self._authorized('ack_read', key, grant=grant, event=event_id) as state:
            db, meta, scope, destination = state
            _, (_, capture_id, digest) = _sealed(db, meta, scope)
            row = db.execute('SELECT ack FROM confirmed WHERE id=1').fetchone()
            if row is None:
                return None
            expected = dict(schema='aem.car.ack.v1', capture_id=capture_id, event_id=event_id,
                            store_id=destination, sha256=digest, readback='verified_local',
                            scope='private_local', task_closed=False)
            if row[0] != rc._json(expected):
                raise Hold('CORRUPT_CAR_ACK')
            return expected

    def ack_once(self, key, grant, ack):
        """An archive claim cannot substitute for reading the pinned destination."""
        if type(ack) is not dict:
            raise Hold('BAD_CAR_ACK')
        with self._authorized('ack_write', key, grant=grant, event=ack.get('event_id'),
                              write=True) as state:
            db, meta, scope, destination = state
            packet, checked = _sealed(db, meta, scope)
            expected, _ = car._local(self._store, checked, packet[1], scope, True)
            if expected['store_id'] != destination or not car._matches(ack, expected):
                raise Hold('CAR_ACK_MISMATCH')
            data = rc._json(expected)
            prior = db.execute('SELECT ack FROM confirmed WHERE id=1').fetchone()
            if prior is None:
                db.execute('INSERT INTO confirmed VALUES (1,?)', (data,))
            elif prior != (data,):
                raise Hold('CAR_ACK_CONFLICT')

    def reader(self, original, ack_read):
        return _Reader(self, original, ack_read)

    def consumer(self, original, ack_read, ack_write):
        return _Consumer(self, original, ack_read, ack_write)


class _Reader:
    """Read-only recovery adapter: no pull, submit or ACK mutation."""
    def __init__(self, box, original, ack_read):
        self._box, self._original, self._ack_read = box, original, ack_read

    def read_original(self, grant, event_id):
        return self._box.read_original(self._original, grant, event_id)

    def read_ack(self, grant, event_id):
        return self._box.read_ack(self._ack_read, grant, event_id)


class _Consumer(_Reader):
    def __init__(self, box, original, ack_read, ack_write):
        super().__init__(box, original, ack_read)
        self._ack_write = ack_write

    def qualify_destination(self, store, grant):
        if store is None:
            raise Hold('WRONG_AEM_DESTINATION')
        with self._box._authorized('original', self._original, grant=grant,
                                   pull_keys=(self._ack_read, self._ack_write),
                                   actual_store=store):
            return True

    def pull(self, grant):
        # Check all consumer roles before permitting any local archive write.
        with self._box._authorized('original', self._original, grant=grant,
                                   pull_keys=(self._ack_read, self._ack_write)) as state:
            return _sealed(*state[:3])[0]

    def ack_once(self, grant, ack):
        self._box.ack_once(self._ack_write, grant, ack)


if __name__ == '__main__':
    print(json.dumps(capability(), sort_keys=True))
