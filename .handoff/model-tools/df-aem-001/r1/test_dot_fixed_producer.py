"""Local host-only integration/fault tests. No service, subscription or network."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import dot_fixed_producer as app
import dot_receipt_adapter as adapter
import receipt_capture
import receipt_snapshot
from storage import Store, Hold


class FixedTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'one'
        self.archive = Store(self.root / 'archive')
        self.journal = Store(self.root / 'producer')

    def cli(self, *args):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        return subprocess.run([sys.executable, '-B', app.__file__, *args, self.root],
                              env=env, capture_output=True, timeout=20)

    def raw(self, part):
        event = 'run-' + app._identity(self.journal)
        g = app._GRANT
        meta = dict(project=g[0], task=g[1], source=g[2], stream_id=g[3],
                    event_id=event, part_id=part,
                    kind='source_text' if part == 'body' else 'original_file')
        return receipt_capture.readback(self.archive, meta, trusted_grant=g)[1]

    def test_real_child_cli_restart_exact_raw_and_persistent_ack(self):
        p = self.cli('start')
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertEqual(json.loads(p.stdout), dict(status='verified', ack_persisted=True,
                         verified_parts=2, test_result='pass', scope='local_only',
                         readback='verified_local', task_closed=False))
        self.assertEqual(self.raw('stdout.bin'), sha256(b'abc').digest())
        body = json.loads(self.raw('body'))
        self.assertEqual(body['exit_code'], 0)
        self.assertEqual(body['outputs']['stderr.bin'], dict(size=0, sha256=sha256(b'').hexdigest()))
        self.assertNotIn(b'outputs', p.stdout)
        pin = receipt_snapshot.checkpoint(self.archive)
        self.assertEqual((pin['objects'], pin['receipts']), (2, 2))
        journal = self.journal.checkpoint()
        self.assertEqual(journal['generation'], 3)
        self.assertEqual(self.cli('start').returncode, 2)
        p2 = self.cli('reconcile')
        self.assertEqual((p2.returncode, p2.stdout), (0, p.stdout))
        self.assertEqual(receipt_snapshot.checkpoint(self.archive), pin)
        self.assertEqual(self.journal.checkpoint(), journal)

    def test_no_command_argument_or_implicit_new_task(self):
        self.assertEqual(self.cli('start', 'extra').returncode, 2)
        self.assertEqual(self.cli('reconcile').returncode, 2)
        self.assertFalse(self.root.exists())

    def test_only_fixed_invocation(self):
        with patch.object(app.subprocess, 'run', return_value=subprocess.CompletedProcess(
                [], 0, app._EXPECTED, b'')) as call:
            app.start(self.root)
            call.assert_called_once_with([sys.executable, '-I', '-S', '-B', '-c', app._CHECK],
                                         stdin=subprocess.DEVNULL, capture_output=True, timeout=10)

    def test_archive_failure_result_not_successful_test(self):
        out, err = b'\r\n\xff\x00', b'\x00stderr\xff\r\n'
        with patch.object(app, '_invoke', return_value=(9, out, err)):
            result = app.start(self.root)
        self.assertEqual(result['test_result'], 'fail')
        self.assertTrue(result['ack_persisted'])
        self.assertEqual(result['verified_parts'], 3)
        self.assertEqual((self.raw('stdout.bin'), self.raw('stderr.bin')), (out, err))
        self.assertEqual(self.cli('reconcile').returncode, 1)

    def test_zero_exit_wrong_digest_or_empty_streams_is_failure(self):
        with patch.object(app, '_invoke', return_value=(0, b'', b'')):
            result = app.start(self.root)
        self.assertEqual((result['test_result'], result['verified_parts']), ('fail', 1))
        self.assertEqual(result, app.reconcile(self.root))

    def assert_no_rerun(self):
        with patch.object(app, '_invoke', side_effect=AssertionError('unexpected execution')):
            with self.assertRaisesRegex(Hold, 'ALREADY_RESERVED'):
                app.start(self.root)

    def test_after_dispatch_timeout_no_rerun(self):
        with patch.object(app, '_invoke', side_effect=subprocess.TimeoutExpired('fixed', 10)):
            with self.assertRaises(subprocess.TimeoutExpired):
                app.start(self.root)
        self.assert_no_rerun()
        self.assertEqual(self.journal.checkpoint()['generation'], 1)
        self.assertEqual(self.archive.checkpoint()['generation'], 0)
        self.assertEqual(self.cli('reconcile').returncode, 2)

    def test_after_child_exit_before_completion_journal(self):
        writer = app._append
        def fail(journal, data):
            if data.startswith(b'out.v1:'):
                raise OSError()
            writer(journal, data)
        with patch.object(app, '_append', side_effect=fail):
            with self.assertRaises(OSError):
                app.start(self.root)
        self.assert_no_rerun()
        with self.assertRaisesRegex(Hold, 'UNRESOLVED'):
            app.reconcile(self.root)
        self.assertEqual(self.journal.checkpoint()['generation'], 1)

    def test_persisted_completion_no_archive_no_blind_replay(self):
        with patch.object(adapter, '_commit', side_effect=OSError()):
            with self.assertRaises(Hold):
                app.start(self.root)
        self.assert_no_rerun()
        with patch.object(adapter, '_commit', side_effect=AssertionError('unexpected redelivery')):
            with self.assertRaises(Hold):
                app.reconcile(self.root)
        self.assertEqual(self.journal.checkpoint()['generation'], 2)
        self.assertEqual(self.archive.checkpoint()['generation'], 0)

    def test_after_archive_commit_missing_ack_reconcile_readonly(self):
        original = adapter._commit
        def interrupted(*args):
            original(*args)
            raise OSError()
        with patch.object(adapter, '_commit', side_effect=interrupted):
            with self.assertRaises(Hold):
                app.start(self.root)
        self.assert_no_rerun()
        pin = receipt_snapshot.checkpoint(self.archive)
        old = self.journal.checkpoint()
        p = self.cli('reconcile')
        self.assertEqual(p.returncode, 2)
        result = json.loads(p.stdout)
        self.assertEqual(result['status'], 'archived_ack_unrecorded')
        self.assertFalse(result['ack_persisted'])
        self.assertEqual(old, self.journal.checkpoint())
        self.assertEqual(pin, receipt_snapshot.checkpoint(self.archive))

    def test_response_bound_to_own_event(self):
        app.start(self.root)
        ack = json.loads(app._journal(self.journal)[2])['ack']
        with patch.object(adapter.DotReceiptAdapter, 'on_event', return_value=ack):
            with self.assertRaisesRegex(Hold, 'UNVERIFIED_ACK'):
                app.start(self.root.parent / 'other')

    def test_wrong_missing_or_partial_ack_never_persisted(self):
        original = adapter.DotReceiptAdapter.on_event
        for mutation in ('missing', 'omit_ids', 'wrong_envelope', 'wrong_order', 'partial'):
            with self.subTest(mutation=mutation):
                target = self.root.parent / mutation
                def malformed(instance, event):
                    ack = original(instance, event)
                    if mutation == 'missing':
                        return None
                    if mutation == 'omit_ids':
                        del ack['capture_ids']
                    elif mutation == 'wrong_envelope':
                        ack['envelope_sha'] = '0' * 64
                    elif mutation == 'wrong_order':
                        ack['capture_ids'].reverse()
                    else:
                        ack['capture_ids'].pop()
                    return ack
                with patch.object(adapter.DotReceiptAdapter, 'on_event', malformed):
                    with self.assertRaisesRegex(Hold, 'UNVERIFIED_ACK'):
                        app.start(target)
                self.assertEqual(Store(target / 'producer').checkpoint()['generation'], 2)
                self.assertEqual(app.reconcile(target)['status'], 'archived_ack_unrecorded')

    def test_replaced_archive_rejected(self):
        app.start(self.root)
        other = self.root.parent / 'other'
        app.start(other)
        with self.assertRaisesRegex(Hold, 'UNRESOLVED'):
            app._finish(self.journal, Store(other / 'archive'), publish=False)

    def test_after_ack_persisted_lost_return(self):
        original = app._append
        def interrupted(journal, data):
            original(journal, data)
            if b'producer-ack.v1' in data:
                raise OSError()
        with patch.object(app, '_append', side_effect=interrupted):
            with self.assertRaises(OSError):
                app.start(self.root)
        self.assert_no_rerun()
        self.assertEqual(self.cli('reconcile').returncode, 0)

    def test_duplicate_concurrent_dispatch_one_launch(self):
        def start(_):
            try:
                return app.start(self.root)['status']
            except Hold as exc:
                return str(exc)
        with patch.object(app, '_invoke', wraps=app._invoke) as run:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(start, range(8)))
            run.assert_called_once()
        self.assertEqual(results.count('verified'), 1)
        self.assertEqual(results.count('ALREADY_RESERVED_VERIFY_ONLY'), 7)


if __name__ == '__main__':
    unittest.main()
