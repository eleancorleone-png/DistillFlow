import unittest
from dataclasses import replace
from original_witness import Binding, EffectObservation, Read, Row, Scope, verdict


SCOPE = Scope("fixture-store-A", "ledger-A", "snapshot-7", "effect-slot-9")
# Exact original includes space and newline. Digest independently pinned below.
ORIGINAL = b'{"x": 1}\n'
PIN = Binding(SCOPE, "synthetic-writer", "synthetic-observer", "original-attempt",
              "request-1", "row-1", 9,
              "936353965b4ba9180e3acb781d81aa634390ac95fd2874a9cbc4c4846b49fbd4", "fixture-effect-oracle")
ROW = Row(SCOPE, PIN.writer, PIN.attempt, PIN.request, PIN.row_id, ORIGINAL, "ORIGINAL")
READ = Read(SCOPE, PIN.observer, "observer", "read_only_active",
            True, True, "whole_effect_slot", (ROW,),
            EffectObservation(SCOPE, PIN.effect_observation_source, 1))


class FixtureTests(unittest.TestCase):
    def test_match(self):
        self.assertEqual(verdict(PIN, READ), "SYNTHETIC_WITNESS_MATCH")

    def test_equal_bytes_wrong_source(self):
        wrong = replace(SCOPE, source="fixture-store-B")
        self.assertEqual(verdict(PIN, replace(READ, scope=wrong)),
                         "HOLD_SCOPE")
        self.assertEqual(verdict(PIN, replace(READ, rows=(replace(ROW, scope=wrong),))),
                         "HOLD_BINDING")

    def test_duplicate_across_request_keys(self):
        duplicate = replace(ROW, request="request-2", attempt="attempt-2",
                            row_id="row-2")
        self.assertEqual(verdict(PIN, replace(READ, rows=(ROW, duplicate))),
                         "HOLD_RECEIPT_CARDINALITY")

    def test_incomplete_query(self):
        self.assertEqual(verdict(PIN, replace(READ, complete=False)), "HOLD_QUERY")
        self.assertEqual(verdict(PIN, replace(READ, query_kind="request_key")), "HOLD_QUERY")

    def test_observer_cannot_be_writer(self):
        self.assertEqual(verdict(replace(PIN, observer=PIN.writer),
                                 replace(READ, observer=PIN.writer)), "HOLD_ROLE")

    def test_revoked_read(self):
        self.assertEqual(verdict(PIN, replace(READ, permission="revoked")),
                         "HOLD_READ_UNAVAILABLE")

    def test_unavailable_read(self):
        self.assertEqual(verdict(PIN, replace(READ, available=False)),
                         "HOLD_READ_UNAVAILABLE")

    def test_same_json_different_bytes(self):
        for substitute in (b'{"x":1} \n', b'{"x":1}'):
            with self.subTest(substitute=substitute):
                self.assertEqual(verdict(PIN, replace(READ, rows=(
                    replace(ROW, original_bytes=substitute),))), "HOLD_ORIGINAL_BYTES")

    def test_wrong_original_attempt(self):
        self.assertEqual(verdict(PIN, replace(READ, rows=(
            replace(ROW, attempt="other-attempt"),))), "HOLD_BINDING")

    def test_empty_effect_slot(self):
        self.assertEqual(verdict(PIN, replace(READ, rows=())), "HOLD_RECEIPT_CARDINALITY")

    def test_effect_observation_missing_or_wrong_source(self):
        for effect in (None, replace(READ.effect, source=SCOPE.source),
                       replace(READ.effect, scope=replace(SCOPE, effect_slot="wrong"))):
            with self.subTest(effect=effect):
                self.assertEqual(verdict(PIN, replace(READ, effect=effect)),
                                 "HOLD_EFFECT_OBSERVATION")

    def test_independent_count_disagrees_with_single_receipt(self):
        for count in (None, True, False, 0, 2, "1", 1.0, -1):
            with self.subTest(count=count):
                self.assertEqual(verdict(PIN, replace(READ, effect=replace(
                    READ.effect, count=count))), "HOLD_EFFECT_COUNT")

    def test_equal_bytes_derived_custody(self):
        for custody in ("DERIVED", "", None):
            with self.subTest(custody=custody):
                self.assertEqual(verdict(PIN, replace(READ, rows=(replace(
                    ROW, custody=custody),))), "HOLD_CUSTODY")
