from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from storage import Hold,Store
import car_archive_to_aem as m

def fixture():
    raw = json.dumps(dict(schema='car.synthetic.receipt.v1',task_id=m.TASK,
                          receipt_id=m.EVENT,result='pass'),separators=(',',':'))
    b=raw.encode()
    h=sha256(b).hexdigest()
    return dict(schema='car.synthetic.archive.v1',task_id=m.TASK,receipt_id=m.EVENT,
                original_text=raw,archive_hex=b.hex().upper(),sha256=h,archive_sha256=h,
                size=len(b),encoding='utf-8',mapping=dict(task_id=m.TASK,receipt_id=m.EVENT,blob_sha256=h),
                complete=True,inserted=False,operation='archive_readback',scope='synthetic_same_host_only',
                independent_custody=False,task_closed=False)

class R4TransferTests(unittest.TestCase):
    def setUp(self):
        t=TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.store=Store.create(Path(t.name)/'store')

    def test_exact_archive_idempotence(self):
        q=fixture()
        a=m.transfer(self.store,q,trusted_source='dot')
        b=m.transfer(self.store,q,trusted_source='dot')
        self.assertTrue(a['inserted'])
        self.assertFalse(b['inserted'])
        self.assertEqual(b['sha256'],q['sha256'])
        self.assertFalse(b['task_closed'])
        self.assertEqual(b['source_ack'],'not_sent')

    def test_no_inline_write_results_or_false_custody(self):
        for bad in ({'inserted':True},{'operation':'seal'},{'independent_custody':True},{'task_closed':0}):
            with self.assertRaises(Hold):
                m.transfer(self.store,dict(fixture(),**bad),trusted_source='dot')
        self.assertEqual(self.store.checkpoint()['generation'],0)

    def test_mismatched_mapping_and_bytes_fail_closed(self):
        good=fixture()
        for bad in ({'archive_hex':'00'*good['size']},{'archive_sha256':'0'*64},
                    {'mapping':dict(good['mapping'],task_id='other')}):
            with self.assertRaises(Hold):
                m.transfer(self.store,dict(good,**bad),trusted_source='dot')
        self.assertEqual(self.store.checkpoint()['generation'],0)

    def test_semantically_equal_but_different_fixture_bytes_rejected(self):
        q=fixture()
        raw=(q['original_text']+' ').encode()
        h=sha256(raw).hexdigest()
        with self.assertRaises(Hold):
            m.transfer(self.store,dict(q,original_text=raw.decode(),size=len(raw),
                       sha256=h,archive_sha256=h,archive_hex=raw.hex().upper(),
                       mapping=dict(q['mapping'],blob_sha256=h)),trusted_source='dot')
        self.assertEqual(self.store.checkpoint()['generation'],0)

    def test_ambiguous_surface_rejected(self):
        with self.assertRaises(Hold):
            m.transfer(self.store,fixture(),trusted_source='unknown')
        self.assertEqual(self.store.checkpoint()['generation'],0)

if __name__=='__main__':
 unittest.main()
