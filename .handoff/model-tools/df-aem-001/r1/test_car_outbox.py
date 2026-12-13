"""Offline task-scoped SQLite integration tests, no production credentials."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import car_outbox as out
import car_receipt_adapter as car
import receipt_capture as rc
from storage import Store, Hold


G = ('CAR', 'task-1', 'chat', 'car:transport')
E = 'receipt-1'
RAW = (b'  {\r\n "task_id":"task-1", "schema":"car.synthetic.receipt.v1",'
       b' "result":"fail", "receipt_id":"receipt-1" }\r\n')
SHA = sha256(RAW).hexdigest()


class OutboxTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store.create(self.root / 'aem')
        self.path = self.root / 'server-task'
        self.box, self.keys = self.register(self.path)

    def register(self, path, grant=G):
        return out.Outbox.register(path, grant=grant, event_id=E,
                                   kind='native_result_text', store=self.store)

    def submit(self, raw=RAW):
        return self.box.submit(self.keys['submit'], raw, complete=True)

    def source(self):
        return self.box.consumer(self.keys['original'], self.keys['ack_read'],
                                 self.keys['ack_write'])

    def reader(self):
        return self.box.reader(self.keys['original'], self.keys['ack_read'])

    def deliver(self):
        return car.deliver_one(self.store, self.source(), trusted_grant=G)

    def reconcile(self):
        return car.reconcile_source_ack(self.store, self.reader(), trusted_grant=G,
                                        event_id=E, expected_sha256=SHA)

    def test_capability_and_registration(self):
        cap = out.capability()
        self.assertEqual(cap['live_car_site'], 'not_connected')
        self.assertFalse(cap['auto_retry'] or cap['public_export'] or cap['task_closed'])
        self.assertEqual(len(set(self.keys.values())), 4)
        db = (self.path / 'outbox.sqlite').read_bytes()
        for key in self.keys.values():
            self.assertNotIn(key, db)
            self.assertNotIn(repr(key), repr(self.keys))
        with self.assertRaises(Hold):
            self.register(self.path)
        with self.assertRaises(Hold):
            self.register(self.root / 'bad', G[:3] + ('other',))

    def test_exact_submit_and_replay(self):
        first = self.submit()
        self.assertEqual(first, dict(event_id=E, sha256=SHA, inserted=True, task_closed=False))
        self.assertEqual(self.submit(), dict(first, inserted=False))
        for changed in (RAW + b' ', RAW.replace(b'fail', b'pass')):
            with self.assertRaisesRegex(Hold, 'SEAL_CONFLICT'):
                self.submit(changed)
        env, raw, authenticated = self.reader().read_original(G, E)
        self.assertIs(authenticated, True)
        self.assertEqual((env['source'], env['event_id'], raw), ('chat', E, RAW))
        self.assertIsNone(self.reader().read_ack(G, E))

    def test_no_auto_registration_or_source_absence_claim(self):
        for box in (out.Outbox(self.root / 'missing', store=self.store), self.box):
            with self.assertRaises(Hold):
                box.read_ack(self.keys['ack_read'], G, E)
            with self.assertRaises(Hold):
                box.read_original(self.keys['original'], G, E)
        self.assertFalse((self.root / 'missing').exists())

    def test_malformed_or_incomplete_no_seal(self):
        for bad in (b'', bytearray(RAW), b'\xff', RAW + b' ' * 65536, b'[]',
                    RAW.replace(b'task-1', b'task-2'), RAW.replace(b'receipt-1', b'other'),
                    RAW.replace(b'"fail"', b'"pass","result":"fail"'),
                    RAW.replace(b'"fail"', b'"fail","grant":true')):
            with self.assertRaises(Hold):
                self.submit(bad)
        for incomplete in (1, False, None):
            with self.assertRaises(Hold):
                self.box.submit(self.keys['submit'], RAW, complete=incomplete)
        self.assertTrue(self.submit()['inserted'])

    def test_disjoint_roles_and_task_pins(self):
        self.submit()
        other, otherkeys = self.register(self.root / 'other', ('CAR', 'task-2', *G[2:]))
        for method, args in (
                ('submit', lambda k: self.box.submit(k, RAW, complete=True)),
                ('original', lambda k: self.box.read_original(k, G, E)),
                ('ack_read', lambda k: self.box.read_ack(k, G, E)),
                ('ack_write', lambda k: self.box.ack_once(k, G, dict(event_id=E)))):
            for key in [v for k, v in self.keys.items() if k != method] + [
                    otherkeys[method], None, b'', 'producer']:
                with self.assertRaisesRegex(Hold, 'ROLE_DENIED'):
                    args(key)
        with self.assertRaisesRegex(Hold, 'ROLE_DENIED'):
            other.submit(self.keys['submit'], RAW, complete=True)
        for g, e in ((G, 'other'), (('X', *G[1:]), E), (('CAR', 'task-2', *G[2:]), E),
                     (('CAR', 'task-1', 'dot', G[3]), E), (G[:3]+('car:other',), E)):
            for read in (self.reader().read_original, self.reader().read_ack):
                with self.assertRaises(Hold):
                    read(g, e)

    def test_wrong_consumer_key_denied_before_capture(self):
        self.submit()
        for index in range(3):
            keys = [self.keys[k] for k in ('original', 'ack_read', 'ack_write')]
            keys[index] = self.keys['submit']
            with self.assertRaises(Hold):
                car.deliver_one(self.store, self.box.consumer(*keys), trusted_grant=G)
        self.assertEqual(self.store.checkpoint()['generation'], 0)

    def test_no_ack_without_pinned_destination_readback(self):
        self.submit()
        env, raw, auth = self.source().pull(G)
        ack, _ = self.make_claim(env, raw, auth)
        with self.assertRaises(Hold):
            self.source().ack_once(G, ack)
        self.assertIsNone(self.reader().read_ack(G, E))
        self.deliver()
        for changed in (dict(ack, task_closed=0), dict(ack, sha256='0' * 64),
                        dict(ack, store_id='0' * 32), dict(ack, event_id='other'),
                        dict(ack, extra=True)):
            with self.assertRaises(Hold):
                self.source().ack_once(G, changed)
        self.source().ack_once(G, ack)
        self.assertEqual(self.reader().read_ack(G, E), ack)

    def make_claim(self, env, raw, auth):
        _, capture_id, digest = car._validate(env, raw, G, auth)
        return dict(schema='aem.car.ack.v1', capture_id=capture_id, event_id=E,
                    store_id=self.store.checkpoint()['store'], sha256=digest,
                    readback='verified_local', scope='private_local', task_closed=False), raw

    def test_restart_across_python_process(self):
        self.submit()
        first = self.deliver()
        self.assertEqual(first['source_ack'], 'verified_source_readback')
        self.assertFalse(first['task_closed'])
        self.assertTrue(first['inserted'])
        # Simulate independent server custody by passing ephemeral keys via stdin,
        # never printing keys, placing them in argv, or storing them beside the DB.
        code = """
import json,sys
from storage import Store
from car_outbox import Outbox
from car_receipt_adapter import reconcile_source_ack
p=json.load(sys.stdin)
store=Store(p['store'])
reader=Outbox(p['root'],store=store).reader(*(bytes.fromhex(k) for k in p['keys']))
r=reconcile_source_ack(store,reader,trusted_grant=tuple(p['grant']),
                       event_id=p['event'],expected_sha256=p['digest'])
print(json.dumps(r))
"""
        params = dict(store=str(self.store.root), root=str(self.path), grant=G,
                      event=E, digest=SHA, keys=[self.keys[k].hex() for k in ('original','ack_read')])
        result = subprocess.run([sys.executable, '-B', '-c', code], input=json.dumps(params),
                                cwd=Path(out.__file__).parent, text=True, capture_output=True,
                                check=True, timeout=10)
        self.assertEqual(json.loads(result.stdout), dict(first, inserted=False))
        self.assertFalse(self.deliver()['inserted'])
        self.assertEqual(self.store.checkpoint()['generation'], 1)
        self.assertEqual(self.store.read_bytes(SHA, len(RAW)), RAW)

    def test_lost_commit_response_exact_recovery_only(self):
        self.submit()
        source = self.source()
        original = source.ack_once
        def lost(*args):
            original(*args)
            raise TimeoutError
        with patch.object(source, 'ack_once', side_effect=lost) as call:
            with self.assertRaisesRegex(Hold, 'ACK_UNKNOWN'):
                car.deliver_one(self.store, source, trusted_grant=G)
            call.assert_called_once()
        self.box = out.Outbox(self.path, store=self.store)
        self.assertFalse(hasattr(self.reader(), 'pull') or hasattr(self.reader(), 'ack_once'))
        with patch.object(rc, 'capture', side_effect=AssertionError):
            self.assertFalse(self.reconcile()['inserted'])

    def test_absent_ack_recovery_does_not_write(self):
        self.submit()
        with self.assertRaisesRegex(Hold, 'ACK_NOT_FOUND'):
            self.reconcile()
        self.assertIsNone(self.reader().read_ack(G, E))
        self.assertEqual(self.store.checkpoint()['generation'], 0)

    def test_destination_change_blocks_delivery_but_not_source_reads(self):
        self.submit()
        self.deliver()
        self.box = out.Outbox(self.path, store=Store.create(self.root / 'wrong'))
        with self.assertRaises(Hold):
            self.source().pull(G)
        self.assertEqual(self.reader().read_original(G, E)[1], RAW)
        self.assertEqual(self.reader().read_ack(G, E)['sha256'], SHA)
        with self.assertRaises(Hold):
            self.source().ack_once(G, self.reader().read_ack(G, E))

    def test_pre_pull_wrong_destination_or_same_id_clone_zero_writes(self):
        self.submit()
        self.store.backup(self.root / 'clone')
        clone = Store(self.root / 'clone')
        self.assertEqual(clone.checkpoint(), self.store.checkpoint())
        wrong = Store.create(self.root / 'wrong')
        for actual, bound in ((wrong, self.store), (clone, self.store), (clone, clone)):
            self.box = out.Outbox(self.path, store=bound)
            source = self.source()
            with patch.object(source, 'pull', wraps=source.pull) as pull:
                with self.assertRaisesRegex(Hold, 'DESTINATION_UNVERIFIED'):
                    car.deliver_one(actual, source, trusted_grant=G)
                pull.assert_not_called()
            self.assertEqual(actual.checkpoint()['generation'], 0)
        self.assertEqual(self.store.checkpoint()['generation'], 0)
        self.assertIsNone(self.reader().read_ack(G, E))

    def test_pre_pull_id_mismatch_even_same_path(self):
        self.submit()
        source = self.source()
        # Simulate a different Store identity observed at the registered path.
        with patch.object(out, '_store_id', return_value='not-registered'), \
                patch.object(source, 'pull', wraps=source.pull) as pull:
            with self.assertRaisesRegex(Hold, 'DESTINATION_UNVERIFIED'):
                car.deliver_one(self.store, source, trusted_grant=G)
            pull.assert_not_called()
        self.assertEqual(self.store.checkpoint()['generation'], 0)

    def test_concurrent_single_seal_and_delivery(self):
        with ThreadPoolExecutor(max_workers=4) as ex:
            seals = list(ex.map(lambda _: self.submit(), range(4)))
            deliveries = list(ex.map(lambda _: self.deliver(), range(4)))
        self.assertEqual(sum(s['inserted'] for s in seals), 1)
        self.assertEqual(sum(r['inserted'] for r in deliveries), 1)
        self.assertEqual({r['sha256'] for r in deliveries}, {SHA})
        self.assertEqual(self.reconcile()['source_ack'], 'verified_source_readback')


if __name__ == '__main__':
    unittest.main()
