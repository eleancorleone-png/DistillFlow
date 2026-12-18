import io
import json
import os
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch

from distillflow import selected_task_intent as prepare
from distillflow import task_intent_review as review
from distillflow.state import canonical, digest


BASELINE = b"Goal: Count items\nRequirement: Keep labels.\n"
REVISED = b"Goal: Count items\nRequirement: Keep names.\n"
OTHER = b"Goal: Sort items!\nRequirement: Keep names.\n"


class UseReviewedDraftTest(TestCase):
    def setUp(self):
        baseline_pin = digest(BASELINE)
        packet = prepare._prepare_raw(BASELINE, baseline_pin)
        self.capsule = canonical(prepare._draft_capsule(BASELINE, baseline_pin, packet)) + b"\n"
        self.root = Path.cwd() / "chosen-install"
        self.draft = str(Path.cwd() / "chosen-draft.json")
        self.revised = str(Path.cwd() / "chosen-revision.txt")

    def args(self, revised=REVISED):
        return ["--draft-capsule", self.draft, "--draft-capsule-sha256", digest(self.capsule),
                "--revised-source", self.revised, "--revised-source-sha256", digest(revised)]

    def run_review(self, args, revised=REVISED, cap=None):
        capture = Mock(buffer=io.BytesIO())
        with patch.object(review, "_read_pinned", side_effect=[self.capsule, revised]) as reads, \
                patch.object(review, "_prepare_raw", wraps=prepare._prepare_raw) as compiler, \
                patch.object(review, "_MAX_PACKET", review._MAX_PACKET if cap is None else cap), \
                patch.object(review.sys, "stdout", capture):
            code = review.main(args, installed_root=self.root)
        return code, capture.buffer.getvalue(), reads.call_count, compiler.call_count

    def ordinary_report(self):
        code, report, *_ = self.run_review(self.args())
        self.assertEqual(code, 0)
        self.assertTrue(report.endswith(b"\n"))
        self.assertFalse(report.endswith(b"\r\n"))
        return report

    def assert_hold(self, run):
        code, out, *_ = run
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(out), review._HOLD)

    def test_exact_packet_from_one_compile_and_single_reads(self):
        pin = digest(self.ordinary_report())
        code, out, reads, compilations = self.run_review(["--use-reviewed-sha256", pin] + self.args())
        expected = canonical(prepare._prepare_raw(REVISED, digest(REVISED)))
        self.assertEqual((code, out, reads, compilations),
                         (0, expected + os.linesep.encode("ascii"), 2, 1))

    def test_full_review_digest_including_line_end_and_unprojected_goal(self):
        report = self.ordinary_report()
        for other in (report[:-1], report[:-1] + b"\r\n",
                      canonical(json.loads(report)["requirements"])):
            self.assert_hold(self.run_review(self.args() + ["--use-reviewed-sha256", digest(other)]))
        self.assert_hold(self.run_review(self.args(OTHER) + ["--use-reviewed-sha256", digest(report)], OTHER))

    def test_invalid_use_modes_decline_before_selected_reads(self):
        option = ["--use-reviewed-sha256", "a" * 64]
        for args in (self.args() + option * 2, self.args() + [option[0]],
                     self.args() + [option[0], "A" * 64],
                     ["--baseline-packet", self.draft, *self.args()[2:]] + option):
            result = self.run_review(args)
            self.assert_hold(result)
            self.assertEqual(result[2:], (0, 0))

    def test_review_and_packet_wire_caps_are_enforced_before_output(self):
        report = self.ordinary_report()
        option = ["--use-reviewed-sha256", digest(report)]
        self.assert_hold(self.run_review(self.args() + option, cap=len(report) - 1))
        longer = b"Goal: " + b"a" * 300 + b"\nRequirement: Keep names.\n"
        args = self.args(longer)
        code, long_report, *_ = self.run_review(args, longer)
        self.assertEqual(code, 0)
        wire = canonical(prepare._prepare_raw(longer, digest(longer))) + os.linesep.encode("ascii")
        self.assertGreater(len(wire), len(long_report))
        self.assert_hold(self.run_review(args + ["--use-reviewed-sha256", digest(long_report)],
                                        longer, cap=len(wire) - 1))

    def test_opaque_cannot_generate_packet(self):
        opaque = b"Draft without explicit labels.\n"
        self.assert_hold(self.run_review(self.args(opaque) + ["--use-reviewed-sha256", "a" * 64], opaque))
