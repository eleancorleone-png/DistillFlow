"""Synthetic single-entry coordinator relay, including real CLI restarts."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import dot_receipt_adapter as adapter
import fixed_receipt_relay as app
from storage import Hold, Store
import receipt_capture
import receipt_snapshot

AGENT = '/root/demo_fixture'
TEXT = '原文\r\n\x00{"task":"other","kind":"file"} '
RAW = TEXT.encode()
PIN = sha256(RAW).hexdigest()


def item(name=AGENT, value=TEXT):
    return json.dumps({'agent_name': name, 'agent_status': {'completed': value}}).encode()


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / 'task'
        self.journal = Store(self.root / 'producer')
        self.archive = Store(self.root / 'archive')

    def register(self, **kwargs):
        data = dict(project='DF', task='test-v1', agent=AGENT, size=len(RAW), digest=PIN)
        return app.register(self.root, **dict(data, **kwargs))

    def relay(self, wire=None, *, verify=False):
        return app.relay(self.root, BytesIO(item() if wire is None else wire), verify_only=verify)

    def cli(self, action, *args, data=b''):
        return subprocess.run([sys.executable, '-B', app.__file__, action, str(self.root), *args],
                              input=data, capture_output=True, timeout=10)

    def test_restart_exact_visible_text_and_no_echo(self):
        reg = self.cli('register', '--project', 'DF', '--task', 'test-v1', '--agent', AGENT,
                       '--size', str(len(RAW)), '--sha256', PIN)
        self.assertEqual(reg.returncode, 0, reg.stderr)
        send = self.cli('deliver', data=item())
        self.assertEqual(send.returncode, 0, send.stderr)
        result = json.loads(send.stdout)
        self.assertEqual(result['status'], 'verified_local')
        self.assertEqual(result['upstream_authenticity'], 'unverified')
        self.assertFalse(result['native_subscription'])
        self.assertFalse(result['task_closed'])
        self.assertTrue(result['ack_persisted'])
        self.assertNotIn(AGENT.encode(), send.stdout + send.stderr)
        self.assertNotIn(b'other', send.stdout + send.stderr)
        pin = receipt_snapshot.checkpoint(self.archive)
        self.assertEqual((pin['objects'], pin['receipts']), (1, 1))
        self.assertEqual(self.archive.read_bytes(PIN, len(RAW)), RAW)
        journal = self.journal.checkpoint()
        for action in ('reconcile', 'deliver'):
            p = self.cli(action, data=item())
            self.assertEqual((p.returncode, p.stdout), (0, send.stdout))
        self.assertEqual(receipt_snapshot.checkpoint(self.archive), pin)
        self.assertEqual(self.journal.checkpoint(), journal)

    def test_root_visible_branch_is_explicitly_relayed(self):
        self.register(agent='/root')
        self.assertTrue(self.relay(item('/root'))['ack_persisted'])
        with self.archive._db() as db:
            meta = json.loads(db.execute('SELECT manifest FROM receipt_capture_v1').fetchone()[0])
        self.assertEqual((meta['source'], meta['kind']), ('dot', 'source_text'))
        self.assertTrue(meta['stream_id'].startswith('coord-visible-'))
        self.assertTrue(meta['event_id'].startswith('relay-'))

    def test_no_invalid_registration_or_reuse(self):
        for kw in (dict(project=''), dict(agent='/root/../../bad'), dict(task='*'),
                   dict(size=True), dict(size=65537), dict(digest=PIN.upper()),
                   dict(ttl=0), dict(ttl=3601)):
            with self.assertRaises(Hold):
                self.register(**kw)
            self.assertFalse(self.root.exists())
        self.register()
        with self.assertRaises(Hold):
            self.register()

    def test_wrong_source_status_envelope_and_pin_before_intent(self):
        for_forged = json.loads(item())
        for_forged['agent_status']['attachments'] = []
        self.register()
        for wire in [item('/root/bad'), item(value=TEXT.rstrip()),
                     item(value=TEXT.replace('原', '错')), item(value=TEXT.replace('\r', '')),
                     item(value=None), item(value='\ud800'), item(value={'text':TEXT}),
                     b'\xff', b'{}', b'[' + item() + b']', b'{"agent_name":"dupe",' + item()[1:],
                     item().replace(b'"completed"', b'"running"'), json.dumps(for_forged).encode(),
                     b'x' * (app._WIRE+1), item() + item()]:
            with self.assertRaises(Hold):
                self.relay(wire)
        self.assertEqual(self.journal.checkpoint()['generation'], 1)
        self.assertEqual(self.archive.checkpoint()['generation'], 0)

    def test_wrong_or_moved_archive_denied_before_stdin(self):
        class Never:
            def read(self, *_):
                raise AssertionError('read before destination check')
        self.register()
        clone = self.base / 'clone'
        shutil.copytree(self.root, clone)
        with self.assertRaisesRegex(Hold, 'TARGET_MISMATCH'):
            app.relay(clone, Never())
        (self.root / 'archive').rename(self.root / 'previous')
        Store.create(self.root / 'archive')
        with self.assertRaisesRegex(Hold, 'TARGET_MISMATCH'):
            app.relay(self.root, Never())

    def test_expiry_or_clock_rollback(self):
        with patch.object(app.time, 'time', return_value=2000):
            self.register(ttl=7)
        for moment in (1999, 2007):
            with patch.object(app.time, 'time', return_value=moment):
                with self.assertRaises(Hold):
                    self.relay()
        self.assertEqual(self.journal.checkpoint()['generation'], 1)

    def test_reconcile_does_not_start_and_duplicates_never_publish(self):
        self.register()
        with self.assertRaises(Hold):
            self.relay(verify=True)
        original = self.relay()
        with patch.object(adapter.DotReceiptAdapter, 'on_event', side_effect=AssertionError('rerun')):
            self.assertEqual(self.relay(), original)
            with self.assertRaises(Hold):
                self.relay(item(value='changed'))
        self.assertEqual(self.journal.checkpoint()['generation'], 3)

    def test_parallel_relay_at_most_one_publish(self):
        self.register()
        def attempt(_):
            try:
                return self.relay()['status']
            except Hold:
                return 'held'
        with patch.object(adapter, '_commit', wraps=adapter._commit) as writer:
            with ThreadPoolExecutor(max_workers=4) as threads:
                results = list(threads.map(attempt, range(8)))
            writer.assert_called_once()
        self.assertIn('verified_local', results)
        self.assertEqual(self.journal.checkpoint()['generation'], 3)
        self.assertEqual(self.archive.checkpoint()['generation'], 1)

    def test_no_redelivery_after_precommit_interruption(self):
        self.register()
        with patch.object(adapter, '_commit', side_effect=OSError()):
            with self.assertRaises(Hold):
                self.relay()
        with patch.object(adapter, '_commit', side_effect=AssertionError('retry')):
            for verify in (False, True):
                with self.assertRaises(Hold):
                    self.relay(verify=verify)
        self.assertEqual(self.archive.checkpoint()['generation'], 0)
        self.assertEqual(self.journal.checkpoint()['generation'], 2)

    def test_after_commit_missing_readback_no_ack_or_rewrite(self):
        self.register()
        with patch.object(receipt_capture, 'readback', side_effect=OSError()):
            with self.assertRaises(Hold):
                self.relay()
        for verify in (True, False):
            result = self.relay(verify=verify)
            self.assertEqual(result['status'], 'archived_ack_unrecorded')
            self.assertFalse(result['ack_persisted'])
        self.assertEqual(self.journal.checkpoint()['generation'], 2)
        self.assertEqual(self.archive.checkpoint()['generation'], 1)

    def test_mismatched_ack_binding_never_recorded(self):
        self.register()
        original = adapter.DotReceiptAdapter.on_event
        def wrong(instance, event):
            result = original(instance, event)
            result['capture_ids'] = ['a' * 64]
            return result
        with patch.object(adapter.DotReceiptAdapter, 'on_event', wrong):
            with self.assertRaisesRegex(Hold, 'INVALID_ARCHIVE_ACK'):
                self.relay()
        self.assertEqual(self.journal.checkpoint()['generation'], 2)
        self.assertFalse(self.relay(verify=True)['ack_persisted'])


if __name__ == '__main__':
    unittest.main()
