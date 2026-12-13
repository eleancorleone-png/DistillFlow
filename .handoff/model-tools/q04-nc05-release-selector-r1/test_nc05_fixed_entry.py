"""Synthetic only: python -B -m unittest -v test_nc05_fixed_entry."""
import contextlib
import io
import json
import sys
import unittest
from unittest.mock import patch

import nc05_fixed_entry as fixed


class TestNC05FixedEntry(unittest.TestCase):
    def setUp(self):
        self.fixture = fixed._fixture()

    def held(self, result, status):
        self.assertEqual(status, result["status"])
        self.assertEqual("HOLD_NO_EFFECT", result["disposition"])
        self.assertFalse(result["dispatch"])
        self.assertFalse(result["retry"])
        self.assertFalse(result["authorization_spent"])
        self.assertFalse(result["qualified"])
        self.assertEqual(0, result["native_effects"])
        return result

    def test_default_is_native_hold_before_selector_or_observer(self):
        with patch.object(fixed, "select", side_effect=AssertionError()), \
             patch.object(fixed, "pack_snapshot", side_effect=AssertionError()):
            self.held(fixed.fixed_entry(self.fixture[0]),
                      "HOLD_NO_TRUSTED_NATIVE_REGISTRATION_OR_GRANT")

    def test_each_missing_source(self):
        descriptor, registration, grant, snapshot = self.fixture[:4]
        for a, b in ((None, grant), (registration, None)):
            self.held(fixed.fixed_entry(descriptor, a, b, snapshot),
                      "HOLD_NO_TRUSTED_NATIVE_REGISTRATION_OR_GRANT")
        self.held(fixed.fixed_entry(descriptor, registration, grant), "HOLD_NO_OBSERVATION")

    def test_only_exact_fixture_with_no_grant_to_operate(self):
        result = self.held(fixed.fixed_entry(*self.fixture[:4]), "HOLD_SYNTHETIC_BRIDGE_ONLY")
        self.assertEqual(result, fixed.fixed_entry(*self.fixture[:4]))
        self.assertEqual(64, len(result["private_candidate_sha256"]))
        self.assertNotIn("snapshot_b64", result)
        self.assertNotIn("principal", result)

    def test_different_bytes_do_not_select_an_operation_or_reach_observer(self):
        for i in range(4):
            fields = list(self.fixture[:4])
            fields[i] += b" "
            with self.subTest(i=i), patch.object(fixed, "select", side_effect=AssertionError()):
                self.held(fixed.fixed_entry(*fields), "HOLD_OUTSIDE_FIXED_SYNTHETIC_SCOPE")

    def test_untrusted_text_and_wrong_record_order(self):
        a, b, c, d = self.fixture[:4]
        self.held(fixed.fixed_entry(a, c, b, d), "HOLD_OUTSIDE_FIXED_SYNTHETIC_SCOPE")
        self.held(fixed.fixed_entry("ordinary_account_fixture_label", b, c, d),
                  "HOLD_OUTSIDE_FIXED_SYNTHETIC_SCOPE")

    def test_each_adapter_failure_holds(self):
        with patch.object(fixed, "select", return_value={"descriptor": "rejected"}):
            self.held(fixed.fixed_entry(*self.fixture[:4]), "HOLD_DESCRIPTOR")
        with patch.object(fixed, "pack_snapshot", return_value=("HOLD_INPUT", None)):
            self.held(fixed.fixed_entry(*self.fixture[:4]), "HOLD_SNAPSHOT")

    def test_documented_cli_selfcheck_and_default(self):
        for args, status in ((["--synthetic-check"], "HOLD_SYNTHETIC_BRIDGE_ONLY"),
                             ([], "HOLD_NO_TRUSTED_NATIVE_REGISTRATION_OR_GRANT"),
                             (["not-a-known-mode"], "HOLD_NO_TRUSTED_NATIVE_REGISTRATION_OR_GRANT")):
            out = io.StringIO()
            with patch.object(sys, "argv", ["nc05_fixed_entry.py", *args]), \
                 patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(self.fixture[0]))), \
                 contextlib.redirect_stdout(out):
                self.assertEqual(fixed.main(), 2)
            self.held(json.loads(out.getvalue()), status)
