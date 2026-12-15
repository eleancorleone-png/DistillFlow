"""Actual Windows FILE reads; no model dispatch."""
from dataclasses import replace
import os
import unittest
import test_cross_turn as fixture
from distillflow.retained_dependency_index import enroll_dependencies, prepare_indexed
from distillflow.turn_reuse import Hold


@unittest.skipUnless(os.name == "nt", "Native FILE")
class ColdDependencyTests(unittest.TestCase):
    setUp = fixture.CrossTurnTests.setUp
    entry = fixture.CrossTurnTests.entry
    session = fixture.CrossTurnTests.session

    def run_index(self, session, index, **kw):
        p, labels = session
        return prepare_indexed(p, index=index, retained_index_sha256=index.sha256,
            allowed=labels, roots=(("app.py", "solve"),), task="Return JSON for solve(3).", **kw)

    def test_cold_prunes_one_native_custody_read_and_preserves_wire(self):
        enrollment, labels = self.session(store=False)
        index = enroll_dependencies(enrollment, allowed=labels)
        cold, _ = self.session(store=False)
        selected = self.run_index((cold, labels), index)
        legacy = fixture.CrossTurnTests.plan(self.session(store=False))
        self.assertEqual(index.enrollment_reads, 3)
        self.assertEqual(selected.preview.custody_reads, 2)
        self.assertLess(selected.preview.custody_bytes, legacy.preview.custody_bytes)
        self.assertEqual(legacy.preview.custody_reads, 3)
        self.assertEqual(selected.preview.request_sha256, legacy.preview.request_sha256)

    def test_unrelated_dynamic_body_preindexed_keeps_full_fallback(self):
        unsafe = self.entry("notes.py", b"NOTE = eval('1')\n")
        entries = (self.app, self.fee, unsafe)
        enrollment, labels = self.session(entries, store=False)
        index = enroll_dependencies(enrollment, allowed=labels)
        cold, _ = self.session(entries, store=False)
        result = self.run_index((cold, labels), index)
        legacy = fixture.CrossTurnTests.plan(self.session(entries, store=False))
        self.assertEqual(result.preview.fallback_reason, legacy.preview.fallback_reason)
        self.assertIsNotNone(result.preview.fallback_reason)
        self.assertEqual(result.preview.custody_reads, 3)
        self.assertEqual(result.preview.request_sha256, legacy.preview.request_sha256)

    def test_changed_catalog_rejected_before_custody_read(self):
        enrollment, labels = self.session(store=False)
        index = enroll_dependencies(enrollment, allowed=labels)
        same, _ = self.session(store=False)
        with self.assertRaisesRegex(Hold, "INDEX_PIN_MISMATCH"):
            self.run_index((same, labels), replace(index))
        self.assertEqual(same._source.custody_reads, 0)
        changed = self.entry("fee.py", b"PRICE = 70\n")
        cold, _ = self.session((self.app, changed, self.notes), store=False)
        with self.assertRaisesRegex(Hold, "INDEX_CATALOG_MISMATCH"):
            self.run_index((cold, labels), index)
        self.assertEqual(cold._source.custody_reads, 0)
        self.authority.revoke()
        with self.assertRaisesRegex(Hold, "CURRENT_READ_NOT_AUTHORIZED"):
            self.run_index((cold, labels), index)
        self.assertEqual(cold._source.custody_reads, 0)