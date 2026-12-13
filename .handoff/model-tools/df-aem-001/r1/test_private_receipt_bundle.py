from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from storage import Hold, Store
import receipt_capture as rc
import receipt_snapshot as rs
import private_receipt_bundle as bundle


class BackupContainerTests(unittest.TestCase):
    def test_private_transfer_and_fresh_restore(self):
        with TemporaryDirectory() as root:
            d=Path(root); store=Store.create(d/'store')
            grant=('DF','T1','subagent','stream')
            m=dict(project='DF',task='T1',source='subagent',stream_id='stream',
                   event_id='evt',part_id='file',kind='original_file')
            raw=b'\x00\xff'
            rc.capture(store,m,raw,trusted_grant=grant,complete=True)
            pin=rs.checkpoint(store)
            container=d/'container.json'
            result=bundle.pack(store,container,latest=pin)
            returned=d/'copy.json'
            returned.write_bytes(container.read_bytes())
            restored=bundle.restore(returned,d/'new',expected_sha256=result['sha256'],latest=pin)
            self.assertEqual(rc.readback(restored,m,trusted_grant=grant)[1],raw)
            self.assertEqual(result['tier'],'private')
            with self.assertRaises(FileExistsError):
                bundle.pack(store,container,latest=pin)
            with self.assertRaises(Hold):
                bundle.restore(returned,d/'bad-pin',expected_sha256='0'*64,latest=pin)
            self.assertFalse((d/'bad-pin').exists())
            with self.assertRaises(Hold):
                bundle.restore(returned,d/'bad-latest',expected_sha256=result['sha256'],
                               latest=dict(pin,head='0'*64))
            self.assertFalse((d/'bad-latest').exists())

    def test_reject_noncanonical_even_when_digest_matches(self):
        with TemporaryDirectory() as root:
            d=Path(root)
            for index,data in enumerate([b'{}',b'[{}]',b'{"database":"AA==","schema":"aem.private-receipt-backup.v1"}', b'{bad']):
                p=d/f'input-{index}';p.write_bytes(data);out=d/f'out-{index}'
                with self.assertRaises(Hold):
                    bundle.restore(p,out,expected_sha256=sha256(data).hexdigest(),latest={})
                self.assertFalse(out.exists())


if __name__ == '__main__':
    unittest.main()
