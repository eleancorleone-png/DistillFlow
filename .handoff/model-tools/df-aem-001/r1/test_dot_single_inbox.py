"""Single-slot bounded local files and actual process integration."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import json
import shutil

import dot_single_inbox as app
import dot_fixed_producer as fixed
import dot_receipt_adapter as adapter
import receipt_snapshot
from storage import Hold


class SlotTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / 'one'
        self.queue, self.journal, self.archive = app._stores(self.root)

    def command(self, action, *args):
        return [sys.executable, '-B', app.__file__, action, str(self.root), *args]

    def invoke(self, action):
        p = subprocess.run(self.command(action), capture_output=True, timeout=15)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def test_real_separate_worker_wakes_and_restart_does_not_write(self):
        self.assertEqual(self.invoke('register')['status'], 'registered')
        with subprocess.Popen(self.command('worker', '--wait-seconds', '5'),
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
            time.sleep(0.15)
            self.assertIsNone(proc.poll())
            self.assertEqual(self.invoke('publish')['status'], 'published')
            out, err = proc.communicate(timeout=10)
            self.assertEqual(proc.returncode, 0, err)
        result = json.loads(out)
        self.assertEqual((result['action'], result['test_result']), ('intake', 'pass'))
        self.assertTrue(result['ack_persisted'])
        self.assertFalse(result['task_closed'])
        answer = sha256(b'abc').digest()
        self.assertEqual(self.archive.read_bytes(sha256(answer).hexdigest(), 32), answer)
        pin = receipt_snapshot.checkpoint(self.archive)
        self.assertEqual((pin['objects'], pin['receipts']), (2, 2))
        before = [s.checkpoint() for s in (self.queue, self.journal)]
        self.assertEqual(self.invoke('publish')['status'], 'already_published')
        self.assertEqual(self.invoke('worker')['action'], 'read_only_reconciliation')
        self.assertEqual([s.checkpoint() for s in (self.queue, self.journal)], before)
        self.assertEqual(receipt_snapshot.checkpoint(self.archive), pin)

    def test_no_broad_watch_or_command_or_duplicate_registration(self):
        app.register(self.root)
        (self.root / 'irrelevant').write_bytes(b'dummy')
        self.assertEqual(app.worker(self.root)['status'], 'waiting')
        with self.assertRaises(Hold):
            app.register(self.root)
        with self.assertRaises(Hold):
            app.worker(self.root, 61)
        p = subprocess.run(self.command('publish', 'extra'), capture_output=True, timeout=5)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(self.queue.checkpoint()['generation'], 1)

    def test_concurrent_claim_only_launch_once(self):
        app.register(self.root)
        def attempt(_):
            try:
                return app.publish(self.root)['status']
            except Hold:
                return 'held'
        with patch.object(fixed, '_invoke', wraps=fixed._invoke) as run:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(attempt, range(8)))
            run.assert_called_once()
        self.assertEqual(results.count('published'), 1)
        self.assertEqual(self.queue.checkpoint()['generation'], 3)

    def test_concurrent_consume_one_archive(self):
        app.register(self.root)
        app.publish(self.root)
        def attempt(_):
            try:
                return app.worker(self.root)['action']
            except Hold:
                return 'held'
        with patch.object(adapter, '_commit', wraps=adapter._commit) as commit:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(attempt, range(8)))
            commit.assert_called_once()
        self.assertEqual(results.count('intake'), 1)
        self.assertEqual(self.journal.checkpoint()['generation'], 3)

    def test_partial_launch_and_no_rerun(self):
        app.register(self.root)
        with patch.object(fixed, '_invoke', side_effect=OSError()) as run:
            with self.assertRaises(OSError):
                app.publish(self.root)
            with self.assertRaises(Hold):
                app.publish(self.root)
            run.assert_called_once()
        self.assertEqual(app.worker(self.root)['status'], 'launch_unresolved')
        self.assertEqual(self.journal.checkpoint()['generation'], 1)
        self.assertEqual(self.archive.checkpoint()['generation'], 0)

    def test_partial_wrong_digest_event_or_frame_before_intent(self):
        for mode in ('short', 'digest', 'event', 'frame'):
            with self.subTest(mode=mode):
                root = self.root.parent / mode
                app.register(root)
                q, j, a = app._stores(root)
                event, _ = fixed._dispatch(j, a)
                registration = fixed._journal(q)[0]
                fixed._append(q, app._claim(registration))
                payload = fixed._completion(0, b'abc', b'')
                packet = app._packet('other' if mode == 'event' else event, registration,
                                     payload[:-1] if mode == 'frame' else payload)
                if mode == 'short':
                    packet = packet[:-1]
                if mode == 'digest':
                    packet = packet[:-1] + b'x'
                fixed._append(q, packet)
                with self.assertRaises(Hold):
                    app.worker(root)
                self.assertEqual(j.checkpoint()['generation'], 1)
                self.assertEqual(a.checkpoint()['generation'], 0)

    def test_moved_expired_and_swapped_slots(self):
        with patch.object(app.time, 'time', return_value=2000):
            app.register(self.root)
            clone = self.root.parent / 'copy'
            shutil.copytree(self.root, clone)
            with self.assertRaises(Hold):
                app.publish(clone)
        with patch.object(app.time, 'time', return_value=2000 + app._TTL):
            with self.assertRaises(Hold):
                app.publish(self.root)
        with patch.object(app.time, 'time', return_value=2000):
            other = self.root.parent / 'other'
            app.register(other)
            (self.root / 'archive').rename(self.root / 'original')
            (other / 'archive').rename(self.root / 'archive')
            with self.assertRaises(Hold):
                app.publish(self.root)

    def test_restart_after_failed_commit_never_dispatches(self):
        app.register(self.root)
        app.publish(self.root)
        with patch.object(adapter, '_commit', side_effect=OSError()) as writer:
            for _ in range(2):
                with self.assertRaises(Hold):
                    app.worker(self.root)
            writer.assert_called_once()
        self.assertEqual(self.archive.checkpoint()['generation'], 0)
        self.assertEqual(self.journal.checkpoint()['generation'], 2)

    def test_after_commit_interruption_only_verifies(self):
        app.register(self.root)
        app.publish(self.root)
        original = adapter._commit
        def interrupt(*args):
            original(*args)
            raise OSError()
        with patch.object(adapter, '_commit', side_effect=interrupt) as writer:
            with self.assertRaises(Hold):
                app.worker(self.root)
            result = app.worker(self.root)
            writer.assert_called_once()
        self.assertEqual(result['action'], 'read_only_reconciliation')
        self.assertEqual(result['status'], 'archived_ack_unrecorded')
        self.assertFalse(result['ack_persisted'])
        self.assertEqual(self.journal.checkpoint()['generation'], 2)

    def test_negative_result_preserves_exact_stderr_and_stdout(self):
        app.register(self.root)
        with patch.object(fixed, '_invoke', return_value=(7, b'\x00\r\n', b'\xff')):
            app.publish(self.root)
        result = app.worker(self.root)
        self.assertEqual(result['test_result'], 'fail')
        self.assertTrue(result['ack_persisted'])
        for raw in (b'\x00\r\n', b'\xff'):
            self.assertEqual(self.archive.read_bytes(sha256(raw).hexdigest(), len(raw)), raw)


if __name__ == '__main__':
    unittest.main()
