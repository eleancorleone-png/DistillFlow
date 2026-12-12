"""All data and directories are disposable synthetic fixtures."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from storage import Hold, Store

SAMPLE = b'fixture\0AEM-06'
CLAIM = hashlib.sha256(SAMPLE).hexdigest(), len(SAMPLE)


class StorageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = Store.create(self.root / 'local')
        self.approved = Store(self.store.root, public_allow=[CLAIM[0]])

    def test_readback_and_duplicate(self):
        self.assertTrue(self.store.put(SAMPLE, *CLAIM)['inserted'])
        self.assertFalse(self.store.put(SAMPLE, *CLAIM)['inserted'])
        self.assertEqual(self.store.checkpoint()['generation'], 1)
        self.assertEqual(Store(self.store.root).verify(*CLAIM)['tier'], 'private')

    def test_local_read_bytes(self):
        with self.assertRaisesRegex(Hold, 'NOT_IN_THIS_STORE'):
            self.store.read_bytes(*CLAIM)
        self.store.put(SAMPLE, *CLAIM)
        self.assertEqual(Store(self.store.root).read_bytes(*CLAIM), SAMPLE)
        with self.assertRaisesRegex(Hold, 'CLASS_OR_SIZE_CONFLICT'):
            self.approved.read_bytes(*CLAIM, tier='public')
        with self.assertRaisesRegex(Hold, 'CLASS_OR_SIZE_CONFLICT'):
            self.store.read_bytes(CLAIM[0], CLAIM[1] + 1)

    def test_fresh_public_approval(self):
        with self.assertRaises(Hold):
            self.store.put(SAMPLE, *CLAIM, 'public')
        self.approved.put(SAMPLE, *CLAIM, 'public')
        self.assertEqual(self.approved.public_bytes(*CLAIM), SAMPLE)
        with self.assertRaises(Hold):
            self.store.public_bytes(*CLAIM)
        with self.assertRaises(Hold):
            self.store.put(SAMPLE, *CLAIM)

    def test_private_cannot_be_promoted(self):
        self.store.put(SAMPLE, *CLAIM)
        with self.assertRaises(Hold):
            self.approved.put(SAMPLE, *CLAIM, 'public')
        with self.assertRaises(Hold):
            self.approved.public_bytes(*CLAIM)

    def test_wrong_bytes_and_claim(self):
        for data, size in ((SAMPLE[::-1], len(SAMPLE)), (SAMPLE, True), (SAMPLE, 0)):
            with self.assertRaises(Hold):
                self.store.put(data, CLAIM[0], size)
        self.assertEqual(self.store.checkpoint()['generation'], 0)

    def test_concurrent_duplicates(self):
        with ThreadPoolExecutor(8) as pool:
            outcomes = list(pool.map(lambda _: Store(self.store.root).put(SAMPLE, *CLAIM),
                                     range(16)))
        self.assertEqual(sum(o['inserted'] for o in outcomes), 1)
        self.assertEqual(self.store.checkpoint()['generation'], 1)

    def test_concurrent_class_conflict(self):
        def put(tier):
            try:
                return self.approved.put(SAMPLE, *CLAIM, tier)['tier']
            except Hold as e:
                return str(e)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(put, ['public', 'private']))
        self.assertEqual(results.count('IMMUTABLE_CONFLICT'), 1)
        self.assertEqual(self.store.checkpoint()['generation'], 1)

    def test_interruption(self):
        with self.assertRaisesRegex(Hold, 'BEFORE_COMMIT'):
            self.store.put(SAMPLE, *CLAIM, fault='before_commit')
        with self.assertRaisesRegex(Hold, 'NOT_IN_THIS_STORE'):
            self.store.verify(*CLAIM)
        self.assertEqual(self.store.checkpoint()['generation'], 0)

    def test_lost_ack_verify_only(self):
        with self.assertRaisesRegex(Hold, 'OUTCOME_UNKNOWN'):
            self.store.put(SAMPLE, *CLAIM, fault='after_commit')
        self.assertEqual(Store(self.store.root).verify(*CLAIM)['readback'], 'verified')
        self.assertEqual(self.store.checkpoint()['generation'], 1)

    def test_stale_backup_restore(self):
        old, new = self.root / 'old', self.root / 'new'
        self.store.backup(old)
        self.store.put(SAMPLE, *CLAIM)
        pin = self.store.checkpoint()
        self.assertEqual(self.store.backup(new), pin)
        with self.assertRaisesRegex(Hold, 'STALE'):
            Store.restore(old, self.root / 'bad', latest=pin)
        self.assertFalse((self.root / 'bad').exists())
        with self.assertRaises(FileExistsError):
            Store.restore(new, self.store.root, latest=pin)
        restored = Store.restore(new, self.root / 'recovered', latest=pin)
        self.assertEqual(restored.verify(*CLAIM), self.store.verify(*CLAIM))

    def test_tamper_detection(self):
        self.store.put(SAMPLE, *CLAIM)
        with sqlite3.connect(self.store.file) as db:
            with self.assertRaises(sqlite3.IntegrityError):
                db.execute('DELETE FROM objects')
            db.execute('DROP TRIGGER no_edit')
            db.execute('UPDATE objects SET body=?', (SAMPLE[::-1],))
        db.close()
        with self.assertRaises(Hold):
            self.store.verify(*CLAIM)
        with self.assertRaises(Hold):
            self.store.checkpoint()

    @unittest.skipUnless(os.name == 'posix', 'POSIX-only permission guard')
    def test_open_permissions_block(self):
        self.store.put(SAMPLE, *CLAIM)
        self.store.file.chmod(0o644)
        with self.assertRaisesRegex(Hold, 'POLICY'):
            self.store.verify(*CLAIM)

    def test_cli_read_only(self):
        args = [sys.executable, '-B', str(Path(__file__).with_name('storage.py')),
                str(self.store.root), CLAIM[0], str(CLAIM[1])]
        self.assertEqual(subprocess.run(args, capture_output=True).returncode, 2)
        self.store.put(SAMPLE, *CLAIM)
        res = subprocess.run(args, capture_output=True, check=True)
        self.assertEqual(json.loads(res.stdout)['readback'], 'verified')
        self.assertNotIn(SAMPLE, res.stdout)


if __name__ == '__main__':
    unittest.main()
