"""AEM-06 local append-only CAS for bounded blobs (stdlib; no network).

The whole store, snapshots and receipts are PRIVATE. Only public_bytes() is
an export projection; supply independently approved content hashes on each
access. No claim of OS isolation, independent custody, provenance or review.
Requires an existing, trusted, owner-controlled LOCAL parent directory and
no untrusted filesystem writers. Restore into a fresh path, never in place;
hold writers quiescent for recovery and supply the current checkpoint from
outside the rollback domain. Never auto-retry an ambiguous commit: verify it.
"""
import argparse
from contextlib import closing, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import uuid


class Hold(Exception):
    """Non-success; the reason code is not proof of global absence."""


def _digest(b):
    return hashlib.sha256(b).hexdigest()


def _validate(digest, size, tier):
    if not (type(digest) is str and re.fullmatch('[0-9a-f]{64}', digest)
            and type(size) is int and size >= 0 and tier in ('private', 'public')):
        raise Hold('INVALID_CLAIM')


def _check(data, digest, size):
    if type(data) is not bytes or size != len(data) or digest != _digest(data):
        raise Hold('BYTE_MISMATCH')


_SCHEMA = """
CREATE TABLE identity(id TEXT NOT NULL UNIQUE);
CREATE TABLE objects(
    seq INTEGER PRIMARY KEY,
    sha TEXT NOT NULL UNIQUE,
    size INTEGER NOT NULL CHECK(size>=0),
    tier TEXT NOT NULL CHECK(tier IN ('private','public')),
    body BLOB NOT NULL CHECK(length(body)=size)
);
CREATE TRIGGER no_edit BEFORE UPDATE ON objects
BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER no_delete BEFORE DELETE ON objects
BEGIN SELECT RAISE(ABORT,'append only'); END;
"""


class Store:
    def __init__(self, path, *, public_allow=()):
        self.root = Path(path).absolute()
        self.file = self.root / 'private.sqlite'
        if isinstance(public_allow, (str, bytes)):
            raise Hold('INVALID_POLICY')
        self._allow = frozenset(public_allow)
        for digest in self._allow:
            _validate(digest, 0, 'public')

    def _reserve(self):
        self.root.mkdir(mode=0o700, exist_ok=False)
        os.close(os.open(self.file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))

    @classmethod
    def create(cls, path, **policy):
        obj = cls(path, **policy)
        obj._reserve()
        with obj._db(write=True) as db:
            db.executescript(_SCHEMA)
            db.execute('INSERT INTO identity VALUES (?)', (uuid.uuid4().hex,))
        return obj

    @contextmanager
    def _db(self, write=False):
        for p, kind in ((self.root, stat.S_ISDIR), (self.file, stat.S_ISREG)):
            try:
                info = p.lstat()
            except OSError as e:
                raise Hold('STORE_UNAVAILABLE') from e
            if (not kind(info.st_mode) or
                    (os.name == 'posix' and
                     (info.st_mode & 0o077 or info.st_uid != os.geteuid()))):
                raise Hold('STORE_ACCESS_POLICY')
        uri = self.file.as_uri() + ('?mode=rw' if write else '?mode=ro')
        with closing(sqlite3.connect(uri, timeout=5, uri=True, isolation_level=None)) as db:
            db.execute('PRAGMA trusted_schema=OFF')
            if write:
                db.execute('PRAGMA synchronous=FULL')
            yield db

    def _authorize(self, digest, size, tier):
        _validate(digest, size, tier)
        if tier == 'public' and digest not in self._allow:
            raise Hold('PUBLIC_NOT_APPROVED')

    def _read(self, digest, size, tier):
        self._authorize(digest, size, tier)
        with self._db() as db:
            row = db.execute('SELECT size,tier,body FROM objects WHERE sha=?', (digest,)).fetchone()
            if row is None:
                raise Hold('NOT_IN_THIS_STORE')
            if row[:2] != (size, tier):
                raise Hold('CLASS_OR_SIZE_CONFLICT')
            _check(row[2], digest, size)
            return row[2]

    def read_bytes(self, sha256, size, tier='private'):
        """Return verified bytes for trusted local use only; not an export grant."""
        return self._read(sha256, size, tier)

    def public_bytes(self, sha256, size):
        return self._read(sha256, size, 'public')

    def verify(self, sha256, size, tier='private'):
        self._read(sha256, size, tier)
        return dict(sha256=sha256, size=size, tier=tier, readback='verified',
                    locator=f'cas:{tier}:sha256:{sha256}', scope='local_only')

    def put(self, data, sha256, size, tier='private', *, fault=None):
        """fault is test-only: simulate interruption either side of COMMIT."""
        self._authorize(sha256, size, tier)
        _check(data, sha256, size)
        if fault not in (None, 'before_commit', 'after_commit'):
            raise Hold('UNKNOWN_FAULT')
        with self._db(write=True) as db:
            db.execute('BEGIN IMMEDIATE')
            prior = db.execute('SELECT size,tier,body FROM objects WHERE sha=?',
                               (sha256,)).fetchone()
            if prior is not None:
                if prior != (size, tier, data):
                    raise Hold('IMMUTABLE_CONFLICT')
            else:
                db.execute('INSERT INTO objects(sha,size,tier,body) VALUES (?,?,?,?)',
                           (sha256, size, tier, data))
            if fault == 'before_commit':
                raise Hold('INTERRUPTED_BEFORE_COMMIT')
            db.commit()
        if fault == 'after_commit':
            raise Hold('OUTCOME_UNKNOWN_VERIFY_ONLY')
        return dict(self.verify(sha256, size, tier), inserted=prior is None)

    def checkpoint(self, *, retained=None):
        """Full scan, optionally require a retained (sequence, digest, head).

        A previous nonempty prefix is checked in order during this same
        scan. Does not authenticate the caller's pins or confer freshness.
        """
        if retained is not None and not (
                type(retained) is tuple and len(retained) == 3 and
                type(retained[0]) is int and retained[0] > 0 and
                all(type(v) is str and re.fullmatch('[0-9a-f]{64}', v) for v in retained[1:])):
            raise Hold('BAD_PREFIX_PIN')
        with self._db() as db:
            db.execute('BEGIN')
            if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise Hold('CORRUPT_DB')
            ids = db.execute('SELECT id FROM identity').fetchall()
            if len(ids) != 1 or not re.fullmatch('[a-f0-9]{32}', ids[0][0]):
                raise Hold('BAD_STORE_ID')
            identity = ids[0][0]
            h = hashlib.sha256(('aem06:v1:' + identity).encode('ascii'))
            count = 0
            for seq, digest, size, tier, data in db.execute(
                    'SELECT seq,sha,size,tier,body FROM objects ORDER BY seq'):
                count += 1
                if seq != count:
                    raise Hold('GENERATION_GAP')
                _validate(digest, size, tier)
                _check(data, digest, size)
                h.update(f'{seq}:{digest}:{size}:{tier}\n'.encode('ascii'))
                if retained is not None and count == retained[0]:
                    if retained[1:] != (digest, h.hexdigest()):
                        raise Hold('PREFIX_MISMATCH')
            if retained is not None and count < retained[0]:
                raise Hold('PREFIX_MISSING')
            return dict(store=identity, generation=count, head=h.hexdigest())

    def backup(self, destination):
        # The copy itself is transactionally consistent even with other writers.
        copy = Store(destination)
        copy._reserve()
        with self._db() as source, copy._db(write=True) as target:
            source.backup(target)
        return copy.checkpoint()

    @classmethod
    def restore(cls, backup, destination, *, latest):
        # Never accept a backup's self-reported head as independent freshness.
        source = cls(backup)
        if not isinstance(latest, dict) or type(latest.get('generation')) is not int:
            raise Hold('CURRENT_PIN_REQUIRED')
        if source.checkpoint() != latest:
            raise Hold('STALE_OR_WRONG_BACKUP')
        if source.backup(destination) != latest:
            raise Hold('RESTORE_CHANGED_QUARANTINE')
        return cls(destination)  # deny exports unless explicitly re-authorized


def main():
    parser = argparse.ArgumentParser(description='Verify one local private CAS object, read-only')
    parser.add_argument('store')
    parser.add_argument('sha256')
    parser.add_argument('size', type=int)
    opts = parser.parse_args()
    try:
        print(json.dumps(Store(opts.store).verify(opts.sha256, opts.size), sort_keys=True))
        return 0
    except (Hold, OSError, sqlite3.Error) as exc:
        print(json.dumps(dict(readback='blocked', reason=str(exc) if isinstance(exc, Hold)
                              else 'STORE_UNAVAILABLE_OR_INVALID')))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
