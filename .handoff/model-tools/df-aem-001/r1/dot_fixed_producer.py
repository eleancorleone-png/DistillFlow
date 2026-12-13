"""One approved local synthetic producer; not a Dot platform listener.

From a trusted code directory, with the R1 modules installed alongside:
    python -B dot_fixed_producer.py start NEW_PRIVATE_RUN_DIRECTORY
    python -B dot_fixed_producer.py reconcile SAME_RUN_DIRECTORY

The trusted host allocates one fresh path per authorized dispatch under a
private, stable local parent. Never delete, replace, restore in place, or
change the run directory to resolve an unknown outcome. Same assumptions as
storage.Store: no untrusted writers, no rollback, local SQLite, trusted Python.
The sibling producer journal is required for recovery; an archive-only
receipt snapshot does NOT include dispatch state. There is no retry, external
callback subscription, arbitrary command, model relay, or task closure.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import struct
import subprocess
import sys

from dot_receipt_adapter import Delivery, DotReceiptAdapter, Part, Receipt
from storage import Hold, Store

_GRANT = ('DF-AEM-001', 'FIXED-SHA256-ABC-V1', 'dot', 'local-fixed-producer-v1')
_CHECK = "import hashlib,sys;sys.stdout.buffer.write(hashlib.sha256(b'abc').digest())"
_EXPECTED = bytes.fromhex('ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')
_LIMIT = 65536
_HEADER = struct.Struct('>iII')


def _json(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':')).encode('ascii')


def _identity(store):
    with store._db() as db:
        ids = db.execute('SELECT id FROM identity LIMIT 2').fetchall()
    if len(ids) != 1 or not re.fullmatch('[a-f0-9]{32}', ids[0][0]):
        raise Hold('INVALID_STORE_ID')
    return ids[0][0]


def _append(journal, data):
    # J1 dispatch before launch, J2 exact completion before delivery, J3 ACK
    # only after successful local archive readback. No update or blind retry.
    if not journal.put(data, sha256(data).hexdigest(), len(data))['inserted']:
        raise Hold('JOURNAL_CONFLICT')


def _journal(journal):
    with journal._db() as db:
        entries = db.execute('SELECT seq,sha,size,tier FROM objects ORDER BY seq LIMIT 4').fetchall()
    if not 1 <= len(entries) <= 3:
        raise Hold('INVALID_JOURNAL')
    rows = []
    for n, (seq, digest, size, tier) in enumerate(entries, 1):
        if seq != n or tier != 'private' or not 0 < size <= 2 * _LIMIT + 4096:
            raise Hold('INVALID_JOURNAL')
        rows.append(journal.read_bytes(digest, size))
    return rows


def _dispatch(journal, archive):
    event = 'run-' + _identity(journal)
    pin = _json(dict(schema='dispatch.v1', grant=_GRANT, event=event,
                     store=_identity(archive), check=sha256(_CHECK.encode()).hexdigest()))
    return event, pin


def _invoke():
    # Fixed known-answer test only. No user input, environment-based Python
    # startup hooks, inherited stdin, shell, or caller-selected executable.
    proc = subprocess.run([sys.executable, '-I', '-S', '-B', '-c', _CHECK],
                          stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
    return proc.returncode, proc.stdout, proc.stderr


def _completion(code, out, err):
    if (type(code) is not int or not -(2**31) <= code < 2**31
            or any(type(x) is not bytes or len(x) > _LIMIT for x in (out, err))):
        raise Hold('INVALID_COMPLETION')
    return b'out.v1:' + _HEADER.pack(code, len(out), len(err)) + out + err


class _LocalDelivery:
    """Only the producer's persisted single completion, never caller text."""
    def __init__(self, event, record):
        start = len(b'out.v1:')
        if not record.startswith(b'out.v1:') or len(record) < start + _HEADER.size:
            raise Hold('MISSING_COMPLETION')
        code, n, m = _HEADER.unpack_from(record, start)
        data = record[start + _HEADER.size:]
        if n + m != len(data) or max(n, m) > _LIMIT:
            raise Hold('INVALID_COMPLETION')
        out, err = data[:n], data[n:]
        self.event = event
        self.result = 'pass' if code == 0 and out == _EXPECTED and not err else 'fail'
        self.parts = {}
        outputs = {}
        for part, raw in [('stdout.bin', out), ('stderr.bin', err)]:
            outputs[part] = dict(size=len(raw), sha256=sha256(raw).hexdigest())
            if raw:
                self.parts[part] = raw
        # No decoding of process output. Empty streams are represented by
        # their exact zero size and digest; R1 forbids empty CAS attachments.
        self.parts['body'] = _json(dict(schema='fixed-result.v1', event=event,
            task=_GRANT[1], result=self.result, exit_code=code, outputs=outputs))
        self.roster = tuple(Part(k, 'source_text' if k == 'body' else 'original_file',
                                 len(v), sha256(v).hexdigest())
                            for k, v in sorted(self.parts.items()))

    def describe(self, grant, event):
        if grant != _GRANT or event != self.event:
            raise Hold('NOT_REGISTERED')
        return Receipt(grant, event, self.roster, designated=True, complete=True)

    def read(self, grant, event, part, byte_limit):
        self.describe(grant, event)
        data = self.parts[part]
        if len(data) != byte_limit:
            raise Hold('UNBOUND_SIZE')
        if part == 'body':
            return Delivery(grant, event, part, 'source_text', True, data.decode('ascii'))
        return Delivery(grant, event, part, 'original_file', True, data)


def _finish(journal, archive, *, publish):
    event, pin = _dispatch(journal, archive)
    rows = _journal(journal)
    if rows[0] != pin or len(rows) < 2:
        raise Hold('UNRESOLVED_DISPATCH_VERIFY_ONLY')
    source = _LocalDelivery(event, rows[1])
    adapter = DotReceiptAdapter(archive, source, _GRANT)
    if publish and len(rows) != 2:
        raise Hold('JOURNAL_CONFLICT')
    ack = adapter.on_event(event) if publish else adapter.reconcile(event)
    roster = [[p.part_id, p.kind, p.size, p.sha256] for p in source.roster]
    expected = dict(status='ack', readback='verified_local', tier='private',
                    scope='local_only', task_closed=False,
                    envelope_sha=sha256(_json([_GRANT, event, roster])).hexdigest(),
                    capture_ids=[sha256(_json([*_GRANT, event, p.part_id])).hexdigest()
                                 for p in source.roster])
    if type(ack) is not dict or ack != expected or ack['task_closed'] is not False:
        raise Hold('UNVERIFIED_ACK')
    confirmation = _json(dict(schema='producer-ack.v1', event=event, ack=ack))
    if publish:
        _append(journal, confirmation)
        if _journal(journal) != rows + [confirmation]:
            raise Hold('ACK_READBACK_MISMATCH')
    elif len(rows) == 3 and rows[2] != confirmation:
        raise Hold('ACK_READBACK_MISMATCH')
    recorded = publish or len(rows) == 3
    return dict(status='verified' if recorded else 'archived_ack_unrecorded',
                test_result=source.result, ack_persisted=recorded,
                verified_parts=len(source.roster), readback=ack['readback'],
                scope=ack['scope'], task_closed=False)


def start(root):
    """Once per host-authorized directory. Existence blocks re-execution."""
    root = Path(root)
    try:
        root.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError:
        raise Hold('ALREADY_RESERVED_VERIFY_ONLY') from None
    journal = Store.create(root / 'producer')
    archive = Store.create(root / 'archive')
    _, pin = _dispatch(journal, archive)
    _append(journal, pin)
    if _journal(journal) != [pin]:
        raise Hold('DISPATCH_READBACK_MISMATCH')
    completion = _completion(*_invoke())
    _append(journal, completion)
    return _finish(journal, archive, publish=True)


def reconcile(root):
    """Reconstruct only from the original journal and verify; never deliver."""
    root = Path(root)
    return _finish(Store(root / 'producer'), Store(root / 'archive'), publish=False)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('action', choices=('start', 'reconcile'))
    parser.add_argument('root')
    args = parser.parse_args()
    try:
        result = (start if args.action == 'start' else reconcile)(args.root)
    except (Hold, OSError, ValueError, TypeError, KeyError, sqlite3.Error, subprocess.SubprocessError):
        print('{"status":"hold","next":"verify_only","task_closed":false}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    if not result['ack_persisted']:
        return 2
    return 0 if result['test_result'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
