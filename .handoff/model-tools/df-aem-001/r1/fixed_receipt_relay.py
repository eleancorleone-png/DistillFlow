"""One explicitly pinned coordinator relay. NOT a native listener or platform ACK.

Trusted host: reserve a fresh private path and one task/name/byte pin. Forward
only its one visible completed text in the exact list_agents entry shape via
stdin. Never forward the agent list, unrelated messages or attachment bytes.
This verifies the coordinator's text against that pin, not who supplied it.
A local registration ID is NOT a platform event ID. A name may be reused;
the coordinator must dispatch only one turn and not reuse this registration.
Do not attest native provenance, non-truncation upstream, or attachments.

The path and producer+archive Stores require the R1 trusted local parent,
no untrusted writers, clock rollback, store replacement or in-place restore.
A registration is single-use: after uncertain delivery reconcile only, never
delete, re-register or auto-retry. Keep the producer journal with the archive.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
import sys
import time

from dot_fixed_producer import _append, _identity, _journal, _json
from dot_receipt_adapter import Delivery, DotReceiptAdapter, Part, Receipt
from receipt_capture import ID
from storage import Hold, Store

_LIMIT = 65536
_WIRE = 6 * _LIMIT + 1024
_AGENT = re.compile(r'/root(?:/[a-z0-9_]{1,64}){0,4}')
_MODE = 'coordinator_relay_visible_completed_text_v1'


def _unique(items):
    obj = dict(items)
    if len(items) != len(obj):
        raise Hold('DUPLICATE_KEYS')
    return obj


def _load(data):
    try:
        return json.loads(data.decode('utf-8', 'strict'), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise Hold('INVALID_RECEIPT_JSON') from None


def _validate(project, task, agent, size, digest, ttl):
    if (not all(type(x) is str and ID.fullmatch(x) for x in (project, task))
            or type(agent) is not str or not _AGENT.fullmatch(agent)
            or type(size) is not int or not 1 <= size <= _LIMIT
            or type(digest) is not str or not re.fullmatch('[a-f0-9]{64}', digest)
            or type(ttl) is not int or not 1 <= ttl <= 3600):
        raise Hold('INVALID_REGISTRATION')


def _pin(journal, archive, project, task, agent, size, digest, ttl, issued):
    _validate(project, task, agent, size, digest, ttl)
    if type(issued) is not int or issued < 0:
        raise Hold('INVALID_REGISTRATION')
    return dict(mode=_MODE, project=project, task=task, agent=agent, size=size,
                digest=digest, ttl=ttl, issued=issued, event='relay-' + _identity(journal),
                dest=str(archive.root.resolve(strict=True)), store=_identity(archive))


def _live(pin):
    if not pin['issued'] <= int(time.time()) < pin['issued'] + pin['ttl']:
        raise Hold('REGISTRATION_NOT_CURRENT')


def _summary(status, ack_persisted=False):
    return dict(status=status, mode=_MODE, scope='private_local_only',
                ack_persisted=ack_persisted, native_event_id='unavailable',
                native_subscription=False, upstream_authenticity='unverified',
                task_closed=False)


def register(root, project, task, agent, size, digest, ttl=900):
    _validate(project, task, agent, size, digest, ttl)
    root = Path(root)
    try:
        root.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError:
        raise Hold('REGISTRATION_ALREADY_RESERVED') from None
    journal = Store.create(root / 'producer')
    archive = Store.create(root / 'archive')
    pin = _pin(journal, archive, project, task, agent, size, digest, ttl, int(time.time()))
    record = _json(pin)
    _append(journal, record)
    if _journal(journal) != [record]:
        raise Hold('REGISTRATION_READBACK_MISMATCH')
    return _summary('registered')


def _entry(wire, pin):
    if type(wire) is not bytes or not 0 < len(wire) <= _WIRE:
        raise Hold('INVALID_ENVELOPE_SIZE')
    item = _load(wire)
    if (type(item) is not dict or set(item) != {'agent_name', 'agent_status'}
            or item['agent_name'] != pin['agent'] or type(item['agent_status']) is not dict
            or set(item['agent_status']) != {'completed'}):
        raise Hold('NOT_REGISTERED_COMPLETION')
    text = item['agent_status']['completed']
    if type(text) is not str or not 0 < len(text) <= pin['size']:
        raise Hold('INVALID_COMPLETED_TEXT')
    try:
        raw = text.encode('utf-8', 'strict')
    except UnicodeError:
        raise Hold('INVALID_COMPLETED_TEXT') from None
    if len(raw) != pin['size'] or sha256(raw).hexdigest() != pin['digest']:
        raise Hold('VISIBLE_TEXT_PIN_MISMATCH')
    return text


class _Visible:
    def __init__(self, pin, text):
        self.pin, self.text = pin, text
        source = 'dot' if pin['agent'] == '/root' else 'subagent'
        stream = 'coord-visible-' + sha256(pin['agent'].encode()).hexdigest()
        self.grant = (pin['project'], pin['task'], source, stream)
        kind = 'source_text' if source == 'dot' else 'native_result_text'
        self.part = Part('body', kind, pin['size'], pin['digest'])

    def describe(self, grant, event):
        _live(self.pin)
        if grant != self.grant or event != self.pin['event']:
            raise Hold('NOT_REGISTERED')
        # "complete" refers strictly to this pre-pinned visible string.
        return Receipt(grant, event, (self.part,), designated=True, complete=True)

    def read(self, grant, event, part, limit):
        self.describe(grant, event)
        if part != 'body' or limit != self.part.size:
            raise Hold('INVALID_RECEIPT_PART')
        return Delivery(grant, event, 'body', self.part.kind, True, self.text)


def _check_ack(ack, source, event):
    p, g = source.part, source.grant
    roster = [['body', p.kind, p.size, p.sha256]]
    expected = dict(status='ack', readback='verified_local', tier='private',
                    scope='local_only', task_closed=False,
                    envelope_sha=sha256(_json([g, event, roster])).hexdigest(),
                    capture_ids=[sha256(_json([*g, event, 'body'])).hexdigest()])
    if type(ack) is not dict or ack != expected or ack['task_closed'] is not False:
        raise Hold('INVALID_ARCHIVE_ACK')


def relay(root, stream, *, verify_only=False):
    if type(verify_only) is not bool:
        raise Hold('INVALID_OPERATION')
    root = Path(root)
    journal = Store(root / 'producer')
    archive = Store(root / 'archive')
    rows = _journal(journal)
    r = _load(rows[0])
    if type(r) is not dict:
        raise Hold('INVALID_REGISTRATION')
    pin = _pin(journal, archive, *(r.get(k) for k in (
        'project', 'task', 'agent', 'size', 'digest', 'ttl', 'issued')))
    if _json(pin) != rows[0]:
        raise Hold('REGISTRATION_OR_TARGET_MISMATCH')
    _live(pin)
    event = pin['event']
    intent = _json(dict(mode=_MODE, state='attempted', registration=sha256(rows[0]).hexdigest()))
    if len(rows) > 1 and rows[1] != intent:
        raise Hold('INVALID_ATTEMPT')
    if verify_only and len(rows) == 1:
        raise Hold('NOT_ATTEMPTED')
    source = _Visible(pin, _entry(stream.read(_WIRE + 1), pin))
    adapter = DotReceiptAdapter(archive, source, source.grant)
    _live(pin)
    fresh = len(rows) == 1
    if fresh:
        # One intent object keyed by the registration; journal.put is atomic.
        # A concurrent loser cannot publish. Any uncertain outcome thereafter
        # permanently restricts this registration to readback only.
        _append(journal, intent)
        if _journal(journal) != rows + [intent]:
            raise Hold('ATTEMPT_READBACK_MISMATCH')
        ack = adapter.on_event(event)
    else:
        ack = adapter.reconcile(event)
    _check_ack(ack, source, event)
    _live(pin)
    confirmation = _json(dict(mode=_MODE, event=event, ack=ack))
    if fresh:
        _append(journal, confirmation)
        if _journal(journal) != rows + [intent, confirmation]:
            raise Hold('ACK_READBACK_MISMATCH')
    elif len(rows) == 2:
        return _summary('archived_ack_unrecorded')
    elif rows[2] != confirmation:
        raise Hold('ACK_READBACK_MISMATCH')
    return _summary('verified_local', True)


def main():
    parser = argparse.ArgumentParser(allow_abbrev=False)
    actions = parser.add_subparsers(dest='action', required=True)
    reg = actions.add_parser('register', allow_abbrev=False)
    reg.add_argument('root')
    for arg in ('project', 'task', 'agent', 'sha256'):
        reg.add_argument('--' + arg, required=True)
    reg.add_argument('--size', type=int, required=True)
    reg.add_argument('--ttl-seconds', type=int, default=900)
    for action in ('deliver', 'reconcile'):
        actions.add_parser(action, allow_abbrev=False).add_argument('root')
    args = parser.parse_args()
    try:
        if args.action == 'register':
            result = register(args.root, args.project, args.task, args.agent,
                              args.size, args.sha256, args.ttl_seconds)
        else:
            result = relay(args.root, sys.stdin.buffer, verify_only=args.action == 'reconcile')
    except (Hold, OSError, sqlite3.Error, ValueError, TypeError, KeyError, RecursionError):
        print(json.dumps(_summary('hold')), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0 if result['status'] in ('registered', 'verified_local') else 2


if __name__ == '__main__':
    raise SystemExit(main())
