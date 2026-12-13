import hashlib
import json
import unittest
from q04_identity_protection_gate import REQUIRED, check

class GateTest(unittest.TestCase):
    def setUp(self):
        self.scope = "1" * 64
        self.records = {key: self.raw(key) for key in REQUIRED}

    def raw(self, key, **change):
        value = {"scope_sha256": self.scope, "check": key, "state": "verified",
                 "evidence_kind": "actual_native"}
        value.update(change)
        return json.dumps(value).encode()

    def pins(self):
        return {key: hashlib.sha256(raw).hexdigest()
                for key, raw in self.records.items()}

    def assert_hold(self, pins=None):
        result = check(self.scope, self.pins() if pins is None else pins, self.records)
        self.assertEqual(result, {"status": "HOLD", "authorized": False, "qualified": False})

    def test_exact_records_never_authorize(self):
        self.assertEqual(check(self.scope, self.pins(), self.records),
                         {"status": "MATCHES_INDEPENDENT_PINS_ONLY",
                          "authorized": False, "qualified": False})

    def test_each_fact_is_necessary(self):
        for key in sorted(REQUIRED):
            with self.subTest(key=key):
                saved = self.records.pop(key)
                self.assert_hold()
                self.records[key] = saved

    def test_same_account_is_insufficient(self):
        key = "observer_target_same_account_from_os"
        self.records = {key: self.records[key]}
        self.assert_hold()

    def test_cross_attempt_clip_does_not_join(self):
        key = "exact_held_process_primary_token_query_only"
        self.records[key] = self.raw(key, scope_sha256="2" * 64)
        self.assert_hold()

    def test_receipt_reassigned_to_wrong_requirement(self):
        key = "exact_held_process_primary_token_query_only"
        self.records[key] = self.raw("observer_target_same_account_from_os")
        self.assert_hold()

    def test_synthetic_is_not_native(self):
        key = "fresh_observation_at_named_gate"
        self.records[key] = self.raw(key, evidence_kind="synthetic")
        self.assert_hold()

    def test_preserves_unknown_and_failed(self):
        key = "observer_not_controlled_by_role"
        for state in ("unknown", "denied", "failed", True):
            with self.subTest(state=state):
                self.records[key] = self.raw(key, state=state)
                self.assert_hold()

    def test_pins_cannot_be_missing_or_different(self):
        self.assert_hold({})
        pins = self.pins()
        pins["fresh_observation_at_named_gate"] = "0" * 64
        self.assert_hold(pins)

    def test_invalid_encoding_duplicate_or_bloated(self):
        key = "fresh_observation_at_named_gate"
        for raw in (b"\xff", b" " * 4097, self.raw(key)[:-1] + b', "state":"verified"}'):
            with self.subTest(size=len(raw)):
                self.records[key] = raw
                self.assert_hold()

    def test_scope_must_be_out_of_band(self):
        self.assertEqual(check(None, self.pins(), self.records)["status"], "HOLD")
