"""One closed, synthetic check from Dot/subagent completion to fresh restore."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from dot_receipt_adapter import Delivery, DotReceiptAdapter, Part, Receipt
from car_receipt_adapter import deliver_one
from test_car_receipt_adapter import Fixture, GRANT, META, RAW
import receipt_capture
import receipt_snapshot
from storage import Store, Hold


class _RegisteredProducer:
    def __init__(self, grant, event_id, parts):
        self.grant, self.event_id, self.parts = grant, event_id, parts

    def describe(self, grant, event):
        if (grant, event) != (self.grant, self.event_id):
            raise Hold('UNREGISTERED_DELIVERY')
        parts = tuple(Part(name, kind, len(raw), sha256(raw).hexdigest())
                      for name, (kind, raw) in self.parts.items())
        return Receipt(grant, event, parts, True, True)

    def read(self, grant, event, part_id, byte_limit):
        if (grant, event) != (self.grant, self.event_id):
            raise Hold('UNREGISTERED_DELIVERY')
        kind, raw = self.parts[part_id]
        if len(raw) > byte_limit:
            raise Hold('SOURCE_TOO_LARGE')
        return Delivery(grant, event, part_id, kind, True,
                        raw if kind == 'original_file' else raw.decode('utf-8'))


class AutomaticReceiptRoundtrip(unittest.TestCase):
    def test_two_producers_private_checkpoint_and_fresh_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            live = Store.create(root / 'live')
            producers = []
            for src, kind in [('dot','source_text'),('subagent','native_result_text')]:
                grant = ('AEM','R2-SYNTHETIC',src,f'{src}-stream')
                producer = _RegisteredProducer(grant, 'one-completion', {
                    'body': (kind, f'{src} 原文\r\n'.encode('utf-8')),
                    'attachment-1': ('original_file', b'\xff\x00\r\n')})
                ack = DotReceiptAdapter(live, producer, grant).on_event(producer.event_id)
                self.assertEqual(ack['readback'], 'verified_local')
                self.assertEqual(len(ack['capture_ids']), 2)
                self.assertFalse(ack['task_closed'])
                producers.append((producer, ack))
            upstream = Fixture(root / 'car-outbox.sqlite')
            car_ack = deliver_one(live, upstream, trusted_grant=GRANT)
            self.assertEqual(car_ack['source_ack'], 'verified_source_readback')
            self.assertTrue(car_ack['inserted'])
            self.assertEqual(upstream.calls, 1)
            current = receipt_snapshot.checkpoint(live)
            receipt_snapshot.backup(live, root / 'backup', latest=current)
            restored = receipt_snapshot.restore(root / 'backup', root / 'fresh', latest=current)
            self.assertEqual(receipt_snapshot.verify(restored, latest=current), current)
            repeated = deliver_one(restored, upstream, trusted_grant=GRANT)
            self.assertEqual(repeated, dict(car_ack, inserted=False))
            self.assertEqual(upstream.calls, 1)
            self.assertEqual(receipt_capture.readback(restored, META, trusted_grant=GRANT)[1], RAW)
            for producer, expected in producers:
                grant, event = producer.grant, producer.event_id
                self.assertEqual(DotReceiptAdapter(restored, producer, grant).reconcile(event), expected)
                for part, (kind, raw) in producer.parts.items():
                    meta = dict(zip(('project','task','source','stream_id'), grant),
                                event_id=event, part_id=part, kind=kind)
                    manifest, body = receipt_capture.readback(restored, meta, trusted_grant=grant)
                    self.assertEqual(body, raw)
                    with self.assertRaises(Hold):
                        restored.public_bytes(manifest['sha256'], manifest['size'])

if __name__ == '__main__':
    unittest.main()

