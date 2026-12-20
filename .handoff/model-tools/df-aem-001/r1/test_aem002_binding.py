"""Exercise historical formats and negative controls with the real collector."""
import unittest

import aem002_delta as delta
import aem002_history as history
import aem002_refresh as refresh
from test_aem002_refresh import fixed_packet, BASE, ORIGINAL


class Binding(unittest.TestCase):
    path = ".handoff/checkpoints/TEST/integration-receipt.json"
    receipt = dict(task_id="TEST", candidate="a"*40, work_branch="work/team/x",
                   host={"candidate": "b"*40}, previous_fixed_product="c"*40)
    index = dict(candidate_commit="a"*40, candidate_branch="work/team/x")

    def record(self, doc, index=None, exists=True):
        return delta.receipt_record(self.path, ORIGINAL, doc, scoped=[index or self.index],
                                    exists=lambda ref: exists)

    def test_flat_and_nested_roles(self):
        for field in ("work_branch", "branch"):
            doc = self.receipt.copy()
            doc[field] = doc.pop("work_branch")
            row = self.record(doc)
            self.assertEqual(row["assessment"], "needs_reconciliation")
            self.assertFalse(row["completion_proven"])
            self.assertEqual(row["candidate_records"][0]["binding"], "matches_index")
            self.assertEqual(list(history._declared_candidates(doc)),
                             [("candidate", "a"*40, "work/team/x", [])])
        self.assertEqual(list(delta.claims({"candidate": {"commit": "a"*40}})),
                         [("candidate", "a"*40, None)])

    def test_no_fallback_to_other_valid_pin(self):
        for change in (dict(candidate="a"*39), dict(candidate=None), dict(candidate_commit="b"*40),
                       dict(branch="work/y"), dict(work_branch="work/../x"), dict(work_branch=""),
                       dict(receipt="checkpoints/OTHER/integration-receipt.json"),
                       dict(task="OTHER"), dict(task_id="OTHER")):
            doc = {**self.receipt, "product_commit": "a"*40, **change}
            self.assertIn(self.record(doc)["assessment"],
                          ("task_mismatch_or_missing", "candidate_pin_missing_or_invalid"))
        with self.assertRaises(ValueError):
            delta.strict_json('{"candidate":1,"candidate":2}')

    def test_strict_index_and_object(self):
        for change in (dict(candidate_commit="e"*40), dict(candidate_branch=None),
                       dict(candidate_branch="work/other")):
            row = self.record(self.receipt, {**self.index, **change})
            self.assertEqual(row["candidate_records"][0]["binding"], "mismatch")
        row = self.record(self.receipt, exists=False)
        self.assertEqual(row["candidate_records"][0]["commit_status"], "unavailable")

    def test_preparation_distinguishes_pending_from_damage(self):
        packet = fixed_packet(ORIGINAL, BASE)
        packet["other_receipts"] = [self.record(self.receipt)]
        self.assertIsNone(refresh.status_packet(packet, ORIGINAL))
        for field in ("conflicts", "gaps"):
            self.assertEqual(refresh.status_packet({**packet, field: ["candidate_binding"]},
                                                   ORIGINAL), "PACKET_BLOCKED")
