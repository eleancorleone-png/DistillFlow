"""Synthetic source only. No CAR site, network, production task or Chat API."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import car_receipt_adapter as car
import receipt_capture as rc
from storage import Hold, Store


GRANT = ('CAR', 'T-1', 'chat', 'car:fixture')
META = dict(project='CAR', task='T-1', source='chat', stream_id='car:fixture',
            event_id='R-1', part_id='receipt', kind='native_result_text')
RAW = (b' { "schema":"car.synthetic.receipt.v1", "task_id":"T-1",\r\n'
       b'   "receipt_id":"R-1", "result":"fail" }\r\n')


def packet(raw=RAW, **changes):
    env = dict(META, complete=True, sha256=sha256(raw).hexdigest())
    env.update(changes)
    return env, raw, True


_NO_OVERRIDE = object()


class Fixture:
    """Private single-event CAR outbox, authoritative ACK read or exception."""
    def __init__(self, path):
        self.path, self.calls = path, 0
        self.delivery = _NO_OVERRIDE
        with closing(sqlite3.connect(path)) as db:
            db.execute('CREATE TABLE IF NOT EXISTS outbox('
                       'event TEXT PRIMARY KEY, body BLOB, ack TEXT)')
            db.execute('INSERT OR IGNORE INTO outbox VALUES (?,?,NULL)', ('R-1', RAW))
            db.commit()

    def pull(self, grant):
        if grant != GRANT:
            raise ValueError
        return self.delivery if self.delivery is not _NO_OVERRIDE else self.read_original(grant, 'R-1')

    def read_original(self, grant, event):
        if (grant, event) != (GRANT, 'R-1'):
            raise ValueError
        with closing(sqlite3.connect(self.path)) as db:
            body, = db.execute('SELECT body FROM outbox WHERE event=?', (event,)).fetchone()
        return packet(body)

    def read_ack(self, grant, event):
        if (grant, event) != (GRANT, 'R-1'):
            raise ValueError
        with closing(sqlite3.connect(self.path)) as db:
            value, = db.execute('SELECT ack FROM outbox WHERE event=?', (event,)).fetchone()
            return None if value is None else json.loads(value)

    def ack_once(self, grant, ack):
        self.calls += 1
        event = ack['event_id']
        if (grant != GRANT or event != 'R-1' or ack['sha256'] != sha256(RAW).hexdigest()
                or ack['capture_id'] != rc._binding(META, GRANT)):
            raise ValueError
        data = json.dumps(ack, sort_keys=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('PRAGMA synchronous=FULL')
            db.execute('BEGIN IMMEDIATE')
            body, prior = db.execute('SELECT body,ack FROM outbox WHERE event=?',
                                     (event,)).fetchone()
            if body != RAW or prior not in (None, data):
                raise ValueError
            if prior is None:
                db.execute('UPDATE outbox SET ack=? WHERE event=?', (data, event))
            db.commit()


class TestCAR(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store.create(self.root / 'aem')
        self.src = Fixture(self.root / 'fixture.db')

    def send(self, grant=GRANT):
        return car.deliver_one(self.store, self.src, trusted_grant=grant)

    def test_exact_ack_reconciliation_never_pulls_or_writes(self):
        expected = self.send()
        with patch.object(self.src, 'pull', side_effect=AssertionError('wrong event')), \
                patch.object(self.src, 'ack_once', side_effect=AssertionError('unexpected write')):
            result = car.reconcile_source_ack(self.store, self.src, trusted_grant=GRANT,
                                              event_id='R-1', expected_sha256=sha256(RAW).hexdigest())
            self.assertEqual(result, dict(expected, inserted=False))
            with self.assertRaisesRegex(Hold, 'CAR_RECOVERY_PIN_MISMATCH'):
                car.reconcile_source_ack(self.store, self.src, trusted_grant=GRANT,
                                         event_id='R-1', expected_sha256='0'*64)

    def test_capability(self):
        cap = json.loads(json.dumps(car.capability()))
        self.assertEqual(cap['ordinary_chat_api'], 'not_assumed')
        self.assertEqual(cap['source_ack'], 'fixture_only')
        self.assertFalse(cap['listener'] or cap['auto_retry'] or cap['task_closed'])

    def test_relay_only_and_failure_archived_not_passed(self):
        env, raw, auth = packet()
        r = car.relay(self.store, env, raw, trusted_grant=GRANT, authenticated=auth)
        self.assertEqual(r['source_ack'], 'not_sent')
        self.assertFalse(r['task_closed'])
        self.assertIsNone(self.src.read_ack(GRANT, 'R-1'))
        self.assertFalse(self.send()['inserted'])
        manifest, copy = rc.readback(self.store, META, trusted_grant=GRANT)
        self.assertEqual((copy, manifest['tier'], manifest['source']), (RAW, 'private', 'chat'))
        with self.assertRaises(Hold):
            self.store.public_bytes(r['sha256'], len(raw))

    def test_restart_redelivery_read_only(self):
        first = self.send()
        self.assertTrue(first['inserted'])
        self.assertEqual(first['source_ack'], 'verified_source_readback')
        self.src = Fixture(self.src.path)
        self.store = Store(self.store.root)
        with patch.object(rc, 'capture', side_effect=AssertionError):
            second = self.send()
        self.assertEqual(second, dict(first, inserted=False))
        self.assertEqual((self.src.calls, self.store.checkpoint()['generation']), (0, 1))

    def test_malformed_or_untrusted_no_effects(self):
        env, raw, _ = packet()
        for bad in [None, (env, raw, 1), (env, raw, False), (env, bytearray(raw), True),
                    packet(b''), packet(b'\xff'), packet(b' ' * 65537), packet(b'[]'),
                    packet(raw.replace(b'"fail"', b'"pass","result":"pass"')),
                    packet(raw.replace(b'T-1', b'T-2')), packet(raw.replace(b'R-1', b'R-2')),
                    packet(raw.replace(b'fail', b'maybe')), packet(complete=1),
                    packet(source='dot'), packet(project='other'), packet(task='T-2'),
                    packet(stream_id='car:else'), packet(sha256='f' * 64),
                    packet(authenticated=True), packet(kind='original_file'),
                    packet(part_id='comment'), packet(event_id='../../x')]:
            with self.subTest(case=str(bad)[:200]), self.assertRaises(Hold):
                self.src.delivery = bad
                self.send()
        self.assertEqual((self.src.calls, self.store.checkpoint()['generation']), (0, 0))

    def test_grant_rejected_before_pull(self):
        with patch.object(self.src, 'pull') as pull:
            for grant in (None, list(GRANT), GRANT[:3], GRANT[:3] + ('car:',),
                          GRANT[:3] + ('other',), ('CAR', 'T-1', 'car', 'car:id')):
                with self.assertRaises(Hold):
                    self.send(grant)
            pull.assert_not_called()

    def test_readback_failure_no_ack_then_explicit_delivery(self):
        with patch.object(rc, 'readback', side_effect=Hold('INJECTED')):
            with self.assertRaises(Hold):
                self.send()
        self.assertEqual(self.src.calls, 0)
        self.assertIsNone(self.src.read_ack(GRANT, 'R-1'))
        self.assertFalse(self.send()['inserted'])
        self.assertEqual(self.src.calls, 1)

    def test_conflict_before_and_after_ack(self):
        env, raw, _ = packet()
        car.relay(self.store, env, raw, trusted_grant=GRANT, authenticated=True)
        for calls in (0, 1):
            for changed in (packet(RAW + b' '), packet(kind='source_text')):
                self.src.delivery = changed
                with self.assertRaises(Hold):
                    self.send()
                self.assertEqual(self.src.calls, calls)
            self.src.delivery = packet()
            self.send()
        self.assertEqual(self.store.checkpoint()['generation'], 1)

    def test_unknown_prior_ack_no_write(self):
        with patch.object(self.src, 'read_ack', side_effect=TimeoutError):
            with self.assertRaisesRegex(Hold, 'ACK_UNKNOWN'):
                self.send()
        self.assertEqual((self.src.calls, self.store.checkpoint()['generation']), (0, 0))

    def test_unknown_ack_after_commit_read_only_reconcile(self):
        ack_once = self.src.ack_once
        def lost(*args):
            ack_once(*args)
            raise TimeoutError
        with patch.object(self.src, 'ack_once', side_effect=lost):
            with self.assertRaisesRegex(Hold, 'ACK_UNKNOWN'):
                self.send()
        self.assertEqual(self.src.calls, 1)
        result = car.reconcile_source_ack(self.store, self.src, trusted_grant=GRANT,
                                          event_id='R-1', expected_sha256=sha256(RAW).hexdigest())
        self.assertFalse(result['inserted'])
        self.assertEqual(self.src.calls, 1)

    def test_non_persisted_ack_holds(self):
        with patch.object(self.src, 'ack_once', return_value=None) as ack:
            with self.assertRaisesRegex(Hold, 'UNVERIFIED'):
                self.send()
            ack.assert_called_once()

    def test_prior_ack_not_permission_to_restore(self):
        self.send()
        self.store = Store.create(self.root / 'other')
        with self.assertRaises(Hold):
            self.send()
        self.assertEqual((self.src.calls, self.store.checkpoint()['generation']), (1, 0))

    def test_wrong_ack_rejected_even_bool_int_alias(self):
        self.send()
        prior = self.src.read_ack(GRANT, 'R-1')
        for corrupt in (dict(prior, task_closed=0), dict(prior, store_id='a'),
                        dict(prior, sha256='x'), {}, False):
            with patch.object(self.src, 'read_ack', return_value=corrupt):
                with self.assertRaises(Hold):
                    self.send()
        self.assertEqual(self.src.calls, 1)


if __name__ == '__main__':
    unittest.main()
