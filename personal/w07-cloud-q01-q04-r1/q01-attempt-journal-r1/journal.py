"""One local SQLite file per new Q01 R2 synthetic attempt.

Only claim()'s first successfully returned grant permits ONE bounded fixture write.
Exceptions, missing DB, or absent return are never grants. Inspect via readback();
after CLAIMED only a separately retained observation can close the attempt.
No sockets, provider, credentials, historical import, migration or auto-retry.
"""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
import uuid

BODY = br'{"model":null,"provider":null,"request":{"fixture_id":"DF-PERSONAL-Q01-CANDIDATE-R2","schema_version":"1","text":"\u539f\u6587\nQ01-R2"},"transport":"loopback_only"}'
BODY_SHA = '31c3a340943e691fdcd1cb26bb5af42a5474d7123ff601f7ac594f6ed5ad7265'
SCHEMA = """CREATE TABLE attempt(
  singleton INTEGER PRIMARY KEY CHECK(singleton=1),
  nonce TEXT NOT NULL, frame BLOB NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('PREPARED','CLAIMED','ACKED')),
  ack BLOB, CHECK((state='ACKED')=(ack IS NOT NULL))
) STRICT"""


class Hold(Exception):
    """No grant, even if a previous effect may have occurred."""


def r2_frame(nonce):
    if type(nonce) is not str or not re.fullmatch('[0-9a-f]{32}', nonce):
        raise Hold('invalid_attempt')
    if sha256(BODY).hexdigest() != BODY_SHA:
        raise Hold('fixture_changed')
    return b'DFQ01R2:' + nonce.encode() + b':' + BODY_SHA.encode() + b':' + BODY


def _connect(path, mode):
    # Neither a claim nor a read can create a missing store.
    return sqlite3.connect(Path(path).resolve().as_uri() + '?mode=' + mode,
                           timeout=3, isolation_level=None, uri=True)


def initialize(path):
    """Caller must explicitly allocate a fresh attempt; never reuse after failure."""
    nonce = uuid.uuid4().hex
    packet = r2_frame(nonce)
    os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600))
    with closing(_connect(path, 'rw')) as db:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        db.execute(SCHEMA)
        db.execute("INSERT INTO attempt VALUES (1,?,?,'PREPARED',NULL)", (nonce, packet))
        db.execute('COMMIT')
    if readback(path, nonce, packet) != ('PREPARED', None):
        raise Hold('initial_readback')
    return nonce, packet


def _row(db, nonce, packet):
    if type(packet) is not bytes or packet != r2_frame(nonce):
        raise Hold('frame_or_attempt_conflict')
    rows = db.execute('SELECT singleton,nonce,frame,state,ack FROM attempt LIMIT 2').fetchall()
    if len(rows) != 1 or rows[0][:3] != (1, nonce, packet):
        raise Hold('journal_binding_conflict')
    state, raw = rows[0][3:]
    if state == 'ACKED':
        _check_ack(packet, raw)
    elif state not in ('PREPARED', 'CLAIMED') or raw is not None:
        raise Hold('invalid_state')
    return state, raw


def _check_ack(packet, raw):
    if type(raw) is not bytes or raw != b'DFQ01R2-ACK:' + sha256(packet).hexdigest().encode():
        raise Hold('ack_bytes_mismatch')


def readback(path, nonce, packet):
    """Return state and exact stored bytes. CLAIMED is unresolved, not sent/failed."""
    with closing(_connect(path, 'ro')) as db:
        return _row(db, nonce, packet)


def _move(path, nonce, packet, source, target, raw):
    with closing(_connect(path, 'rw')) as db:
        db.execute('PRAGMA synchronous=FULL')
        db.execute('BEGIN IMMEDIATE')
        state, _ = _row(db, nonce, packet)
        if state != source:
            raise Hold('transition_denied:' + state)
        update = db.execute('UPDATE attempt SET state=?,ack=? WHERE singleton=1 '
                            'AND state=? AND nonce=? AND frame=?',
                            (target, raw, source, nonce, packet))
        if update.rowcount != 1:
            raise Hold('write_conflict')
        db.execute('COMMIT')
    if readback(path, nonce, packet) != (target, raw):
        raise Hold('post_commit_uncertain')


def claim(path, nonce, packet):
    """Never infer permission from readback, only a fresh successful CAS return."""
    _move(path, nonce, packet, 'PREPARED', 'CLAIMED', None)
    return 'ONE_FIXTURE_WRITE'


def record_observation(path, nonce, packet, raw_ack, *, clean_eof):
    """Record exact caller-supplied synthetic ACK; not observer authentication."""
    if clean_eof is not True:
        raise Hold('missing_eof')
    _check_ack(packet, raw_ack)
    _move(path, nonce, packet, 'CLAIMED', 'ACKED', raw_ack)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Read-only R2 synthetic attempt status')
    parser.add_argument('path')
    parser.add_argument('nonce')
    args = parser.parse_args()
    status, ack = readback(args.path, args.nonce, r2_frame(args.nonce))
    print(json.dumps({'state': status, 'grant': False,
                      'ack_sha256': sha256(ack).hexdigest() if ack is not None else None,
                      'retry': False, 'qualified': False}))
