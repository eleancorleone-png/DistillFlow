import base64
import io
import json
from unittest import TestCase
from unittest.mock import patch

from distillflow import task_intent_review as subject
from distillflow.selected_task_intent import _prepare_raw
from distillflow.state import canonical, digest


BEFORE = ("Goal: 比较稿子\r\nRequirement: Do not publish /old/out\r\n"
          "Requirement: Keep 48 ms\r\nRequirement: Keep 48 ms\r\n").encode()
AFTER = ("Goal: 比较稿子\nRequirement: Keep 48 ms\nRequirement: Do publish /new/out\n"
         "Suggestion: Save /old/out later\n").encode()


class TaskIntentReviewTest(TestCase):
    def run_review(self, before=BEFORE, after=AFTER, *, end=b"\n", modify=None):
        packet = _prepare_raw(before, digest(before))
        if modify:
            modify(packet)
        snapshot = canonical(packet) + end
        files = {"packet": snapshot, "before": before, "after": after}
        roles = ("baseline-packet", "baseline-source", "revised-source")
        arguments = {}
        for role, (path, body) in zip(roles, files.items()):
            arguments["--" + role] = path
            arguments["--" + role + "-sha256"] = digest(body)

        def read(path, pin, root, limit):
            body = files[path]
            self.assertEqual(digest(body), pin)
            self.assertLessEqual(len(body), limit)
            return body

        with patch.object(subject, "_read_pinned", side_effect=read):
            return subject.review(arguments, "installed")

    def test_changed_confirmed_and_literal_roles_are_distinct(self):
        result = self.run_review(end=b"\r\n")
        self.assertEqual(result["status"], "INTENT_CHANGE_REVIEW")
        self.assertTrue(result["source_bytes_changed"])
        self.assertTrue(result["projected_content_changed"])
        by_text = {r["text"]: r for r in result["requirements"]}
        self.assertEqual(by_text["Do not publish /old/out"]["change"], "removed")
        self.assertEqual(by_text["Do publish /new/out"]["change"], "added")
        same_value = by_text["Keep 48 ms"]
        self.assertEqual(same_value["change"], "count_changed")
        self.assertEqual([len(same_value["baseline_ranges"]), len(same_value["revised_ranges"])], [2, 1])
        old = {(r["role"], r["change"]) for r in result["literals"]
               if base64.b64decode(r["bytes_b64"]) == b"/old/out"}
        self.assertEqual(old, {("confirmed", "removed"), ("suggested", "added")})
        self.assertNotIn("instruction_request", result)

    def test_moved_requirements_do_not_imply_projected_content_change(self):
        a = b"Goal: G\r\nRequirement: Keep 20 ms\r\nSuggestion: Keep /data\r\n"
        b = b"Goal: G\nSuggestion: Keep /data\nRequirement: Keep 20 ms\n"
        result = self.run_review(a, b)
        self.assertTrue(result["source_bytes_changed"])
        self.assertFalse(result["projected_content_changed"])
        self.assertNotEqual(result["requirements"][0]["baseline_ranges"], result["requirements"][0]["revised_ranges"])
        self.assertFalse(self.run_review(a, a)["source_bytes_changed"])

    def test_goal_only_change_projects_exact_source_bytes(self):
        before = "Goal: 核对库存灯\r\nRequirement: Keep 20 ms\r\n".encode()
        after = "Goal: 检查库存灯\r\nRequirement: Keep 20 ms\r\n".encode()
        result = self.run_review(before, after)
        self.assertTrue(result["projected_content_changed"])
        self.assertEqual(result["goal_change"], {
            "before": {"text": "核对库存灯", "range": [6, 21]},
            "after": {"text": "检查库存灯", "range": [6, 21]},
        })
        self.assertTrue(all(row["change"] == "retained"
                            for row in result["requirements"] + result["literals"]))

    def test_noncanonical_or_forged_envelope_even_if_outer_pin_matches(self):
        with self.assertRaises(ValueError):
            self.run_review(end=b"\n\n")
        with self.assertRaises(ValueError):
            self.run_review(modify=lambda packet: packet.update(origin="VERIFIED"))

        def change_role(packet):
            request = packet["instruction_request"]
            inner = json.loads(base64.b64decode(request["original_b64"]))
            inner["records"][1]["role"] = "suggested"
            forged = canonical(inner)
            request["original_b64"] = base64.b64encode(forged).decode("ascii")
            request["sha256"] = digest(forged)

        with self.assertRaises(ValueError):
            self.run_review(modify=change_role)

    def test_opaque_and_ambiguous_revisions_do_not_emit_a_review(self):
        self.assertEqual(self.run_review(after=b"ordinary unlabeled text\n")["status"],
                         "UNSUPPORTED_COMPARISON")
        result = self.run_review(after=b"Goal: G\nConflict: Which?\n")
        self.assertEqual(result["status"], "CLARIFY")
        self.assertEqual(result["clarification_ranges"], ((18, 24),))
        self.assertNotIn("requirements", result)
        with self.assertRaises(ValueError):
            self.run_review(after=b"ordinary\nConflict: Which?\n")

    def test_arguments_are_order_independent_and_unique(self):
        opts = [flag for key in sorted(subject._OPTIONS) for flag in (key, "value")]
        self.assertEqual(set(subject._arguments(opts)), subject._OPTIONS)
        with self.assertRaises(ValueError):
            subject._arguments(opts[:-2] + opts[:2])

    def test_cli_writes_machine_utf8_and_enforces_the_output_bound(self):
        buf = io.BytesIO()
        args = [flag for key in sorted(subject._OPTIONS) for flag in (key, "value")]
        with patch.object(subject, "review", return_value={"status": "INTENT_CHANGE_REVIEW",
                                                           "text": "查阅"}), \
                patch.object(subject.sys, "stdout", buffer=buf):
            self.assertEqual(subject.main(args, installed_root="installed"), 0)
        self.assertEqual(json.loads(buf.getvalue())["text"], "查阅")
        with patch.object(subject, "review", return_value={"status": "INTENT_CHANGE_REVIEW",
                                                           "text": "x" * 98304}), \
                patch.object(subject.sys, "stdout", buffer=buf):
            self.assertEqual(subject.main(args, installed_root="installed"), 2)
        self.assertEqual(json.loads(buf.getvalue().splitlines()[-1])["status"], "HOLD")
