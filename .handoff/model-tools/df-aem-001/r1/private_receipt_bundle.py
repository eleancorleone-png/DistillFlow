"""Private AEM snapshot envelope; no networking, upload, public export, or auto retry.

Use trusted local paths. The expected container digest and latest receipt pin
must be retained independently of the returned blob; never self-trust a
download. Backup/restoration copies to fresh paths and keeps data private.
"""
from base64 import b64decode, b64encode
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import receipt_snapshot as snapshot
from storage import Hold

LIMIT = 8 * 1024 * 1024
_WIRE = (LIMIT + 2) // 3 * 4 + 256
_VERSION = 'aem.private-receipt-backup.v1'


def _read(path, limit):
    with Path(path).open('rb') as stream:
        data = stream.read(limit + 1)
    if len(data) > limit or not data:
        raise Hold('BACKUP_SIZE_OUT_OF_SCOPE')
    return data


def _new(path, data):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd,'wb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def pack(store, destination, *, latest):
    output = Path(destination)
    with TemporaryDirectory(dir=output.absolute().parent) as temp:
        copy = Path(temp) / 'snapshot'
        snapshot.backup(store, copy, latest=latest)
        data = _read(copy / 'private.sqlite', LIMIT)
        encoded = _envelope(data)
        _new(output, encoded)
        if _read(output, _WIRE) != encoded:
            raise Hold('CONTAINER_READBACK_MISMATCH')
    return dict(sha256=sha256(encoded).hexdigest(), size=len(encoded), tier='private')


def _envelope(data):
    return (json.dumps(dict(schema=_VERSION, database=b64encode(data).decode('ascii')),
                       separators=(',', ':'), sort_keys=True) + '\n').encode('ascii')


def restore(container, destination, *, expected_sha256, latest):
    if type(expected_sha256) is not str or not re.fullmatch('[0-9a-f]{64}', expected_sha256):
        raise Hold('INDEPENDENT_CONTAINER_PIN_REQUIRED')
    encoded = _read(container, _WIRE)
    if sha256(encoded).hexdigest() != expected_sha256:
        raise Hold('CONTAINER_DIGEST_MISMATCH')
    try:
        decoded = json.loads(encoded)
        if (type(decoded) is not dict or set(decoded) != {'schema','database'}
                or decoded['schema'] != _VERSION or type(decoded['database']) is not str):
            raise ValueError
        data = b64decode(decoded['database'], validate=True)
        if (not data.startswith(b'SQLite format 3\0') or len(data) > LIMIT
                or _envelope(data) != encoded):
            raise ValueError
    except (ValueError, RecursionError) as exc:
        raise Hold('INVALID_PRIVATE_BACKUP_CONTAINER') from exc
    dest = Path(destination).absolute()
    with TemporaryDirectory(dir=dest.parent) as temp:
        private = Path(temp) / 'source'
        private.mkdir(mode=0o700)
        _new(private / 'private.sqlite', data)
        return snapshot.restore(private, dest, latest=latest)
