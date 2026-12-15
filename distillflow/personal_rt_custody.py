"""Observer private originals: one externally pinned SQLite file per registration.

Requires a pre-protected local directory and trusted ancestors, exclusive of
candidate writes (including journals and rename). Never accept a path/pin from
an observed client. No ACL, independent qualification or backup-rollback claim.
Loss, restore or uncertain provisioning requires external reconciliation, not
another create. This is an observer library, not a candidate-side interface.
"""
import hashlib
import json
import os
import re
import sqlite3
import stat
import threading
from contextlib import closing, contextmanager
from pathlib import Path


class CustodyError(RuntimeError):
    pass


def _check(ok):
    if not ok:
        raise CustodyError('custody HOLD')


def _hash(data, limit=1048576):
    _check(type(data) is bytes and 0 < len(data) <= limit)
    return hashlib.sha256(data).hexdigest()


def _digest(value):
    _check(type(value) is str and re.fullmatch('[0-9a-f]{64}', value))
    return value


def _safe_path(path, creating=False):
    _check(path.is_absolute() and '..' not in path.parts and not path.drive.startswith('\\\\'))
    if os.name == 'nt':
        _check(all(':' not in part and not part.endswith((' ', '.')) for part in path.parts[1:]))
    for parent in path.parents:
        info = parent.lstat()
        _check(stat.S_ISDIR(info.st_mode) and not getattr(info, 'st_file_attributes', 0) & 1024)
    if not creating:
        info = path.lstat()
        _check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 4194304)
        _check(not getattr(info, 'st_file_attributes', 0) & 1024)


def _metadata(value):
    if value is None:
        return '{}'
    _check(type(value) is dict and set(value) ==
           {'http_status', 'json_media_type', 'framing', 'within_deadline'})
    _check(type(value['http_status']) is int and 100 <= value['http_status'] <= 599
           and type(value['json_media_type']) is bool
           and value['framing'] in ('content-length', 'chunked')
           and type(value['within_deadline']) is bool)
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def _check_terminal_transport(terminal, transport):
    if terminal in ('stop', 'length'):
        _check(transport is not None and transport['http_status'] == 200
               and transport['json_media_type'] and transport['within_deadline'])


class Custody:
    @classmethod
    def create(cls, db_path, registration, expected_request_sha256):
        """Provision once. Observer adapter validates registration semantics."""
        pin = _hash(registration, 16384)
        expected = _digest(expected_request_sha256)
        path = Path(db_path)
        try:
            _safe_path(path, creating=True)
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except (ValueError, OSError) as exc:
            raise CustodyError('provision HOLD') from exc
        store = cls(db_path, pin)
        with store._tx(True) as db:
            db.execute('CREATE TABLE log (seq INTEGER PRIMARY KEY CHECK(seq BETWEEN 1 AND 3), raw BLOB NOT NULL, tag TEXT NOT NULL, seal TEXT NOT NULL, meta TEXT NOT NULL)')
            for op in ('DELETE', 'UPDATE'):
                db.execute(f"CREATE TRIGGER deny_{op} BEFORE {op} ON log BEGIN SELECT RAISE(ABORT,'immutable'); END")
            store._append(db, 1, registration, expected, pin)
        return store

    def __init__(self, db_path, registration_sha256):
        self._path = Path(db_path)
        self._pin = _digest(registration_sha256)
        self._owner = None

    @contextmanager
    def _tx(self, write=False):
        try:
            _safe_path(self._path)
            uri = self._path.as_uri() + ('?mode=rw' if write else '?mode=ro')
            with closing(sqlite3.connect(uri, uri=True, timeout=2, isolation_level=None)) as db:
                db.execute('PRAGMA trusted_schema=OFF')
                if write:
                    _check(db.execute('PRAGMA journal_mode').fetchone() == ('delete',))
                    db.execute('PRAGMA synchronous=FULL')
                db.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
                yield db
                db.execute('COMMIT')
        except (sqlite3.Error, OSError, ValueError) as exc:
            raise CustodyError('storage HOLD') from exc

    @staticmethod
    def _seal(seq, raw, tag, previous, meta='{}'):
        return hashlib.sha256(f'{seq}:{previous}:{_hash(raw)}:{tag}:{meta}'.encode('ascii')).hexdigest()

    def _append(self, db, seq, raw, tag, previous, meta='{}'):
        db.execute('INSERT INTO log VALUES (?,?,?,?,?)',
                   (seq, raw, tag, self._seal(seq, raw, tag, previous, meta), meta))

    def _snapshot(self, db):
        rows = db.execute('SELECT seq,raw,tag,seal,meta FROM log ORDER BY seq LIMIT 4').fetchall()
        _check(1 <= len(rows) <= 3)
        previous = self._pin
        transport = None
        for i, (seq, raw, tag, seal, meta) in enumerate(rows, 1):
            _check(type(meta) is str and len(meta) <= 256 and (i == 3 or meta == '{}'))
            if i == 3 and meta != '{}':
                transport = json.loads(meta)
                _check(_metadata(transport) == meta)
            _check(seq == i)
            if i == 1:
                _check(_hash(raw, 16384) == self._pin)
                expected = _digest(tag)
            elif i == 2:
                _check(_hash(raw) == expected)
                _digest(tag)
            else:
                _check(tag in ('stop', 'length', 'unknown'))
            _check(seal == self._seal(i, raw, tag, previous, meta))
            previous = seal
        terminal = rows[2][2] if len(rows) == 3 else None
        _check_terminal_transport(terminal, transport)
        status = 'READY' if len(rows) == 1 else ('OBSERVED' if terminal in ('stop', 'length') else 'UNKNOWN')
        return dict(status=status, registration=rows[0][1], registration_sha256=self._pin,
                    expected_request_sha256=expected, request=rows[1][1] if len(rows) >= 2 else None,
                    request_sha256=expected if len(rows) >= 2 else None,
                    response=rows[2][1] if terminal else None,
                    response_sha256=_hash(rows[2][1]) if terminal else None,
                    terminal=terminal, transport=transport,
                    independent_qualified=False, formal_accepted=False), previous

    def read(self):
        """Owner-private receipt, never return originals to the candidate."""
        with self._tx() as db:
            return self._snapshot(db)[0]

    def reserve(self, request):
        """Only a successful return permits a single dispatch by this caller."""
        digest = _hash(request)
        nonce = os.urandom(32).hex()
        with self._tx(True) as db:
            receipt, previous = self._snapshot(db)
            _check(receipt['status'] == 'READY' and digest == receipt['expected_request_sha256'])
            self._append(db, 2, request, nonce, previous)
            seal = self._seal(2, request, nonce, previous)
        self._owner = (os.getpid(), threading.current_thread(), seal)

    def finish(self, response, terminal, *, transport=None):
        """Only the reserving instance/process/thread may append an observation.

        The observer classifies terminal, not the caller of its public API.
        """
        with self._tx(True) as db:
            receipt, previous = self._snapshot(db)
            _check(self._owner == (os.getpid(), threading.current_thread(), previous))
            self._owner = None
            _check(receipt['request'] is not None and receipt['response'] is None)
            _check(type(terminal) is str and terminal in ('stop', 'length', 'unknown'))
            meta = _metadata(transport)
            _check_terminal_transport(terminal, transport)
            self._append(db, 3, response, terminal, previous, meta)
