"""Fixed arithmetic source and retained-shape tests, no live FILE or user data."""
from copy import deepcopy
import unittest
from unittest.mock import patch

from distillflow import patch_transaction as tx, pure_integer_data as data
from distillflow._ollama import InferenceError, digest, wire


class PinnedDataHalf(unittest.TestCase):
    def setup_fixture(self):
        f = tx._half_fixture()
        source, proposed = f["source_utf8"].encode(), f["candidate_utf8"].encode()
        binding = data.half_binding()
        intent = dict(
            profile=tx._PROFILE, fixture_profile=f["profile"], target=f["target"], symbol=f["symbol"],
            source_sha256=digest(source), candidate_sha256=digest(proposed), release=False,
            proposal_sha256=digest(tx._half_proposal()), policy_sha256=tx.policy_sha256(f["policy"]),
            case_count=2, transaction_id="public-043", root="fixture-root", source_root="fixture-source",
            source="fixture-source/logic.py", scope=f["profile"] + ":" + "0" * 64,
            pinned_data=binding)
        return f["policy"], source, proposed, intent

    def test_legacy_fixtures_unchanged_and_half_ids_not_generic(self):
        self.assertEqual([(v.actual, v.status) for v in data.review_fixture("scale")],
                         [(10, "matched"), (13, "mismatch")])
        self.assertEqual([(v.actual, v.status) for v in data.review_fixture("floor_shift")],
                         [(-3, "matched"), (-3, "mismatch"), (None, "rejected")])
        for role in ("half-original", "half-candidate"):
            with self.assertRaisesRegex(data.FixtureRejected, "unknown_fixture"):
                data.review_fixture(role)

    def test_mode_dispatch_has_no_worker_fallback(self):
        policy, original, candidate, intent = self.setup_fixture()
        with patch.object(tx, "run_policy", side_effect=AssertionError("forbidden legacy worker")) as old:
            before = tx._test_arm(original, policy, intent, baseline=True)
            after = tx._test_arm(candidate, policy, intent, baseline=False)
            with self.assertRaisesRegex(data.FixtureRejected, "half_source"):
                tx._test_arm(candidate, policy, intent, baseline=True)
            with self.assertRaisesRegex(data.FixtureRejected, "half_source"):
                tx._test_arm(original, policy, intent, baseline=False)
            old.assert_not_called()
        self.assertEqual([(v["observed"], v["status"]) for v in before["results"]],
                         [(2, "matched"), (2, "mismatch")])
        self.assertEqual([(v["observed"], v["status"]) for v in after["results"]],
                         [(2, "matched"), (3, "matched")])
        with patch.object(tx, "review_half_role", side_effect=AssertionError("readback re-evaluated")):
            self.assertTrue(tx._verdict(before, intent, baseline=True))
            self.assertTrue(tx._verdict(after, intent, baseline=False))

    def test_retained_record_disallows_policy_role_order_and_result_drift(self):
        policy, original, _, intent = self.setup_fixture()
        before = tx._test_arm(original, policy, intent, baseline=True)
        for update in (
                {"profile_sha256": "0" * 64}, {"policy_sha256": "0" * 64},
                {"mode": "LEGACY"}, {"role": "candidate"},
                {"results": list(reversed(before["results"]))}, {"passed": True}):
            with self.subTest(update=update), self.assertRaises(InferenceError):
                tx._verdict(dict(before, **update), intent, baseline=True)
        changed = deepcopy(intent)
        changed["pinned_data"]["profile_sha256"] = "0" * 64
        with self.assertRaisesRegex(InferenceError, "FIXTURE_INTENT"):
            tx._verdict(before, changed, baseline=True)

    def test_legacy_and_pinned_confirmation_domains_differ(self):
        _, _, _, intent = self.setup_fixture()
        old = {k: v for k, v in intent.items() if k != "pinned_data"}
        for purpose in ("apply-isolated", "test-before-and-after"):
            self.assertNotEqual(digest(wire([purpose, digest(wire(old))])),
                                digest(wire([purpose, digest(wire(intent))])))
