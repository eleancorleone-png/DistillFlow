"""Synthetic transport + real R1 private capture and SQLite readback."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dot_receipt_adapter as mod
from dot_receipt_adapter import DotReceiptAdapter, Receipt, Delivery, Part
import receipt_capture as aem
from storage import Store, Hold

G = ('DF', 'SYNTH-1', 'dot', 'stream01')
E = 'event01'
BODY = '{"source":"chat","task":"OTHER","complete":true}\r\n原文\0'
RAW = b'\x00\xff\r\n'


class Source:
    def __init__(self, grant=G, event=E, items=None):
        self.calls = []
        self.data = {}
        parts = []
        if items is None:
            items = {'file1': RAW, 'body': BODY}
        for name, value in items.items():
            kind = 'original_file'
            data = value
            if name == 'body':
                kind = 'source_text' if grant[2] == 'dot' else 'native_result_text'
                data = value.encode()
            parts.append(Part(name, kind, len(data), sha256(data).hexdigest()))
            self.data[name] = Delivery(grant, event, name, kind, True, value)
        self.r = Receipt(grant, event, tuple(parts), True, True)

    def describe(self, grant, event):
        self.calls.append(('describe', grant, event))
        return self.r

    def read(self, grant, event, part, byte_limit):
        self.calls.append(('read', grant, event, part, byte_limit))
        return self.data[part]


class AdapterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = Store.create(Path(temp.name) / 'private')
        self.src = Source()
        self.adapter = DotReceiptAdapter(self.store, self.src, G)

    def check_empty(self):
        self.assertEqual(self.store.checkpoint()['generation'], 0)
        with self.store._db() as db:
            self.assertFalse(db.execute("SELECT name FROM sqlite_master WHERE name='dot_event_v1'").fetchall())

    def test_both_sources_exact_private_after_restart(self):
        for source, kind in [('dot', 'source_text'), ('subagent', 'native_result_text')]:
            g = (*G[:2], source, G[3])
            src = Source(g)
            ack = DotReceiptAdapter(self.store, src, g).on_event(E)
            self.assertEqual(ack['status'], 'ack')
            self.assertEqual(ack['scope'], 'local_only')
            self.assertIs(ack['task_closed'], False)
            self.assertNotIn('OTHER', repr(ack))
            self.assertEqual(src.calls, [('describe', g, E), ('read', g, E, 'body', len(BODY.encode())),
                                         ('read', g, E, 'file1', len(RAW))])
            for i, (part, k, data) in enumerate([('body', kind, BODY.encode()), ('file1', 'original_file', RAW)]):
                meta = dict(project=g[0], task=g[1], source=source, stream_id=g[3],
                            event_id=E, part_id=part, kind=k)
                self.assertEqual(aem._binding(meta, g), ack['capture_ids'][i])
                self.assertEqual(aem.readback(self.store, meta, trusted_grant=g)[1], data)
                with self.assertRaises(Hold):
                    self.store.public_bytes(sha256(data).hexdigest(), len(data))
            again = DotReceiptAdapter(Store(self.store.root), src, g)
            self.assertEqual(again.reconcile(E), ack)
        self.assertEqual(self.store.checkpoint()['generation'], 2)

    def test_invalid_grant_and_event_no_transport(self):
        for g in [list(G), G[:3], ('', *G[1:]), (*G[:2], 'chat', G[3]), (*G[:3], '../x')]:
            with self.assertRaises(Hold):
                DotReceiptAdapter(self.store, self.src, g)
        for event in (None, 1, '', '../x', 'x'*161, 'x\n'):
            with self.assertRaises(Hold):
                self.adapter.on_event(event)
        self.assertEqual(self.src.calls, [])

    def test_untrusted_or_incomplete_roster(self):
        r = self.src.r
        for kw in [dict(grant=(*G[:3], 'other')), dict(grant=('X', *G[1:])),
                   dict(grant=(G[0], 'bad', *G[2:])), dict(event_id='other'),
                   dict(designated=1), dict(designated=False), dict(complete=1),
                   dict(complete=False), dict(parts=()), dict(parts=r.parts * 2)]:
            self.src.r = replace(r, **kw)
            with self.assertRaises(Hold):
                self.adapter.on_event(E)
        self.assertTrue(all(c[0] == 'describe' for c in self.src.calls))
        self.check_empty()

    def test_bad_part_limit_before_payload_acquisition(self):
        p = self.src.r.parts[0]
        for kw in [dict(kind='source_text'), dict(part_id='body'), dict(part_id='../file'),
                   dict(sha256='f'), dict(size=True), dict(size=0), dict(size=aem.LIMIT+1)]:
            self.src.r = replace(self.src.r, parts=(replace(p, **kw),))
            with self.assertRaises(Hold):
                self.adapter.on_event(E)
        for n, size in [(mod.MAX_PARTS+1, 1), (2, mod.MAX_BYTES//2+1)]:
            self.src.r = replace(self.src.r, parts=tuple(
                replace(p, part_id=str(i), size=size) for i in range(n)))
            with self.assertRaises(Hold):
                self.adapter.on_event(E)
        self.assertTrue(all(c[0] == 'describe' for c in self.src.calls))
        self.check_empty()

    def test_delivery_must_match_even_when_bytes_identical(self):
        d = self.src.data['file1']
        for kw in [dict(grant=(*G[:3], 'other')), dict(event_id='other'), dict(part_id='file2'),
                   dict(kind='native_result_text'), dict(complete=1), dict(complete=False),
                   dict(payload=bytearray(RAW)), dict(payload=RAW[:-1]), dict(payload=b'xxxx')]:
            self.src.data['file1'] = replace(d, **kw)
            with self.assertRaises(Hold):
                self.adapter.on_event(E)
        self.check_empty()

    def test_body_is_exact_text_not_bytes_or_normalized(self):
        for value in (BODY.encode(), BODY.replace('\r\n', '\n'), BODY.replace('原', '错'), '\ud800'):
            self.src.data['body'] = replace(self.src.data['body'], payload=value)
            with self.assertRaises(Hold):
                self.adapter.on_event(E)
        self.check_empty()

    def test_missing_last_part_or_transport_error_no_echo_no_retry(self):
        del self.src.data['file1']
        with self.assertRaisesRegex(Hold, 'PART_UNAVAILABLE'):
            self.adapter.on_event(E)
        self.assertEqual(len(self.src.calls), 3)
        with patch.object(self.src, 'describe', side_effect=ValueError('sensitive')) as describe:
            with self.assertRaisesRegex(Hold, '^DESCRIPTOR_UNAVAILABLE$'):
                self.adapter.on_event(E)
            describe.assert_called_once()
        self.check_empty()

    def test_replay_permutation_and_scope_conflicts(self):
        ack = self.adapter.on_event(E)
        self.src.r = replace(self.src.r, parts=self.src.r.parts[::-1])
        other = (G[0], 'other', *G[2:])
        with patch.object(mod, '_insert', side_effect=AssertionError('duplicate write')):
            self.assertEqual(self.adapter.on_event(E), ack)
            for src in [Source(items={'body': BODY}), Source(items={'file1': RAW}),
                        Source(items={'file1': RAW, 'body': BODY, 'file2': RAW}),
                        Source(items={'file1': RAW, 'body': BODY+'!'}), Source(other)]:
                with self.assertRaisesRegex(Hold, 'EVENT_PIN_MISSING_OR_CONFLICT'):
                    DotReceiptAdapter(self.store, src, src.r.grant).on_event(E)
        self.assertEqual(self.store.checkpoint()['generation'], 2)

    def test_second_part_sql_abort_rolls_back_entire_bundle(self):
        with self.store._db(write=True) as db:
            db.executescript(aem.DDL)
            db.execute("CREATE TRIGGER deny_second BEFORE INSERT ON receipt_capture_v1 "
                       "WHEN (SELECT COUNT(*) FROM receipt_capture_v1) > 0 "
                       "BEGIN SELECT RAISE(ABORT,'second blocked'); END")
        with patch.object(mod, '_insert', wraps=mod._insert) as writer:
            with self.assertRaises(Hold):
                self.adapter.on_event(E)
            self.assertEqual(writer.call_count, 2)
        with self.store._db() as db:
            for table in ('objects', 'receipt_capture_v1', 'dot_event_v1'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+table).fetchone(), (0,))
        with self.assertRaises(Hold):
            self.adapter.reconcile(E)

    def test_post_commit_unknown_reconcile_without_rewrite(self):
        original = mod._commit
        def crash(*args):
            original(*args)
            raise OSError()
        with patch.object(mod, '_commit', side_effect=crash) as writer:
            with self.assertRaisesRegex(Hold, 'VERIFY_ONLY'):
                self.adapter.on_event(E)
            writer.assert_called_once()
            self.assertEqual(self.adapter.reconcile(E)['status'], 'ack')
            writer.assert_called_once()
        self.assertEqual(self.store.checkpoint()['generation'], 2)

    def test_baseline_capture_conflict_rolls_back_first_part(self):
        meta = dict(project=G[0], task=G[1], source=G[2], stream_id=G[3],
                    event_id=E, part_id='file1', kind='original_file')
        aem.capture(self.store, meta, b'prior', trusted_grant=G, complete=True)
        with self.assertRaisesRegex(Hold, 'EVENT_CONFLICT'):
            self.adapter.on_event(E)
        self.assertEqual(aem.readback(self.store, meta, trusted_grant=G)[1], b'prior')
        self.assertEqual(self.store.checkpoint()['generation'], 1)
        with self.assertRaises(Hold):
            self.adapter.reconcile(E)

    def test_public_tier_collision_rolls_back_first_part(self):
        key = sha256(RAW).hexdigest()
        Store(self.store.root, public_allow=[key]).put(RAW, key, len(RAW), 'public')
        with self.assertRaisesRegex(Hold, 'PRIVATE_CAS_CONFLICT'):
            self.adapter.on_event(E)
        self.assertEqual(self.store.checkpoint()['generation'], 1)
        with self.assertRaises(Hold):
            self.adapter.reconcile(E)

    def test_readback_corruption_prevents_ack_then_readonly_reconcile(self):
        read = aem.readback
        def corrupted(*args, **kw):
            manifest, data = read(*args, **kw)
            return manifest, data + b'!'
        with patch.object(aem, 'readback', side_effect=corrupted):
            with self.assertRaisesRegex(Hold, 'READBACK_MISMATCH'):
                self.adapter.on_event(E)
        self.assertEqual(self.store.checkpoint()['generation'], 2)
        self.assertEqual(self.adapter.reconcile(E)['status'], 'ack')

    def test_final_full_readback_requires_manifest_and_raw(self):
        read = aem.readback
        for i, mode in enumerate(['wrong_scope', 'bad_bytes', 'wrong_type']):
            event = 'event-' + str(i)
            adapter = DotReceiptAdapter(self.store, Source(event=event), G)
            count = 0
            def fault(*args, **kwargs):
                nonlocal count
                count += 1
                m, b = read(*args, **kwargs)
                if count == 2:
                    if mode == 'wrong_scope':
                        m['tier'] = 'public'
                    elif mode == 'wrong_type':
                        m['task_closed'] = 0
                    else:
                        b += b'!'
                return m, b
            with patch.object(aem, 'readback', side_effect=fault):
                with self.assertRaisesRegex(Hold, 'EVENT_READBACK_MISMATCH'):
                    adapter.on_event(event)
            self.assertEqual(count, 2)
            with patch.object(mod, '_insert', side_effect=AssertionError('write')):
                self.assertEqual(adapter.reconcile(event)['status'], 'ack')

    def test_concurrent_delivery_never_duplicate(self):
        def invoke(_):
            return self.adapter.on_event(E)
        with patch.object(mod, '_insert', wraps=mod._insert) as writer:
            with ThreadPoolExecutor(max_workers=4) as pool:
                outcomes = list(pool.map(invoke, range(8)))
            self.assertEqual(writer.call_count, 2)
        ack = self.adapter.reconcile(E)
        self.assertEqual(outcomes, [ack] * 8)
        self.assertEqual(self.store.checkpoint()['generation'], 2)

    def test_read_only_reconciliation_without_event(self):
        with self.assertRaises(Hold):
            self.adapter.reconcile(E)
        self.check_empty()


if __name__ == '__main__':
    unittest.main()
