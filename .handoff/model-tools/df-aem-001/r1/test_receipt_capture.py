import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256
from storage import Store, Hold
from receipt_capture import capture, readback, LIMIT

class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.store = Store.create(Path(self.tmp.name) / 'store')
        self.meta = dict(project='DF', task='TEST1', source='chat', stream_id='chat1',
                         event_id='evt1', part_id='body', kind='source_text')
        self.body = '量测\r\n\x00\n'.encode()
    def grant(self, m):
        return tuple(m[k] for k in ('project','task','source','stream_id'))
    def put(self, m=None, b=None, **kw):
        m = self.meta if m is None else m
        return capture(self.store, m, self.body if b is None else b,
                       trusted_grant=kw.pop('trusted_grant', self.grant(m)),
                       complete=kw.pop('complete',True), **kw)
    def test_all_sources_exact_and_private(self):
        for source in ('chat','dot','subagent'):
            m = dict(self.meta, source=source)
            r = self.put(m)
            self.assertTrue(r['inserted'])
            self.assertEqual(r['tier'], 'private')
            self.assertFalse(r['task_closed'])
            self.assertEqual(readback(self.store, m, trusted_grant=self.grant(m))[1], self.body)
            with self.assertRaisesRegex(Hold,'PUBLIC_NOT_APPROVED'):
                self.store.public_bytes(r['sha256'],r['size'])
    def test_binary_attachment_and_text_distinct(self):
        self.put()
        self.assertTrue(self.put(dict(self.meta, part_id='attachment1', kind='original_file'),
                                 b'\xff\x00')['inserted'])
        with self.assertRaisesRegex(Hold, 'INVALID_UTF8'):
            self.put(b=b'\xff')
    def test_concurrent_idempotence(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(sum(r['inserted'] for r in pool.map(lambda _: self.put(), range(16))), 1)
    def test_same_event_different_bytes_or_kind_held(self):
        self.put()
        for m,b in ((self.meta,b'changed'),(dict(self.meta, kind='original_file'),self.body)):
            with self.assertRaisesRegex(Hold,'EVENT_CONFLICT'):
                self.put(m,b)
        self.assertEqual(self.store.checkpoint()['generation'], 1)
    def test_transport_and_scope(self):
        for val in (False,None,1):
            with self.assertRaisesRegex(Hold,'INCOMPLETE_SOURCE'):
                self.put(complete=val)
        with self.assertRaisesRegex(Hold,'SOURCE_OUT_OF_SCOPE'):
            self.put(trusted_grant=('DF','OTHER','chat','chat1'))
        with self.assertRaisesRegex(Hold,'INVALID_CAPTURE_METADATA'):
            self.put(dict(self.meta, stream_id='../private'))
        self.assertEqual(self.store.checkpoint()['generation'], 0)
    def test_size_and_pin(self):
        for b in (b'', b'x'*(LIMIT+1)):
            with self.assertRaisesRegex(Hold,'INVALID_OR_OVERSIZE'):
                self.put(b=b)
        with self.assertRaisesRegex(Hold,'SOURCE_DIGEST_MISMATCH'):
            self.put(expected_sha256='0'*64)
        self.assertTrue(self.put(expected_sha256=sha256(self.body).hexdigest())['inserted'])
    def test_failure_rolls_back_both(self):
        self.put()
        with self.store._db(write=True) as db:
            db.execute("CREATE TRIGGER blocked_insert BEFORE INSERT ON receipt_capture_v1 BEGIN SELECT RAISE(ABORT,'test interruption'); END")
        with self.assertRaises(sqlite3.Error):
            self.put(dict(self.meta, event_id='evt2'), b'new')
        self.assertEqual(self.store.checkpoint()['generation'], 1)
    def test_cli_does_not_echo_body_and_requires_complete(self):
        root=Path(self.tmp.name)
        (root/'meta').write_text(json.dumps(self.meta))
        (root/'payload').write_bytes(b'private-marker')
        cmd=[sys.executable, 'receipt_capture.py', str(self.store.root),str(root/'meta'),
             str(root/'payload'),'--grant',*self.grant(self.meta)]
        denied=subprocess.run(cmd, capture_output=True)
        self.assertEqual(denied.returncode,2)
        ok=subprocess.run(cmd+['--complete'], capture_output=True)
        self.assertEqual(ok.returncode,0,ok.stderr)
        self.assertNotIn(b'private-marker',ok.stdout+ok.stderr)
        self.assertEqual(json.loads(ok.stdout)['readback'],'verified_local')

if __name__ == '__main__':
    unittest.main()
