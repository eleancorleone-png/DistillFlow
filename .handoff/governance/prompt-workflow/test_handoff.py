"""Offline tests. No dispatch, network writes or inferred review independence."""
import copy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent))
import handoff as h


class Round(unittest.TestCase):
    def setUp(self):
        self.roles = dict(executor="Dot", disagreement="recorded separately",
                          platform_evidence="platform.json")
        for name, seat in (("self","Dot"), ("cold","A"), ("draft","A"),
                           ("review","B"), ("final","B")):
            self.roles[name] = dict(seat=seat, file=name+".md")

    def test_missing_independence_and_retrospective(self):
        self.assertEqual(h.reviews(self.roles, str.encode), [])
        self.roles["retrospective"] = self.roles.pop("cold")
        self.roles["platform_evidence"] = None
        self.assertEqual(h.reviews(self.roles, str.encode), ["cold", "platform_evidence"])

    def test_self_review_reuse_and_unreviewed_final(self):
        for role, seat in (("cold","DOT"), ("draft","B"), ("review","A"), ("final","C")):
            bad = copy.deepcopy(self.roles)
            bad[role]["seat"] = seat
            with self.assertRaises(ValueError):
                h.reviews(bad, str.encode)
        with self.assertRaises(ValueError):
            h.reviews(self.roles, lambda name: b"same body")
        self.roles.pop("review")
        with self.assertRaises(ValueError):
            h.reviews(self.roles, str.encode)

    def test_priority_is_evaluator_order_with_vetoes(self):
        option = dict(task_id="new", dependencies=["valid"], value="fix",
                      validation="verify", cost="low", goal="improve", resume="read",
                      blockers=[], owner_required=False)
        history = {"valid": {"task_id":"past"}}
        blocked = [dict(option, **override) for override in (
            dict(owner_required=True), dict(dependencies=["absent"]),
            dict(task_id="past"), dict(blockers=["unknown"]), dict(validation=""))]
        self.assertIsNone(h.choose(blocked, history))
        self.assertEqual(h.choose(blocked+[option, dict(option, task_id="999")], history), option)

    def test_ordinary_gate_is_not_platform_attestation(self):
        missing = ["platform_evidence"]
        admission = dict(profile="ordinary_synthetic_development", task_id="T",
                         data="synthetic_only", effects="isolated_ci_or_local_synthetic_tests_only",
                         reviewer="B", prompt_sha256=h.digest(b"final.md"),
                         review_sha256=h.digest(b"review.md"))
        ordinary = dict(review_admission=admission, task_id="T",
                        scope="bounded_readonly_comparator", owner_required=False, blockers=[])
        self.assertEqual(h.review_admission(missing, ordinary, self.roles, str.encode),
                         ([], "ordinary_synthetic_development"))
        self.assertEqual(h.review_admission(["cold", "platform_evidence"], ordinary, self.roles, str.encode)[0], ["cold"])
        self.assertEqual(h.review_admission(missing, {}), (missing, None))
        for override in (dict(scope="protected_runtime"), dict(scope="formal_acceptance"),
                         dict(owner_required=True), dict(blockers=["unknown"]),
                         dict(review_admission="other")):
            with self.assertRaises(ValueError):
                h.review_admission(missing, dict(ordinary, **override), self.roles, str.encode)
        for override in (dict(data="unknown"), dict(effects="protected_write"),
                         dict(prompt_sha256="forged"), dict(reviewer="Dot"),
                         dict(task_id="old"), dict(review_sha256="unbound")):
            with self.assertRaises(ValueError):
                h.review_admission(missing, dict(ordinary, review_admission=dict(admission, **override)),
                                   self.roles, str.encode)

    def test_review_migration_only_active_unlaunched(self):
        a, b = dict(task_id="active"), dict(task_id="unselected")
        active = dict(task_id="active", status="HOLD", missing=["platform_evidence"],
                      launch_verified=False, execution_authorized=False)
        before = dict(candidates=[a, b])
        after = dict(candidates=[dict(a, review_admission={"profile":"test"}), b])
        self.assertTrue(h.admission_only_change(before, after, active))
        for changed in (dict(active, launch_verified=True), dict(active, task_id="unselected"),
                        dict(active, missing=["cold", "platform_evidence"])):
            self.assertFalse(h.admission_only_change(before, after, changed))
        self.assertFalse(h.admission_only_change(before,
            dict(candidates=[after["candidates"][0], dict(b, review_admission={"profile":"test"})]),
            active))

    def test_current_pair_and_archive_drift(self):
        head = "a"*40
        base = "b"*40
        src = dict(ref=base, decision="D", sha256={"draft.md":"pin"})
        row = dict(round_source=src, current_task=dict(checkpoint="original"),
                   next_engineering=dict(status="HOLD"), task_id="X",
                   archive_navigation=dict(latest_checkpoint="A", current_w07_personal_checkpoint="A"),
                   global_state=dict(current_engineering={}))
        expected = {p:json.dumps(row).encode() for p in h.PAIR}
        files = {**expected, "D":b'{"history":[]}'}
        with patch.object(h, "blob", side_effect=lambda rev,p:files[p]), \
             patch.object(h, "project", return_value=expected), patch.object(h, "git", return_value=b"") as git:
            self.assertEqual(h.check(head)["status"], "HOLD")
            for changed in ("draft.md",".handoff/checkpoints/NEW/integration-receipt.json"):
                git.return_value = changed.encode()
                with self.assertRaises(ValueError):
                    h.check(head)
            git.return_value = b""
            files[h.PAIR[1]] = json.dumps(dict(row,task_id="stale")).encode()
            with self.assertRaises(ValueError):
                h.check(head)
