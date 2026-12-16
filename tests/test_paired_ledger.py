"""Synthetic acceptance-readiness examples, not physical observations."""
from copy import deepcopy
import unittest

from distillflow.meter import IndependentCollector
from distillflow.paired_ledger import reconcile_pair
from distillflow.state import StateError, canonical, digest


ARMS = ("baseline", "candidate")
COORD = {"step": "open", "source": "approved_source", "revision": "revision1", "acl_epoch": 3}


class PairedLedgerTest(unittest.TestCase):
    def setUp(self):
        self.reg = {"profile": "DF.W07.PAIRED-REGISTRATION/1", "task": "public-fixture",
                    "pair": "p1", "contract": "physical_fixture_only", "arms": list(ARMS),
                    "fragments": [{"id": fid, **COORD, "span": span,
                                   "need_before": dict.fromkeys(ARMS, 5)}
                                  for fid, span in (("x", [0, 3]), ("y", [3, 5]))]}
        self.directory = {}
        self.custody = {"profile": "DF.W07.PAIRED-CUSTODY-INDEX/1", "arms": {},
                        "cut": "fixture-cut", "registration_sha256": digest(canonical(self.reg))}
        for arm, amount in zip(ARMS, (8, 5)):
            c = IndependentCollector(self.reg["task"], self.reg["pair"], arm, self.reg["contract"])
            event_id = "physical-" + arm
            event_hash = c.observe(event_id=event_id, action="send", span=[0, 5],
                                   tokens=amount, **COORD)
            result = c.seal()
            self.directory[arm] = result["directory"]
            self.custody["arms"][arm] = {
                "directory_sha256": result["directory_sha256"], "complete": True,
                "availability": [{"fragment_id": f, **COORD, "state": "AVAILABLE",
                                  "available_seq": 2} for f in ("x", "y")],
                "partitions": [{"event_id": event_id, "event_sha256": event_hash,
                                "allocations": [{"fragment_id": "x", "span": [0, 3], "tokens": 2},
                                                {"fragment_id": "y", "span": [3, 5], "tokens": amount - 2}]}],
            }

    def run_check(self, **kwargs):
        r = canonical(self.reg)
        s = canonical(self.custody)
        args = {"registration": r, "registration_sha256": digest(r), "custody": s,
                "custody_sha256": digest(s),
                "directories": {arm: canonical(d) for arm, d in self.directory.items()}}
        out = reconcile_pair(**(args | kwargs))
        self.assertFalse(out["comparison_eligible"])
        self.assertFalse(out["cut_freshness_verified"])
        self.assertFalse(out["capture_coverage_verified"])
        self.assertFalse(out["authority_proven"])
        self.assertFalse(out["formal_acceptance"])
        return out

    def rebind_fixture(self, arm):
        self.custody["arms"][arm]["directory_sha256"] = digest(canonical(self.directory[arm]))

    def test_fixed_collector_pair_and_fragment_partition(self):
        out = self.run_check()
        self.assertEqual(out["state"], "MATCHED_FOR_REVIEW_ONLY")
        self.assertEqual(out["matched_reported_totals_by_arm"]["baseline"]["send"], 8)
        self.assertEqual(out["matched_reported_totals_by_arm"]["candidate"]["send"], 5)
        self.assertIsNone(out["matched_reported_totals_by_arm"]["candidate"]["read"])

    def test_missing_directory_preserves_only_verified_arm(self):
        args = {"directories": {"baseline": canonical(self.directory["baseline"])}}
        out = self.run_check(**args)
        self.assertEqual(out["state"], "UNKNOWN")
        self.assertIsNone(out["known_physical_tokens_by_arm"]["candidate"])
        self.assertEqual(out["known_physical_tokens_by_arm"]["baseline"]["send"], 8)
        self.assertIsNone(out["matched_reported_totals_by_arm"])

    def test_tampered_pins_and_scope(self):
        self.assertEqual(self.run_check(custody_sha256="0"*64)["state"], "UNKNOWN")
        self.directory["candidate"]["scope"][0] = "other_task"
        self.rebind_fixture("candidate")
        self.assertIn("candidate:UNVERIFIED_DIRECTORY", self.run_check()["issues"])

    def test_independently_observed_denial_is_not_hidden_by_missing_meter(self):
        self.custody["arms"]["baseline"]["availability"][0].update(state="DENIED", available_seq=None)
        out = self.run_check(directories={})
        self.assertEqual(out["state"], "FAIL")
        self.assertIn("baseline:DENIED:x", out["observed_failures"])
        self.assertIsNone(out["matched_reported_totals_by_arm"])

    def test_late_is_distinct_from_stale_acl(self):
        self.custody["arms"]["baseline"]["availability"][0].update(available_seq=5)
        self.custody["arms"]["candidate"]["availability"][0].update(acl_epoch=2)
        out = self.run_check()
        self.assertEqual(out["observed_failures"], ["baseline:LATE:x"])
        self.assertIn("candidate:UNVERIFIED_FRAGMENT:x", out["issues"])

    def test_duplicate_and_overlapping_allocations_do_not_prove_improvement(self):
        arm = self.custody["arms"]["candidate"]
        arm["availability"].append(deepcopy(arm["availability"][0]))
        arm["partitions"][0]["allocations"][1]["span"] = [2, 5]
        out = self.run_check()
        self.assertEqual(out["state"], "UNKNOWN")
        self.assertIn("candidate:DUPLICATE_AVAILABILITY", out["issues"])
        self.assertIn("candidate:UNVERIFIED_PARTITION:physical-candidate", out["issues"])
        self.assertEqual(out["known_physical_tokens_by_arm"]["candidate"]["send"], 5)

    def test_fixed_collector_conflict_stays_unqualified(self):
        arm = "candidate"
        c = IndependentCollector(self.reg["task"], self.reg["pair"], arm, self.reg["contract"])
        args = dict(event_id="physical-candidate", action="send", span=[0, 5], **COORD)
        c.observe(tokens=5, **args)
        with self.assertRaises(StateError):
            c.observe(tokens=6, **args)
        self.directory[arm] = c.seal()["directory"]
        self.rebind_fixture(arm)
        out = self.run_check()
        self.assertIn("candidate:EVENT_CONFLICT", out["issues"])
        self.assertIsNone(out["known_physical_tokens_by_arm"]["candidate"])

    def test_cross_arm_event_duplicate_is_excluded_from_both_totals(self):
        evs = self.directory["candidate"]["events"]
        evs["physical-baseline"] = evs.pop("physical-candidate")
        evs["physical-baseline"]["event_id"] = "physical-baseline"
        self.rebind_fixture("candidate")
        out = self.run_check()
        self.assertIn("CROSS_ARM_EVENT_ID:physical-baseline", out["issues"])
        self.assertEqual(out["known_physical_tokens_by_arm"], dict.fromkeys(ARMS))
        self.assertIsNone(out["matched_reported_totals_by_arm"])

    def test_unknown_count_is_never_silent_zero(self):
        self.directory["candidate"]["events"]["physical-candidate"]["tokens"] = None
        self.rebind_fixture("candidate")
        out = self.run_check()
        self.assertIn("candidate:UNKNOWN_EVENT_TOKENS:physical-candidate", out["issues"])
        self.assertIsNone(out["known_physical_tokens_by_arm"]["candidate"])

    def test_empty_candidate_with_dependencies_cannot_report_zero_or_eligibility(self):
        arm = "candidate"
        self.directory[arm]["events"].clear()
        self.rebind_fixture(arm)
        self.custody["arms"][arm]["partitions"].clear()
        self.custody["arms"][arm]["complete"] = False
        self.assertIsNone(self.run_check()["matched_reported_totals_by_arm"])
        self.custody["arms"][arm]["complete"] = True
        out = self.run_check()
        self.assertEqual(out["state"], "MATCHED_FOR_REVIEW_ONLY")
        self.assertIsNone(out["matched_reported_totals_by_arm"][arm])
        self.assertFalse(out["comparison_eligible"])

    def test_packet_replayed_at_old_cut_cannot_establish_freshness(self):
        self.custody["cut"] = "old-recorded-cut"
        first = self.run_check()
        replay = self.run_check()
        self.assertEqual(first, replay)
        self.assertEqual(replay["state"], "MATCHED_FOR_REVIEW_ONLY")
        self.assertFalse(replay["cut_freshness_verified"])
        self.assertFalse(replay["comparison_eligible"])

    def test_explicit_zero_event_is_retained_only_as_reported_count(self):
        arm = "candidate"
        ev = self.directory[arm]["events"]["physical-candidate"]
        ev["tokens"] = 0
        self.rebind_fixture(arm)
        row = self.custody["arms"][arm]["partitions"][0]
        row["event_sha256"] = digest(canonical(ev))
        for fragment in row["allocations"]:
            fragment["tokens"] = 0
        out = self.run_check()
        self.assertEqual(out["matched_reported_totals_by_arm"][arm]["send"], 0)
        self.assertFalse(out["capture_coverage_verified"])
        self.assertFalse(out["comparison_eligible"])

    def test_even_pinned_duplicate_json_is_rejected(self):
        duplicate = b'{"task":"a","task":"b"}'
        out = self.run_check(registration=duplicate, registration_sha256=digest(duplicate))
        self.assertEqual(out["issues"], ["REGISTRATION_OR_CUSTODY_UNVERIFIED"])


if __name__ == "__main__":
    unittest.main()
