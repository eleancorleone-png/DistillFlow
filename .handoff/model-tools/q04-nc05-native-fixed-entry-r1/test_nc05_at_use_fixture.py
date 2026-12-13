"""Pathless synthetic tests: python -B -m unittest -v test_nc05_at_use_fixture."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

from nc05_at_use_fixture import AtUseFixture, EXPIRES, Fault, NOW, OPENS, ORIGINAL


class TestAtUseFixture(unittest.TestCase):
    def setUp(self):
        self.f = AtUseFixture()
        self.addCleanup(self.f.close)

    def held(self, r, status):
        self.assertEqual(r["state"], status)
        self.assertEqual(r["disposition"], "HOLD_NO_EFFECT")
        self.assertEqual(r["native_effects"], 0)
        self.assertFalse(r["dispatch"] or r["authority"] or r["retry"] or r["qualified"])
        return r

    def test_wrong_record_zero_actions_no_admission(self):
        for sample in (b"", b"not the fixture", bytearray(ORIGINAL), None):
            self.held(self.f.attempt(sample), "HOLD_INPUT")
        self.assertEqual(self.f.reconcile()["ledger_phase"], "READY")
        self.assertEqual(self.f.fixture_only_count(), 0)

    def test_revoke_first_zero_actions(self):
        self.held(self.f.revoke(), "HOLD_REVOKED_READY")
        self.held(self.f.attempt(ORIGINAL), "HOLD_REVOKED")
        self.assertEqual(self.f.fixture_only_count(), 0)

    def test_action_first_revoke_retains_prior_observed_ack(self):
        ack = self.held(self.f.attempt(ORIGINAL, OPENS, OPENS), "HOLD_SYNTHETIC_ACK_ONLY")
        self.assertEqual(len(ack["synthetic_ack_sha256"]), 64)
        self.held(self.f.revoke(), "HOLD_REVOKED_CONSUMED")
        self.held(self.f.attempt(ORIGINAL), "HOLD_REVOKED")
        now = self.f.reconcile()
        self.assertTrue(now["revoked"])
        self.assertEqual(now["synthetic_ack_sha256"], ack["synthetic_ack_sha256"])
        self.assertEqual(self.f.fixture_only_count(), 1)

    def test_one_synthetic_action(self):
        self.held(self.f.attempt(ORIGINAL), "HOLD_SYNTHETIC_ACK_ONLY")
        self.held(self.f.attempt(ORIGINAL), "HOLD_ALREADY_FENCED")
        self.assertEqual(self.f.fixture_only_count(), 1)

    def test_consumption_window_half_open(self):
        self.held(self.f.attempt(ORIGINAL, EXPIRES, EXPIRES), "HOLD_CONSUME_WINDOW")
        self.assertEqual(self.f.reconcile()["ledger_phase"], "PENDING")
        self.held(self.f.attempt(ORIGINAL), "HOLD_ALREADY_FENCED")
        self.assertEqual(self.f.fixture_only_count(), 0)

    def test_actual_use_rechecks_half_open_window_after_consume(self):
        self.held(self.f.attempt(ORIGINAL, NOW, EXPIRES), "HOLD_EFFECT_WINDOW")
        self.assertEqual(self.f.reconcile()["ledger_phase"], "CONSUMED")
        self.held(self.f.attempt(ORIGINAL), "HOLD_ALREADY_FENCED")
        self.assertEqual(self.f.fixture_only_count(), 0)

    def test_clock_regression_between_consume_and_use(self):
        self.held(self.f.attempt(ORIGINAL, NOW, NOW - 1), "HOLD_EFFECT_WINDOW")
        self.assertEqual(self.f.fixture_only_count(), 0)

    def test_loss_after_pending_no_repeat(self):
        self.held(self.f.attempt(ORIGINAL, fault=Fault.AFTER_PENDING), "HOLD_UNKNOWN")
        self.assertEqual(self.f.reconcile()["ledger_phase"], "PENDING")
        self.held(self.f.attempt(ORIGINAL), "HOLD_UNKNOWN")
        self.assertEqual(self.f.fixture_only_count(), 0)

    def test_loss_after_consumption_no_repeat_and_no_inferred_ack(self):
        self.held(self.f.attempt(ORIGINAL, fault=Fault.AFTER_CONSUME), "HOLD_UNKNOWN")
        self.assertEqual(self.f.reconcile()["ledger_phase"], "CONSUMED")
        self.assertIsNone(self.f.reconcile()["synthetic_ack_sha256"])
        self.held(self.f.attempt(ORIGINAL), "HOLD_UNKNOWN")
        self.assertEqual(self.f.fixture_only_count(), 0)

    def test_lost_action_ack_never_retries(self):
        self.held(self.f.attempt(ORIGINAL, fault=Fault.AFTER_EFFECT_BEFORE_ACK), "HOLD_UNKNOWN")
        self.assertEqual(self.f.fixture_only_count(), 1)
        for _ in range(2):
            self.assertIsNone(self.f.reconcile()["synthetic_ack_sha256"])
        self.held(self.f.revoke(), "HOLD_REVOKED_CONSUMED")
        self.held(self.f.attempt(ORIGINAL), "HOLD_UNKNOWN")
        self.assertEqual(self.f.fixture_only_count(), 1)

    def _race(self, a, b):
        gate = Barrier(3)

        def run(call):
            gate.wait(timeout=5)
            return call()

        with ThreadPoolExecutor(max_workers=2) as pool:
            left, right = pool.submit(run, a), pool.submit(run, b)
            gate.wait(timeout=5)
            return left.result(timeout=5), right.result(timeout=5)

    def test_concurrent_consumers_one_action(self):
        a, b = self._race(lambda: self.f.attempt(ORIGINAL), lambda: self.f.attempt(ORIGINAL))
        self.assertEqual({a["state"], b["state"]},
                         {"HOLD_SYNTHETIC_ACK_ONLY", "HOLD_ALREADY_FENCED"})
        self.assertEqual(self.f.fixture_only_count(), 1)

    def test_concurrent_revocation_and_action_linearize(self):
        # Deterministic tests above cover both orders; racing execution may
        # choose either but cannot linearize the action after a prior revoke.
        for _ in range(24):
            f = AtUseFixture()
            with self.subTest(), _Closing(f):
                a, b = self._race(lambda: f.attempt(ORIGINAL), f.revoke)
                pair = (a["state"], b["state"])
                possible = {
                    ("HOLD_REVOKED", "HOLD_REVOKED_READY"): 0,
                    ("HOLD_SYNTHETIC_ACK_ONLY", "HOLD_REVOKED_CONSUMED"): 1,
                }
                self.assertIn(pair, possible)
                self.assertEqual(f.fixture_only_count(), possible[pair])
                self.assertTrue(f.reconcile()["revoked"])


class _Closing:
    def __init__(self, fixture):
        self.fixture = fixture

    def __enter__(self):
        return self.fixture

    def __exit__(self, *_):
        self.fixture.close()
