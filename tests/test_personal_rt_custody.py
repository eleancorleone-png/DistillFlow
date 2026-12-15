"""Storage contract only: offline temporary files, no dispatch or qualification."""
import hashlib
import sqlite3
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

from distillflow.personal_rt_custody import Custody, CustodyError


class CustodyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name).resolve() / 'observation.sqlite'
        self.request = b'{"text":"public"}\n'
        self.digest = hashlib.sha256(self.request).hexdigest()
        self.registration = ('{"request_sha256":"' + self.digest + '"}').encode()
        self.pin = hashlib.sha256(self.registration).hexdigest()
        self.store = Custody.create(self.path, self.registration, self.digest)

    def reopen(self):
        return Custody(self.path, self.pin)

    def test_pin_exact_input_and_no_reprovision(self):
        with self.assertRaises(CustodyError):
            Custody.create(self.path, self.registration, self.digest)
        with self.assertRaises(CustodyError):
            Custody(self.path, '0' * 64).reserve(self.request)
        with self.assertRaises(CustodyError):
            self.store.reserve(self.request.rstrip())
        self.assertEqual(self.reopen().read()['status'], 'READY')
        missing = self.path.with_name('absent.sqlite')
        with self.assertRaises(CustodyError):
            Custody(missing, self.pin).reserve(self.request)
        self.assertFalse(missing.exists())

    def test_unknown_after_restart_and_terminal_control(self):
        self.store.reserve(self.request)
        reopened = self.reopen()
        self.assertEqual(reopened.read()['status'], 'UNKNOWN')
        with self.assertRaises(CustodyError):
            reopened.reserve(self.request)
        with self.assertRaises(CustodyError):
            reopened.finish(b'{}', 'stop')
        self.store.finish(b'partial', 'unknown')
        self.assertEqual(reopened.read()['response'], b'partial')
        self.assertEqual(reopened.read()['status'], 'UNKNOWN')
        with self.assertRaises(CustodyError):
            self.store.finish(b'{}', 'stop')

    def test_one_winner_and_private_raw_readback(self):
        gate = Barrier(2)
        reply = b'{"done": true, "done_reason":"stop"}\n'

        def compete(_):
            store = self.reopen()
            gate.wait(5)
            try:
                store.reserve(self.request)
            except CustodyError:
                return 0
            store.finish(reply, 'stop', transport=dict(http_status=200, json_media_type=True,
                                                       framing='content-length', within_deadline=True))
            return 1

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(compete, range(2))), 1)
        result = self.reopen().read()
        self.assertEqual(result['status'], 'OBSERVED')
        self.assertEqual(result['registration'], self.registration)
        self.assertEqual(result['request'], self.request)
        self.assertEqual(result['response'], reply)
        self.assertEqual(result['response_sha256'], hashlib.sha256(reply).hexdigest())
        self.assertFalse(result['formal_accepted'] or result['independent_qualified'])
        with self.assertRaises(CustodyError):
            self.store.reserve(self.request)

    def test_storage_integrity_and_bounded_body(self):
        self.store.reserve(self.request)
        with self.assertRaises(CustodyError):
            self.store.finish(b'x' * 1048577, 'stop')
        self.assertEqual(self.reopen().read()['status'], 'UNKNOWN')
        with closing(sqlite3.connect(self.path)) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute('DELETE FROM log WHERE seq=2')
            db.rollback()
            db.execute("INSERT INTO log VALUES (3, ?, 'stop', 'invalid', '{}')", (b'{}',))
            db.commit()
        with self.assertRaises(CustodyError):
            self.reopen().read()

    def test_transport_metadata_is_bound_to_terminal(self):
        self.store.reserve(self.request)
        meta = dict(http_status=200, json_media_type=True, framing='content-length', within_deadline=True)
        self.store.finish(b'{}', 'stop', transport=meta)
        self.assertEqual(self.reopen().read()['transport'], meta)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('DROP TRIGGER deny_UPDATE')
            db.execute("UPDATE log SET meta = '{}' WHERE seq=3")
            db.commit()
        with self.assertRaises(CustodyError):
            self.reopen().read()

    def test_no_transport_never_creates_a_terminal_observation(self):
        self.store.reserve(self.request)
        with self.assertRaises(CustodyError):
            self.store.finish(b'{}', 'stop')
        row = self.reopen().read()
        self.assertEqual(row['status'], 'UNKNOWN')
        self.assertIsNone(row['terminal'])
        self.assertIsNone(row['transport'])
