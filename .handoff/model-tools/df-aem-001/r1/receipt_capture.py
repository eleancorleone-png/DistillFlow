"""AEM private receipt capture for a trusted, task-scoped producer.

Not a chat listener. Caller must authenticate the delivery and transport IDs,
and pass live bytes or the supported reader's exact text. Never ingest every
message, scrape UI, or use a model summary as original evidence.
"""
from hashlib import sha256
import json
import re
import sqlite3

from storage import Hold

LIMIT = 5 * 1024 * 1024
SOURCES = {'chat', 'dot', 'subagent'}
KINDS = {'source_text', 'original_file', 'native_result_text'}
FIELDS = {'project', 'task', 'source', 'stream_id', 'event_id', 'part_id', 'kind'}
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:~-]{0,159}\Z', re.ASCII)
DDL = """CREATE TABLE IF NOT EXISTS receipt_capture_v1(
    k TEXT PRIMARY KEY NOT NULL, manifest BLOB NOT NULL, manifest_sha TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS receipt_capture_no_edit BEFORE UPDATE ON receipt_capture_v1
BEGIN SELECT RAISE(ABORT,'append only'); END;
CREATE TRIGGER IF NOT EXISTS receipt_capture_no_delete BEFORE DELETE ON receipt_capture_v1
BEGIN SELECT RAISE(ABORT,'append only'); END;"""


def _sha(data):
    return sha256(data).hexdigest()


def _json(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(',', ':')).encode('ascii')


def _binding(meta, grant):
    if type(meta) is not dict or set(meta) != FIELDS or any(
            type(x) is not str or not ID.fullmatch(x) for x in meta.values()):
        raise Hold('INVALID_CAPTURE_METADATA')
    project, task, source, stream = (meta[x] for x in ('project','task','source','stream_id'))
    if source not in SOURCES or meta['kind'] not in KINDS:
        raise Hold('UNSUPPORTED_SOURCE_OR_KIND')
    if grant != (project, task, source, stream):
        raise Hold('SOURCE_OUT_OF_SCOPE')
    # part_id comes from the delivery API, e.g. body or immutable attachment ID.
    # Exclude kind so misclassifying an already recorded part cannot overwrite it.
    return _sha(_json([project, task, source, stream, meta['event_id'], meta['part_id']]))


def capture(store, meta, payload, *, trusted_grant, complete, expected_sha256=None):
    """Puts exact bytes in private CAS then binds them to the immutable event.

    complete must come from transport metadata, not message text. An optional
    expected SHA-256 is an independently held input, not a provenance claim.
    Both bytes and event binding commit together; neither grants task closure.
    """
    key = _binding(meta, trusted_grant)
    if complete is not True:
        raise Hold('INCOMPLETE_SOURCE')
    if type(payload) is not bytes or not 0 < len(payload) <= LIMIT:
        raise Hold('INVALID_OR_OVERSIZE_BYTES')
    if meta['kind'] != 'original_file':
        try:
            payload.decode('utf-8', errors='strict')
        except UnicodeError as e:
            raise Hold('INVALID_UTF8_SOURCE_TEXT') from e
    digest, size = _sha(payload), len(payload)
    if expected_sha256 is not None and expected_sha256 != digest:
        raise Hold('SOURCE_DIGEST_MISMATCH')
    manifest = dict(meta, schema='aem.receipt_capture.v1', sha256=digest,
                    size=size, tier='private', source_binding='adapter_asserted',
                    historical_identity='not_asserted', task_closed=False)
    data = _json(manifest)
    # Single local transaction: canonical receipt bytes and event binding commit
    # together. Reuse R1 CAS structure, tier policy and held-DB integrity checks.
    store._authorize(digest, size, 'private')
    with store._db(write=True) as db:
        db.executescript(DDL)
        db.execute('BEGIN IMMEDIATE')
        prior = db.execute('SELECT manifest,manifest_sha FROM receipt_capture_v1 WHERE k=?',
                           (key,)).fetchone()
        if prior is not None and prior != (data, _sha(data)):
            raise Hold('EVENT_CONFLICT')
        obj = db.execute('SELECT size,tier,body FROM objects WHERE sha=?', (digest,)).fetchone()
        if obj is not None and obj != (size, 'private', payload):
            raise Hold('PRIVATE_CAS_CONFLICT')
        if obj is None:
            db.execute('INSERT INTO objects(sha,size,tier,body) VALUES (?,?,?,?)',
                       (digest,size,'private',payload))
        if prior is None:
            db.execute('INSERT INTO receipt_capture_v1 VALUES (?,?,?)', (key,data,_sha(data)))
        db.commit()
    if readback(store, meta, trusted_grant=trusted_grant) != (manifest, payload):
        raise Hold('READBACK_MISMATCH')
    return dict(manifest, capture_id=key, inserted=prior is None, readback='verified_local')


def readback(store, meta, *, trusted_grant):
    """Return private event manifest and exact original bytes; never publish."""
    key = _binding(meta, trusted_grant)
    try:
        with store._db() as db:
            row = db.execute('SELECT manifest,manifest_sha FROM receipt_capture_v1 WHERE k=?',
                             (key,)).fetchone()
    except sqlite3.OperationalError as e:
        raise Hold('CAPTURE_INDEX_UNAVAILABLE') from e
    if not row:
        raise Hold('EVENT_NOT_ARCHIVED')
    data, pin = row
    if type(data) is not bytes or _sha(data) != pin:
        raise Hold('EVENT_MANIFEST_CORRUPT')
    manifest = json.loads(data)
    if any(manifest[k] != meta[k] for k in FIELDS):
        raise Hold('SOURCE_BINDING_MISMATCH')
    return manifest, store.read_bytes(manifest['sha256'], manifest['size'], 'private')


def main():
    import argparse
    import sys
    from storage import Store
    p = argparse.ArgumentParser(description='Private AEM receipt intake for trusted adapters')
    p.add_argument('store')
    p.add_argument('meta')
    p.add_argument('payload')
    p.add_argument('--grant', nargs=4, required=True, metavar=('PROJECT','TASK','SOURCE','STREAM'))
    p.add_argument('--complete', action='store_true')
    p.add_argument('--sha256')
    args = p.parse_args()
    def bounded(path, maximum):
        with open(path, 'rb') as f:
            data = f.read(maximum + 1)
        if len(data) > maximum:
            raise Hold('INPUT_TOO_LARGE')
        return data
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise Hold('DUPLICATE_METADATA_KEY')
        return obj
    try:
        meta = json.loads(bounded(args.meta, 8192), object_pairs_hook=unique)
        result = capture(Store(args.store), meta, bounded(args.payload, LIMIT),
                         trusted_grant=tuple(args.grant), complete=args.complete,
                         expected_sha256=args.sha256)
        print(json.dumps(result, sort_keys=True))
    except Hold as exc:
        print(json.dumps(dict(status='hold', reason=str(exc))), file=sys.stderr)
        return 2
    except (OSError, ValueError, sqlite3.Error, RecursionError, KeyError, TypeError):
        print('{"status":"hold","reason":"INPUT_OR_STORE_UNAVAILABLE"}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
