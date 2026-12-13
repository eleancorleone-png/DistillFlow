"""Bounded CAR-to-AEM relay development proof. No live connector or listener.

An allowlisted producer must authenticate *origin*, immutable IDs, completeness
and exact bytes out of band. Never take a grant or authentication flag from
receipt JSON. The synthetic wire format is not a claim about any Chat API.
relay() returns a local ACK candidate only. deliver_one() requires a trusted,
durable source: pull(grant) -> (envelope, bytes, authenticated); read_ack(grant,
event_id) -> authoritative dict or None (definitely absent); read_original(grant,
event_id) -> exact authorized original; ack_once(grant,
ack) must atomically bind the exact pending event and reject conflicts. Unknown
ACK state is HOLD; no automatic retry, task closure or source deletion.
"""
from hashlib import sha256
import json
import re
import sqlite3

import receipt_capture as rc
from storage import Hold

KINDS = ('source_text', 'native_result_text')


def capability():
    return dict(schema='aem.car.capability.v1', mode='synthetic_relay_only',
                wire='car.synthetic.receipt.v1', private_only=True,
                local_readback=True, source_ack='fixture_only',
                live_car_transport='unverified', ordinary_chat_api='not_assumed',
                listener=False, auto_retry=False, task_closed=False)


def _grant(grant):
    if (type(grant) is not tuple or len(grant) != 4 or
            any(type(x) is not str or not rc.ID.fullmatch(x) for x in grant) or
            grant[2] not in rc.SOURCES or not grant[3].startswith('car:') or
            not rc.ID.fullmatch(grant[3][4:])):
        raise Hold('INVALID_CAR_GRANT')


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Hold('DUPLICATE_RECEIPT_KEY')
    return obj


def _validate(envelope, payload, grant, authenticated):
    _grant(grant)
    if authenticated is not True:
        raise Hold('UNAUTHENTICATED_ORIGIN')
    if type(envelope) is not dict or set(envelope) != rc.FIELDS | {'complete', 'sha256'}:
        raise Hold('BAD_ENVELOPE')
    meta = {k: envelope[k] for k in rc.FIELDS}
    key = rc._binding(meta, grant)
    if meta['part_id'] != 'receipt' or meta['kind'] not in KINDS:
        raise Hold('NOT_CAR_RECEIPT_TEXT')
    if envelope['complete'] is not True:
        raise Hold('INCOMPLETE_SOURCE')
    if type(payload) is not bytes or not 0 < len(payload) <= 65536:
        raise Hold('BAD_CAR_BYTES')
    digest = sha256(payload).hexdigest()
    if type(envelope['sha256']) is not str or envelope['sha256'] != digest:
        raise Hold('SOURCE_DIGEST_MISMATCH')
    try:
        obj = json.loads(payload.decode('utf-8'), object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise Hold('BAD_RECEIPT_JSON') from exc
    if (type(obj) is not dict or set(obj) != {'schema', 'task_id', 'receipt_id', 'result'}
            or obj['schema'] != 'car.synthetic.receipt.v1' or obj['task_id'] != meta['task']
            or obj['receipt_id'] != meta['event_id'] or obj['result'] not in ('pass', 'fail')):
        raise Hold('BAD_RECEIPT_BINDING')
    return meta, key, digest


def _local(store, checked, payload, grant, verify_only):
    meta, key, digest = checked
    inserted = False
    try:
        with store._db() as db:
            ids = db.execute('SELECT id FROM identity LIMIT 2').fetchall()
        if len(ids) != 1 or not re.fullmatch('[0-9a-f]{32}', ids[0][0]):
            raise Hold('BAD_STORE_ID')
        if not verify_only:
            result = rc.capture(store, meta, payload, trusted_grant=grant,
                                complete=True, expected_sha256=digest)
            inserted = result['inserted']
        manifest, raw = rc.readback(store, meta, trusted_grant=grant)
        expected = dict(meta, schema='aem.receipt_capture.v1', sha256=digest,
                        size=len(payload), tier='private', source_binding='adapter_asserted',
                        historical_identity='not_asserted', task_closed=False)
        if raw != payload or rc._json(manifest) != rc._json(expected):
            raise Hold('CAR_READBACK_MISMATCH')
    except (OSError, sqlite3.Error, ValueError, KeyError, TypeError, RecursionError) as exc:
        raise Hold('CAR_STORE_UNKNOWN_VERIFY_ONLY') from exc
    return dict(schema='aem.car.ack.v1', capture_id=key, event_id=meta['event_id'],
                store_id=ids[0][0], sha256=digest, readback='verified_local',
                scope='private_local', task_closed=False), inserted


def relay(store, envelope, payload, *, trusted_grant, authenticated):
    """Validate and archive one trusted delivery. This alone does NOT ACK CAR."""
    checked = _validate(envelope, payload, trusted_grant, authenticated)
    ack, inserted = _local(store, checked, payload, trusted_grant, False)
    return dict(ack, inserted=inserted, source_ack='not_sent')


def _call(source, method, *args):
    try:
        return getattr(source, method)(*args)
    except Exception as exc:
        raise Hold('CAR_SOURCE_UNAVAILABLE' if method == 'pull'
                   else 'CAR_ACK_UNKNOWN_VERIFY_ONLY') from exc


def _matches(ack, expected):
    return (type(ack) is dict and set(ack) == set(expected) and
            all(type(ack[k]) is type(v) and ack[k] == v for k, v in expected.items()))


def deliver_one(store, source, *, trusted_grant):
    """Process one initial delivery or explicit readback-safe exact redelivery.

    An ambiguous send is reconciled with reconcile_source_ack, never next pull.
    """
    _grant(trusted_grant)
    # Registered local outboxes must authorize the actual DB before releasing
    # any bytes. Legacy synthetic fixtures implement no destination hook.
    if hasattr(source, 'qualify_destination'):
        try:
            approved = source.qualify_destination(store, trusted_grant)
        except Exception as exc:
            raise Hold('CAR_DESTINATION_UNVERIFIED') from exc
        if approved is not True:
            raise Hold('CAR_DESTINATION_UNVERIFIED')
    packet = _call(source, 'pull', trusted_grant)
    if type(packet) is not tuple or len(packet) != 3:
        raise Hold('BAD_CAR_DELIVERY')
    envelope, payload, authenticated = packet
    checked = _validate(envelope, payload, trusted_grant, authenticated)
    event = checked[0]['event_id']
    prior = _call(source, 'read_ack', trusted_grant, event)
    ack, inserted = _local(store, checked, payload, trusted_grant, prior is not None)
    if prior is None:
        _call(source, 'ack_once', trusted_grant, ack.copy())
        prior = _call(source, 'read_ack', trusted_grant, event)
    if not _matches(prior, ack):
        raise Hold('CAR_ACK_UNVERIFIED_OR_CONFLICT')
    return dict(ack, inserted=inserted, source_ack='verified_source_readback')


def reconcile_source_ack(store, source, *, trusted_grant, event_id, expected_sha256):
    """Exact-event read-only reconciliation after an ambiguous ACK outcome."""
    _grant(trusted_grant)
    if (type(event_id) is not str or not rc.ID.fullmatch(event_id)
            or type(expected_sha256) is not str
            or not re.fullmatch('[a-f0-9]{64}', expected_sha256)):
        raise Hold('EXACT_CAR_RECOVERY_PIN_REQUIRED')
    packet = _call(source, 'read_original', trusted_grant, event_id)
    if type(packet) is not tuple or len(packet) != 3:
        raise Hold('BAD_CAR_DELIVERY')
    envelope, payload, authenticated = packet
    checked = _validate(envelope, payload, trusted_grant, authenticated)
    if checked[0]['event_id'] != event_id or checked[2] != expected_sha256:
        raise Hold('CAR_RECOVERY_PIN_MISMATCH')
    prior = _call(source, 'read_ack', trusted_grant, event_id)
    if prior is None:
        raise Hold('CAR_ACK_NOT_FOUND_VERIFY_ONLY')
    ack, inserted = _local(store, checked, payload, trusted_grant, True)
    if not _matches(prior, ack):
        raise Hold('CAR_ACK_UNVERIFIED_OR_CONFLICT')
    return dict(ack, inserted=inserted, source_ack='verified_source_readback')


if __name__ == '__main__':
    print(json.dumps(capability(), sort_keys=True))
