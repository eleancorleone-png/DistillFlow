from pathlib import Path
import json
import tempfile
import unittest

import dot_receipt_adapter as dot
import receipt_capture as rc
import receipt_snapshot as snap
from storage import Hold, Store


class Snapshot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = Store.create(self.root / 'original')
        self.grant = ('p', 't', 'dot', 's')
        self.meta = dict(project='p', task='t', source='dot', stream_id='s',
                         event_id='e', part_id='part', kind='source_text')
        self.body = b'x'
        self.capture('e')
        self.pin = snap.checkpoint(self.store)
        self.copy = self.root / 'copy'

    def capture(self, event):
        return rc.capture(self.store, dict(self.meta, event_id=event), self.body,
                          trusted_grant=self.grant, complete=True)

    def drift(self, **fields):
        with self.store._db(write=True) as db:
            key, data = db.execute('SELECT k,manifest FROM receipt_capture_v1').fetchone()
            data = rc._json(dict(json.loads(data), **fields))
            db.execute('INSERT OR REPLACE INTO receipt_capture_v1 VALUES(?,?,?)',
                       (key, data, rc._sha(data)))

    def test_roundtrip(self):
        self.assertEqual(snap.backup(self.store, self.copy, latest=self.pin), self.pin)
        fresh = snap.restore(self.copy, self.root/'fresh', latest=self.pin)
        self.assertEqual(rc.readback(fresh, self.meta, trusted_grant=self.grant)[1], self.body)
        self.assertEqual(snap.checkpoint(fresh), self.pin)

    def test_dedup_rollback(self):
        old = self.store.backup(self.copy)
        self.capture('e2')
        self.assertEqual(old, self.store.checkpoint())
        latest = snap.checkpoint(self.store)
        self.assertEqual((latest['objects'], latest['receipts']), (1, 2))
        self.assertNotEqual(latest['head'], self.pin['head'])
        with self.assertRaises(Hold):
            snap.restore(self.copy, self.root/'fresh', latest=latest)
        self.assertFalse((self.root/'fresh').exists())

    def test_manifest_reclassified(self):
        self.drift(kind='original_file')
        with self.assertRaises(Hold):
            snap.verify(self.store, latest=self.pin)

    def test_rekey(self):
        self.drift(event_id='changed')
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_noncanonical_bool(self):
        self.drift(task_closed=0)
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_invalid_size(self):
        self.drift(size=True)
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_missing_blob(self):
        self.drift(sha256='0'*64)
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_public_substitution(self):
        with self.store._db(write=True) as db:
            db.execute("INSERT OR REPLACE INTO objects VALUES(1,?,1,'public',?)",
                       (rc._sha(self.body), self.body))
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_unknown_table(self):
        with self.store._db(write=True) as db:
            db.execute('CREATE TABLE untracked_ack(k TEXT)')
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_bad_manifest_pin(self):
        with self.store._db(write=True) as db:
            db.execute("INSERT OR REPLACE INTO receipt_capture_v1 "
                       "SELECT k,manifest,'bad' FROM receipt_capture_v1")
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_binary_roundtrip(self):
        meta = dict(self.meta, event_id='binary', kind='original_file')
        rc.capture(self.store, meta, bytes([255]), trusted_grant=self.grant, complete=True)
        latest = snap.checkpoint(self.store)
        self.assertEqual(snap.backup(self.store, self.copy, latest=latest), latest)

    def test_empty_dot_table_is_not_absent(self):
        with self.store._db(write=True) as db:
            db.executescript(dot._DDL)
        with self.assertRaises(Hold):
            snap.verify(self.store, latest=self.pin)
        latest = snap.checkpoint(self.store)
        with self.store._db(write=True) as db:
            db.execute('DROP TABLE dot_event_v1')
        with self.assertRaises(Hold):
            snap.verify(self.store, latest=latest)

    def reserve(self, store, key, digest):
        with store._db(write=True) as db:
            db.executescript(dot._DDL)
            db.execute('INSERT INTO dot_event_v1 VALUES(?,?)', (key, digest))

    def test_dot_reservation_only(self):
        store = Store.create(self.root/'pins')
        key, digest = rc._sha(b'key'), rc._sha(b'roster')
        self.reserve(store, key, digest)
        latest = snap.checkpoint(store)
        snap.backup(store, self.copy, latest=latest)
        fresh = snap.restore(self.copy, self.root/'restored', latest=latest)
        with fresh._db() as db:
            self.assertEqual(db.execute('SELECT k,envelope_sha FROM dot_event_v1').fetchall(),
                             [(key, digest)])
        with fresh._db(write=True) as db:
            db.executescript(rc.DDL)
        with self.assertRaises(Hold):
            snap.verify(fresh, latest=latest)

    def test_dot_envelope_drift(self):
        key, digest = rc._sha(b'key'), rc._sha(b'roster')
        self.reserve(self.store, key, digest)
        latest = snap.checkpoint(self.store)
        with self.store._db(write=True) as db:
            db.execute('INSERT OR REPLACE INTO dot_event_v1 VALUES(?,?)',
                       (key,rc._sha(b'other')))
        with self.assertRaises(Hold):
            snap.verify(self.store, latest=latest)

    def test_dot_malformed_digest(self):
        self.reserve(self.store, rc._sha(b'key'), 'not-a-digest')
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_missing_table(self):
        with self.store._db(write=True) as db:
            db.execute('DROP TABLE receipt_capture_v1')
        with self.assertRaises(Hold):
            snap.checkpoint(self.store)

    def test_missing_row(self):
        with self.store._db(write=True) as db:
            db.execute('DROP TABLE receipt_capture_v1')
            db.executescript(rc.DDL)
        with self.assertRaises(Hold):
            snap.verify(self.store, latest=self.pin)

    def test_invalid_external_pin(self):
        for bad in (None, self.store.checkpoint(), dict(self.pin, receipts=True)):
            with self.assertRaises(Hold):
                snap.verify(self.store, latest=bad)

    def test_read_only(self):
        before = self.store.file.read_bytes()
        snap.verify(self.store, latest=self.pin)
        self.assertEqual(before, self.store.file.read_bytes())

    def test_existing_destination(self):
        self.copy.mkdir()
        with self.assertRaises(FileExistsError):
            snap.backup(self.store, self.copy, latest=self.pin)


if __name__ == '__main__':
    unittest.main()
