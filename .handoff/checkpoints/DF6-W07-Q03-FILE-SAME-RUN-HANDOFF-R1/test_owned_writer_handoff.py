"""Offline ownership/ordering unit tests, not native custody evidence."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Barrier
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

from file_workflow_r1 import Custody, Hold, observe_custody, provision_empty, publish_once
from owned_writer_handoff import _OwnedOnce


class WriterHandoffTests(TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.journal = Path(folder) / "test.sqlite"
        provision_empty(self.journal, "custody")
        self.raw = b"fixed synthetic receipt"
        pin = lambda value: sha256(value).digest()
        self.binding = Custody(pin(b"attempt"), pin(b"generation"), pin(b"object"),
                               pin(self.raw), pin(b"writer"), pin(b"reader"))
        self.artifact = SimpleNamespace()
        self.calls = []

    def writer(self, state=2, close=True, error=False):
        def close_handle(handle):
            self.calls.append(("close", handle))
            return close
        def publish(journal, b, a, h, raw):
            self.assertIs(a, self.artifact)
            def seal(_binding,_raw):
                self.assertEqual(observe_custody(journal,b.attempt)[0], "INTENT")
                self.calls.append(("native_seal",h))
                if error:
                    raise OSError("fixture write uncertain")
                return state
            return publish_once(journal,b,raw,seal)
        return _OwnedOnce(123,close_handle,publish)

    def run_owned(self, owned, raw=None):
        return owned.flush_and_close(self.journal,self.binding,self.artifact,
                                     self.raw if raw is None else raw)

    def test_flush_returns_after_close(self):
        owned=self.writer()
        receipt=self.run_owned(owned)
        self.assertEqual(self.calls,[("native_seal",123),("close",123)])
        self.assertEqual(receipt.disposition,"FLUSHED_CLOSED_LOCAL_ONLY")
        self.assertEqual(receipt.receipt_object_pin,self.binding.object_pin)
        self.assertEqual(observe_custody(self.journal,self.binding.attempt)[0],"FLUSHED_NOT_PUBLISHED")
        with self.assertRaisesRegex(Hold,"ALREADY_CONSUMED"):
            self.run_owned(owned)
        self.assertEqual(len(self.calls),2)

    def test_close_failure_no_handoff_no_retry(self):
        owned=self.writer(close=False)
        with self.assertRaisesRegex(Hold,"WRITER_CLOSE_UNKNOWN"):
            self.run_owned(owned)
        self.assertEqual(observe_custody(self.journal,self.binding.attempt)[0],"FLUSHED_NOT_PUBLISHED")
        with self.assertRaisesRegex(Hold,"ALREADY_CONSUMED"):
            owned.abandon()
        self.assertEqual(self.calls,[("native_seal",123),("close",123)])

    def test_ambiguous_write_closes_without_handoff(self):
        with self.assertRaisesRegex(Hold,"WRITER_UNKNOWN"):
            self.run_owned(self.writer(error=True))
        self.assertEqual(self.calls,[("native_seal",123),("close",123)])
        self.assertEqual(observe_custody(self.journal,self.binding.attempt)[0],"UNKNOWN")

    def test_native_refusal_closes_without_handoff(self):
        with self.assertRaisesRegex(Hold,"NO_CLEAN_FLUSH"):
            self.run_owned(self.writer(state=0))
        self.assertEqual(self.calls,[("native_seal",123),("close",123)])
        self.assertEqual(observe_custody(self.journal,self.binding.attempt)[0],"REFUSED_NO_WRITE")

    def test_rejected_input_still_closes_without_write(self):
        with self.assertRaisesRegex(Hold,"WRONG_PAYLOAD"):
            self.run_owned(self.writer(),b"wrong")
        self.assertEqual(self.calls,[("close",123)])
        self.assertIsNone(observe_custody(self.journal,self.binding.attempt))

    def test_abandon_closes_once_without_write(self):
        owned=self.writer()
        owned.abandon()
        self.assertEqual(self.calls,[("close",123)])
        with self.assertRaisesRegex(Hold,"ALREADY_CONSUMED"):
            self.run_owned(owned)
        self.assertIsNone(observe_custody(self.journal,self.binding.attempt))

    def test_concurrent_handle_claim_has_one_winner(self):
        owned=self.writer()
        ready=Barrier(2)
        def abandon():
            ready.wait(timeout=4)
            try:
                owned.abandon()
                return "closed"
            except Hold as exc:
                return str(exc)
        with ThreadPoolExecutor(max_workers=2) as pool:
            left=pool.submit(abandon)
            right=pool.submit(abandon)
            self.assertCountEqual([left.result(timeout=5),right.result(timeout=5)],
                                  ["closed","OWNED_RECEIPT_WRITER_ALREADY_CONSUMED"])
        self.assertEqual(self.calls,[("close",123)])
