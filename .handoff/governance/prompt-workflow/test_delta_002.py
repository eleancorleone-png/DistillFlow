"""AEM-002 evidence-delta regression; no network or product execution."""
import copy
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "model-tools/df-aem-001/r1")]
import aem002_delta as delta
import check
import strategy as aem
import test_strategy as prior

BASE, HEAD = prior.BASE, prior.HEAD
CANDIDATE = "3" * 40
OTHER = "4" * 40


class Capture(unittest.TestCase):
    def setUp(self):
        self.fixture = prior.Strategy()
        self.fixture.setUp()
        self.lookup = []

    def read(self, url):
        if url.startswith(aem.API + "git/commits/"):
            commit = url.split("/")[-1]
            self.lookup.append(commit)
            if commit != CANDIDATE:
                raise FileNotFoundError(commit)
            return json.dumps(dict(sha=commit, tree=dict(sha=OTHER))).encode()
        return self.fixture.read(url)

    def packet(self):
        return aem.packet(HEAD, BASE, read=self.read)

    def add(self, task, filename, content, kind="added", **kw):
        path = f".handoff/checkpoints/{task}/{filename}"
        self.fixture.documents[path] = content
        self.fixture.diff["files"].append(dict(filename=path, status=kind, **kw))
        return path

    def test_both_receipt_suffixes_are_read_and_identity_checked(self):
        receipt = self.add("T53", "receipt.json", dict(id="T53", status="REVIEWED", checks=["scope"]))
        integration = self.add("T54", "integration-receipt.json", dict(task="T54", verification=dict(passed=2)))
        self.add("T55", "unrelated.json", dict(task="T55", status="COMPLETED"))
        self.add("T56", "receipt.json", dict(task="T57", status="COMPLETED"))
        packet = self.packet()
        rows = {r["path"]: r for r in packet["other_receipts"]}
        self.assertEqual(set(rows), {receipt, integration, ".handoff/checkpoints/T56/receipt.json"})
        self.assertEqual(rows[receipt]["assessment"], "needs_reconciliation")
        self.assertEqual(rows[integration]["reported_gates"]["verification"]["passed"], 2)
        self.assertIn("receipt_task", packet["conflicts"])
        self.assertFalse(any(r["completion_proven"] for r in rows.values()))

    def test_fake_completed_plus_duplicate_identity_stays_unusable(self):
        fake = self.add("T53", "receipt.json", dict(task="T53", status="TASK_COMPLETED"))
        dupe = self.add("T54", "receipt.json", '{"task":"T54","task":"T55"}')
        packet = self.packet()
        rows = {r["path"]: r for r in packet["other_receipts"]}
        self.assertTrue(rows[fake]["status_requires_evidence"])
        self.assertEqual(rows[fake]["assessment"], "identity_bound_only")
        self.assertEqual(rows[dupe]["assessment"], "unavailable")
        self.assertIn(dupe, packet["gaps"])

    def test_alternative_candidate_fields_and_commit_lookup(self):
        for node in (self.fixture.state["current_task"], self.fixture.next["current_w07_personal"]):
            node["feature_bound_candidate"] = dict(product_commit=CANDIDATE, product_branch="side/feature")
            node["historical_review_candidate"] = dict(product_commit=OTHER)
        self.fixture.documents[aem.ROOT + prior.TASK["receipt"]]["candidate"] = dict(
            commit=CANDIDATE, branch="side/feature")
        packet = self.packet()
        candidate = packet["receipt_records"][0]["candidate_records"][0]
        self.assertEqual((candidate["binding"], candidate["commit_status"], candidate["branch_membership"]),
                         ("matches_index", "resolved", "not_verified"))
        self.assertEqual(self.lookup, [CANDIDATE])
        self.assertNotIn("candidate_binding", packet["conflicts"])
        self.fixture.documents[aem.ROOT + prior.TASK["receipt"]]["candidate"]["branch"] = "unrelated"
        self.assertIn("candidate_binding", self.packet()["conflicts"])

    def test_old_candidate_is_not_current_just_because_pointer_is_retained(self):
        for node in (self.fixture.state["current_task"], self.fixture.next["current_w07_personal"]):
            node["feature_bound_candidate"] = dict(product_commit=CANDIDATE)
            node["historical_review_candidate"] = dict(product_commit=OTHER)
        self.fixture.state["global_state"]["w07"]["current_version"] = dict(
            receipt=prior.TASK["receipt"], candidate=dict(product_commit=CANDIDATE))
        document = self.fixture.documents[aem.ROOT + prior.TASK["receipt"]]
        document["candidate"]["commit"] = OTHER
        packet = self.packet()
        self.assertTrue(packet["receipt_records"][0]["indexed_by_receipt_path"])
        self.assertIn("candidate_binding", packet["conflicts"])
        self.assertEqual(self.lookup, [])
        document["candidate"]["commit"] = CANDIDATE
        self.assertNotIn("candidate_binding", self.packet()["conflicts"])

    def test_unavailable_git_object_is_gap_not_promotion(self):
        path = self.add("T53", "receipt.json", dict(task="T53", candidate=dict(commit=OTHER)))
        packet = self.packet()
        row = next(r for r in packet["receipt_records"] if r["path"] == path)
        self.assertEqual(row["candidate_records"][0]["commit_status"], "unavailable")
        self.assertIn("candidate_commit:" + OTHER, packet["gaps"])
        self.assertFalse(row["acceptance_proven"])

    def test_receipt_renamed_removed_and_fork(self):
        old = self.add("T53", "receipt.json", dict(task="T53"), kind="removed")
        dest = self.add("T53", "integration-receipt.json", dict(task="T53", work=["ran"]),
                        kind="renamed", previous_filename=".handoff/checkpoints/T53/old.json")
        self.fixture.diff.update(status="diverged", merge_base_commit=dict(sha=OTHER))
        packet = self.packet()
        self.assertEqual(packet["delta_status"], "unknown")
        self.assertIn("divergent_compare", packet["delta_issues"])
        self.assertNotIn(old, {r["path"] for r in packet["read_manifest"]})
        self.assertIn(dest, {r["path"] for r in packet["read_manifest"]})
        self.assertTrue(any(c.get("previous_path", "").endswith("/old.json") for c in packet["changed_records"]))

    def test_malformed_compare_and_truncated_commit_list(self):
        self.fixture.diff.update(total_commits=2, commits=[dict(sha=HEAD)])
        self.fixture.diff["files"].append(dict(filename="../receipt.json", status="added"))
        packet = self.packet()
        self.assertEqual(packet["delta_status"], "unknown")
        self.assertIn("incomplete_commit_list", packet["delta_issues"])
        self.assertIn("invalid_or_duplicate_change", packet["delta_issues"])

    def test_large_delta_keeps_inventory_but_does_not_claim_all_bodies_read(self):
        for i in range(aem.DELTA_CONTENT_LIMIT + 2):
            self.add(f"DELTA-{i}", "receipt.json", dict(task=f"DELTA-{i}",work=["bounded"]))
        out=self.packet()
        self.assertIn("delta_content_limit",out["delta_issues"])
        self.assertEqual(out["delta_status"],"unknown")
        self.assertEqual(len(out["changed"]),aem.DELTA_CONTENT_LIMIT+3)
        self.assertTrue(any(x.startswith("delta_content_not_read:") for x in out["gaps"]))
        self.assertLessEqual(len(out["other_receipts"]),aem.DELTA_CONTENT_LIMIT)

    def test_prompt_records_only_join_bound_receipt(self):
        p = self.packet()
        self.assertEqual(p["prompt_bindings"][0]["receipt_paths"], [])
        receipt = self.add("T53", "receipt.json", dict(task="T53", work=["local read"]))
        p = self.packet()
        self.assertEqual(p["prompt_bindings"][0]["receipt_paths"], [receipt])
        self.assertFalse(p["prompt_bindings"][0]["execution_proven"])
        self.assertFalse(p["execution_authorized"])

    def test_nonfinite_and_blank_paths(self):
        with self.assertRaises(ValueError):
            delta.strict_json('{"a": NaN}')
        self.assertIsNone(delta.checkpoint_path("../document.json"))


class IntegrationChecks(unittest.TestCase):
    def test_open_hold_and_receipt_omission(self):
        f = prior.Output()
        f.setUp()
        f.packet["snapshot_mode"] = "fixed"
        f.packet["live_rechecked"] = False
        f.packet["gate_records"] = {"Q01": ["explicit_frozen"]}
        f.row["unit"] = "Q01"
        f.row.update(blockers=[], action="integrate")
        for suffix in ("receipt.json", "integration-receipt.json"):
            path = f".handoff/checkpoints/T53/{suffix}"
            f.packet.setdefault("other_receipts", []).append(dict(
                ref=HEAD, path=path, assessment="needs_reconciliation"))
            f.packet["read_manifest"].append(dict(ref=HEAD, path=path, status="fetched"))
        self.assertEqual(set(f.errors()), {"omitted_receipt", "explicit_hold_conflict:Q01"})
        for receipt in f.packet["other_receipts"]:
            f.out["evidence"].append(dict(ref=HEAD, path=receipt["path"], scope="reported"))
        f.row.update(unit="Q04", action="integrate")
        self.assertEqual(f.errors(), [])

    def test_q04_limited_acceptance_conflicts_with_explicit_negative(self):
        f = prior.Output()
        f.setUp()
        receipt = ".handoff/checkpoints/example-Q04/integration-receipt.json"
        f.packet["receipt_records"] = [dict(ref=HEAD, path=receipt, indexed=True,
            assessment="source_bound_report", task="example-Q04",
            reported_gates=dict(formal=dict(accepted=False)))]
        f.packet["read_manifest"].append(dict(ref=HEAD, path=receipt, status="fetched"))
        f.out["evidence"].append(dict(ref=HEAD, path=receipt, scope="reported"))
        f.row.update(unit="Q04", knowledge="verified", acceptance="limited")
        f.row["refs"].append(HEAD + ":" + receipt)
        self.assertIn("contradicts_explicit_nonacceptance:Q04", f.errors())
        f.row["refs"].remove(HEAD + ":" + receipt)
        f.packet["completed_record"]={"receipt":receipt}
        self.assertIn("contradicts_explicit_nonacceptance:Q04", f.errors())


if __name__ == "__main__":
    unittest.main()
