"""Focused governance mirror tests (no network, writes or phase actions)."""
import json
import unittest
from hashlib import sha256

from aem002_governance import (
    AEM_ENTRY, AGENTS, BASE, DEFAULT_REPO, NEXT, POLICIES, STATE, WORKFLOW,
    WORKFLOW_README, audit, prepare_update,
)


class GovernanceTests(unittest.TestCase):
    head, common, c_ref, d_ref, e_ref, f_ref, p_ref, new_c = (
        ch * 40 for ch in "12345678"
    )
    tool_path = ".handoff/model-tools/df-aem-001/r1/strategy.py"
    check_path = ".handoff/governance/prompt-workflow/check.py"

    def setUp(self):
        refs = dict(zip(POLICIES, (self.common, self.common, self.c_ref, self.d_ref,
                                  self.e_ref, self.f_ref, self.p_ref)))
        labels = ("V1.0", "V1.0", "v2.5（§1–2，继承 v2.4）", "v1.0 + §2",
                  "v1.4 / E.1–E.2", "F.1–F.2（正文无独立版号）",
                  "DF-PHILOSOPHY-001 v1.0")
        primary = {
            "A": "# DF-AGENT-LIFECYCLE-PROMPTS-001\n版本：1.0\n## A. Review\n## B. Retire\n",
            "C": "# C\n- 版本：2.5（Approved）\n## 1. Scope\n## 2. Limits\n",
            "D": "# D\n- 版本：1.0\n## 1. Scope\n## 2. Limits\n",
            "E": "# E\n- 版本：1.4\n## E.1 Scope\n## E.2 Limits\n",
            "F": "# F\nF.1 Scope\n## F.2 Limits\n",
            "PHILOSOPHY": "# Philosophy\n- 编号：DF-PHILOSOPHY-001\n- 版本：1.0\n",
        }
        primary["B"] = primary["A"]
        self.docs = {}
        self.reads = []
        lines = ["# Rules", "[Clause C v2.5](./governance/prompt-generation-policy.md)"]
        for (clause, path), label in zip(POLICIES.items(), labels):
            index_label = "核心设计" if clause == "PHILOSOPHY" else clause
            ref = refs[clause]
            literal = chr(96)
            lines.append(f"| {index_label} | {label} | [{literal}{path}{literal} @ "
                         f"{literal}{ref}{literal}](https://github.com/{DEFAULT_REPO}/blob/{ref}/{path}) | now |")
            self.docs[(ref, path)] = primary[clause]
            if clause not in ("A", "B"):
                self.docs[(self.head, path)] = primary[clause]

        self.docs[(self.head, AGENTS)] = "\n".join(lines) + "\n"
        strategy_navigation = {"covered_through": "a" * 40, "execution_authorized": False,
                               "workflow": "governance/prompt-workflow/README.md"}
        governance = {"clause": "F", "commit": "0" * 40, "path": POLICIES["F"],
                      "current_clause_C": {"version": "2.5", "ref": self.c_ref, "path": POLICIES["C"]},
                      "current_clause_F": {"version": "F.1–F.2", "ref": self.f_ref,
                                           "path": POLICIES["F"]},
                      "historical_clause_C": {"version": "2.2", "ref": "0" * 40},
                      "unified_entry": AGENTS + "#authority"}
        self.set_json(STATE, {"global_state": {"baseline": {"governance": governance}},
                              "strategy_navigation": strategy_navigation})
        self.set_json(NEXT, {"strategy_navigation": strategy_navigation})
        self.set_json(WORKFLOW, {"live": {"ref": "dev-handoff", "paths": [STATE, NEXT, AGENTS]},
                                 "aem": {"ref": "aem/repository-index", "path": "AEM-INDEX.md"},
                                 "strategy": {"entry": self.tool_path, "check": self.check_path}})
        self.docs[(self.head, WORKFLOW_README)] = (
            f"[AEM](https://github.com/{DEFAULT_REPO}/blob/aem/repository-index/AEM-INDEX.md)"
        )
        self.docs[(self.head, AEM_ENTRY)] = self.docs[(self.head, WORKFLOW_README)]
        for path in (self.tool_path, self.check_path):
            self.docs[(self.head, path)] = "# source"
        self.initial_state = self.docs[(self.head, STATE)]

    def read(self, ref, path):
        self.reads.append((ref, path))
        return self.docs[(ref, path)]

    def set_json(self, path, value):
        self.docs[(self.head, path)] = json.dumps(value, ensure_ascii=False, indent=2) + "\n"

    def get_json(self, path):
        return json.loads(self.docs[(self.head, path)])

    def simulate_upgrade(self):
        self.docs[(self.head, AGENTS)] = self.docs[(self.head, AGENTS)].replace(
            "v2.5", "v2.6").replace(self.c_ref, self.new_c)
        new_body = self.docs[(self.c_ref, POLICIES["C"])].replace("2.5", "2.6")
        self.docs[(self.new_c, POLICIES["C"])] = new_body
        self.docs[(self.head, POLICIES["C"])] = new_body

    def test_consistent_snapshot_and_cache_and_no_authorization(self):
        result = audit(self.read, self.head)
        self.assertFalse(result["blocking"])
        self.assertFalse(result["authorization_granted"])
        self.assertEqual(set(POLICIES), set(result["authorities"]))
        self.assertEqual([], result["patch"])
        self.assertEqual([], result["checks"])
        self.assertEqual(1, self.reads.count((self.common, POLICIES["A"])))
        self.assertFalse(any(ref in ("dev-handoff", "aem/repository-index") for ref, _ in self.reads))

    def test_stale_mirror_does_not_make_confirmed_authority_ambiguous(self):
        state = self.get_json(STATE)
        c_mirror = state["global_state"]["baseline"]["governance"]["current_clause_C"]
        c_mirror.update(version="2.2", ref="0" * 40)
        self.set_json(STATE, state)
        result = audit(self.read, self.head)
        self.assertEqual(2, len(result["patch"]))
        self.assertEqual("2.5", result["authorities"]["C"]["version"])
        self.assertFalse(result["blocking"])

    def test_legal_upgrade_syncs_only_existing_mirror_not_history(self):
        self.simulate_upgrade()
        result = prepare_update(self.read, self.head, lambda: self.head)
        self.assertEqual("READY_FOR_REVIEWED_CAS", result["status"])
        self.assertEqual(sha256(self.initial_state.encode()).hexdigest(), result["expected_sha256"])
        state = self.get_json(STATE)
        gov = state["global_state"]["baseline"]["governance"]
        gov["current_clause_C"].update(version="2.6", ref=self.new_c)
        self.assertEqual(state, json.loads(result["updated_text"]))
        self.assertEqual(self.initial_state, self.docs[(self.head, STATE)])
        self.assertFalse(result["writes"])
        self.assertIn("+          \"version\": \"2.6\"", result["diff"])

    def test_authority_conflict_blocks_even_unambiguous_mirror_changes(self):
        self.simulate_upgrade()
        self.docs[(self.head, POLICIES["E"])] += "Conflict"
        result = audit(self.read, self.head)
        self.assertTrue(result["blocking"])
        self.assertEqual([], result["patch"])
        proposal = prepare_update(self.read, self.head, lambda: self.head)
        self.assertEqual("AUTHORITY_HOLD", proposal["status"])

    def test_conflicting_table_label_or_ref_rejected(self):
        self.docs[(self.head, AGENTS)] = self.docs[(self.head, AGENTS)].replace("v2.5（", "v2.6（")
        result = audit(self.read, self.head)
        self.assertTrue(result["blocking"])
        self.assertIn("AUTHORITY_VERSION_OR_SECTION_MISMATCH", {x["code"] for x in result["checks"]})
        self.docs[(self.head, AGENTS)] = self.docs[(self.head, AGENTS)].replace(
            DEFAULT_REPO + "/blob/", "stranger/another/blob/")
        result = audit(self.read, self.head)
        self.assertIn("AUTHORITY_REF_PATH_OR_REPOSITORY_MISMATCH",
                      {x["code"] for x in result["checks"]})
        self.assertEqual([], result["patch"])

    def test_lost_required_authority_is_not_confused_with_known_good(self):
        del self.docs[(self.f_ref, POLICIES["F"])]
        result = audit(self.read, self.head)
        self.assertTrue(result["blocking"])
        self.assertIn("AUTHORITY_ORIGINAL_UNAVAILABLE", {x["code"] for x in result["checks"]})
        self.assertNotIn("F", result["authorities"])

    def test_head_moved_before_or_after_plan(self):
        self.simulate_upgrade()
        plan = prepare_update(self.read, self.head, lambda: self.new_c)
        self.assertEqual("HEAD_MOVED", plan["status"])
        self.assertEqual([], self.reads)
        heads = iter((self.head, self.new_c))
        plan = prepare_update(self.read, self.head, lambda: next(heads))
        self.assertEqual("HEAD_MOVED", plan["status"])
        self.assertIsNone(plan["updated_text"])

    def test_no_change_still_rechecks_live_head(self):
        heads=iter([self.head,self.new_c])
        plan=prepare_update(self.read,self.head,lambda:next(heads))
        self.assertEqual(plan["status"],"HEAD_MOVED")
        self.assertIsNone(plan["updated_text"])

    def test_unavailable_head_is_distinct_from_drift(self):
        def failure():
            raise TimeoutError("could not read ref")
        plan = prepare_update(self.read, self.head, failure)
        self.assertEqual("HEAD_UNVERIFIED", plan["status"])

    def test_workflow_missing_in_replay_detects_mirror_drift_but_no_apply(self):
        self.simulate_upgrade()
        del self.docs[(self.head, WORKFLOW)]
        result = audit(self.read, self.head)
        self.assertFalse(result["blocking"])
        self.assertEqual(2, len(result["patch"]))
        plan = prepare_update(self.read, self.head, lambda: self.head)
        self.assertEqual("READ_INCOMPLETE", plan["status"])

    def test_workflow_and_next_task_malformed_or_conflicting(self):
        wf = self.get_json(WORKFLOW)
        wf["live"]["paths"] = 17
        self.set_json(WORKFLOW, wf)
        nt = self.get_json(NEXT)
        nt["strategy_navigation"]["execution_authorized"] = True
        self.set_json(NEXT, nt)
        result = audit(self.read, self.head)
        codes = {x["code"] for x in result["checks"]}
        self.assertTrue(result["blocking"])
        self.assertTrue({"STRATEGY_NAVIGATION_DISAGREES", "NAVIGATION_CLAIMS_AUTHORIZATION",
                         "WORKFLOW_LIVE_NAVIGATION_DISAGREES"}.issubset(codes))

    def test_rejects_duplicate_json_on_required_surface(self):
        self.docs[(self.head, STATE)] = '{"strategy_navigation": {}, "strategy_navigation": {}}'
        result = audit(self.read, self.head)
        self.assertTrue(result["blocking"])
        self.assertIn("INVALID_JSON", {x["code"] for x in result["checks"]})


if __name__ == "__main__":
    unittest.main()
