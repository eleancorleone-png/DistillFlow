"""One private SQLite inbox per authorized fixed local test; no platform hook.

Trusted host: register NEW_RUN, start worker NEW_RUN --wait-seconds 10,
then publish NEW_RUN. Only the hardcoded R1 known-answer subprocess runs.
The worker observes that exact slot only, reads a committed completion,
and automatically submits it for archive verification. On worker restart
an existing delivery intent forces read-only reconciliation. No retries,
new dispatch, external service, continuous daemon, or platform claims.

Keep inbox, producer journal and archive together under one stable private
local parent. Requires a trusted host and clock, no untrusted writers, no
rollback/replacement. Never recover an unknown outcome by creating a new
slot or deleting a reservation. The event ID is local to the dispatch.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time

import dot_fixed_producer as fixed
from storage import Hold, Store

_TTL = 900


def _stores(root, create=False):
    factory = Store.create if create else Store
    return tuple(factory(Path(root) / name) for name in ('inbox', 'producer', 'archive'))


def _registration(queue, dispatch, issued):
    return fixed._json(dict(schema='one-fixed-slot.v1', slot=fixed._identity(queue),
                            root=str(queue.root.parent.resolve(strict=True)),
                            dispatch=sha256(dispatch).hexdigest(), issued=issued, ttl=_TTL))


def _claim(registration):
    return fixed._json(dict(schema='one-launch.v1', registration=sha256(registration).hexdigest()))


def _packet(event, registration, payload):
    header = fixed._json(dict(schema='one-completion.v1', event=event, size=len(payload),
                              registration=sha256(registration).hexdigest(),
                              sha256=sha256(payload).hexdigest()))
    return header + b'\n' + payload


def _current(issued):
    if type(issued) is not int or not issued <= int(time.time()) < issued + _TTL:
        raise Hold('SLOT_NOT_CURRENT')


def register(root):
    try:
        Path(root).mkdir(mode=0o700, exist_ok=False)
    except FileExistsError:
        raise Hold('SLOT_ALREADY_RESERVED') from None
    queue, journal, archive = _stores(root, create=True)
    _, dispatch = fixed._dispatch(journal, archive)
    registration = _registration(queue, dispatch, int(time.time()))
    fixed._append(journal, dispatch)
    fixed._append(queue, registration)
    if fixed._journal(queue) != [registration] or fixed._journal(journal) != [dispatch]:
        raise Hold('REGISTRATION_READBACK_MISMATCH')
    return dict(status='registered', task_closed=False)


def _state(queue, journal, archive):
    event, dispatch = fixed._dispatch(journal, archive)
    entries = fixed._journal(queue)
    registration = entries[0]
    meta = json.loads(registration)
    if type(meta) is not dict or len(registration) > 8192:
        raise Hold('INVALID_SLOT')
    issued = meta.get('issued')
    _current(issued)
    if registration != _registration(queue, dispatch, issued):
        raise Hold('WRONG_SLOT_OR_TARGET')
    rows = fixed._journal(journal)
    if rows[0] != dispatch or (len(entries) > 1 and entries[1] != _claim(registration)):
        raise Hold('DISPATCH_OR_CLAIM_CONFLICT')
    payload = None
    if len(entries) == 3:
        _, sep, payload = entries[2].partition(b'\n')
        if not sep or entries[2] != _packet(event, registration, payload):
            raise Hold('PACKET_MISMATCH')
        fixed._LocalDelivery(event, payload)  # validate bounded binary frame before intent
    if len(rows) > 1 and rows[1] != payload:
        raise Hold('UNRESOLVED_OR_CHANGED_COMPLETION')
    return event, entries, rows, payload, issued


def publish(root):
    queue, journal, archive = _stores(root)
    event, entries, _, payload, issued = _state(queue, journal, archive)
    if payload is not None:
        return dict(status='already_published', task_closed=False)
    if len(entries) != 1:
        raise Hold('LAUNCH_UNKNOWN_NO_RETRY')
    claim = _claim(entries[0])
    # Identical atomic CAS insert elects at most one launch owner.
    fixed._append(queue, claim)
    if fixed._journal(queue) != entries + [claim]:
        raise Hold('LAUNCH_READBACK_MISMATCH')
    _current(issued)
    payload = fixed._completion(*fixed._invoke())
    packet = _packet(event, entries[0], payload)
    fixed._append(queue, packet)
    if fixed._journal(queue) != entries + [claim, packet]:
        raise Hold('PUBLISH_READBACK_MISMATCH')
    return dict(status='published', task_closed=False)


def worker(root, wait_seconds=0):
    if type(wait_seconds) is not int or not 0 <= wait_seconds <= 60:
        raise Hold('INVALID_WAIT')
    queue, journal, archive = _stores(root)
    deadline = time.monotonic() + wait_seconds
    while True:
        _, entries, rows, payload, issued = _state(queue, journal, archive)
        if payload is not None:
            break
        left = deadline - time.monotonic()
        if left <= 0:
            return dict(status='waiting' if len(entries) == 1 else 'launch_unresolved',
                        task_closed=False)
        time.sleep(min(0.1, left))
    # Commit intent before any AEM write. On a crash, the same exact bytes
    # can be verified but never dispatched again, even if the DB appears empty.
    fresh = len(rows) == 1
    if fresh:
        fixed._append(journal, payload)
        if fixed._journal(journal) != rows + [payload]:
            raise Hold('INTENT_READBACK_MISMATCH')
    _current(issued)
    result = fixed._finish(journal, archive, publish=fresh)
    return dict(result, action='intake' if fresh else 'read_only_reconciliation')


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    commands = parser.add_subparsers(dest='action', required=True)
    for name in ('register', 'publish', 'worker'):
        sub = commands.add_parser(name, allow_abbrev=False)
        sub.add_argument('root')
        if name == 'worker':
            sub.add_argument('--wait-seconds', type=int, default=0)
    args = parser.parse_args()
    try:
        if args.action == 'worker':
            result = worker(args.root, args.wait_seconds)
        else:
            result = (register if args.action == 'register' else publish)(args.root)
    except (Hold, OSError, TypeError, ValueError, sqlite3.Error, subprocess.SubprocessError,
            RecursionError, KeyError):
        print('{"status":"hold","task_closed":false}', file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    if result['status'] in ('registered', 'already_published', 'published'):
        return 0
    if result['status'] != 'verified':
        return 2
    return 0 if result['test_result'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
