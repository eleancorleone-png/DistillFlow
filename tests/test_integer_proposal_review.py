"""Focused checks: 061 review is data-only and pins the actual candidate."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import selected_integer_review as selected
from distillflow.state import canonical, digest


_ORIGINAL = b"def weigh(x):\r\n    return x * 3 - 1\r\n"
_PROPOSAL = {"before": "x * 3", "after": "x * 4"}
_POLICY = {"schema": "DF-INTEGER-REVIEW/1", "target": "weigh", "signature": ["x"],
           "cases": [{"inputs": [2], "expected": 7}, {"inputs": [-2], "expected": -9}]}


def inspect(proposal=None, original=_ORIGINAL, policy=None):
    documents = {"baseline": original,
                 "proposal": canonical(_PROPOSAL) if proposal is None else proposal,
                 "policy": canonical(_POLICY if policy is None else policy)}
    with patch.object(selected, "_pinned_proposal_inputs", return_value=documents):
        return selected.review({"--proposal": "synthetic"}, Path("install"))


class IntegerProposalTests(unittest.TestCase):
    def test_exact_materialized_digest_native_crlf_and_case_values(self):
        proposed = b"def weigh(x):\r\n    return x * 4 - 1\r\n"
        row = inspect()
        self.assertEqual(row["schema"], "DF-INTEGER-PROPOSAL-REVIEW-RESULT/1")
        self.assertEqual(row["status"], "CANDIDATE_MATCHED")
        self.assertEqual(row["candidate"]["source_sha256"], digest(proposed))
        start = _ORIGINAL.index(b"x * 3")
        self.assertEqual(row["proposal"], dict(source_sha256=digest(canonical(_PROPOSAL)),
                         baseline_range=[start, start + 5], candidate_range=[start, start + 5]))
        self.assertEqual([(c["baseline"]["actual"], c["candidate"]["actual"]) for c in row["cases"]],
                         [(5, 7), (-7, -9)])
        self.assertFalse(any(row[k] for k in selected._SAFETY))

    def test_different_width_and_completed_mismatch(self):
        row = inspect(canonical({"before": "x * 3", "after": "x * 11"}))
        self.assertEqual(row["status"], "CANDIDATE_MISMATCH")
        self.assertEqual(row["proposal"]["candidate_range"][1],
                         row["proposal"]["baseline_range"][1] + 1)
        self.assertEqual(row["candidate"]["totals"], dict(matched=0, mismatch=2))
        self.assertEqual(row["candidate"]["source_sha256"],
                         digest(b"def weigh(x):\r\n    return x * 11 - 1\r\n"))

    def test_unknown_or_late_rejection_is_not_a_completed_mismatch(self):
        for proposal in (canonical({"before": "x * 3", "after": "x ** 2"}),
                         canonical({"before": "x * 3", "after": "x // (x + 2)"}),
                         canonical({"before": "weigh", "after": "other"}),
                         canonical({"before": "return x * 3", "after": "x * 4"}),
                         canonical({"before": "x * 3 - 1", "after": "(x * 4 - 1)"})):
            with self.subTest(proposal=proposal), self.assertRaises(ValueError):
                inspect(proposal)

    def test_closed_selection_rejects_overlap_line_endings_and_bad_json(self):
        overlap = b"def weigh(x):\n    return 111 + x\n"
        with self.assertRaises(ValueError):
            inspect(canonical({"before": "11", "after": "12"}), overlap)
        for source in (_ORIGINAL.replace(b"\r\n", b"\n", 1),
                       _ORIGINAL.replace(b"\r\n", b"\r")):
            with self.assertRaises(ValueError):
                inspect(original=source)
        for raw in (b'{"before":"x","before":"x","after":"1"}',
                    b'\xef\xbb\xbf{"before":"x","after":"1"}',
                    canonical({"before": " ", "after": "1"}),
                    canonical({"before": "x", "after": "x"}),
                    canonical({"before": "x", "after": "1\n2"}), b" " * 4097):
            with self.assertRaises(ValueError):
                inspect(raw)

    def test_mixed_argument_sets_and_same_identity_are_refused_before_read(self):
        pairs = [item for role in ("baseline", "proposal", "policy")
                 for item in ("--" + role, "p", "--" + role + "-sha256", "0" * 64)]
        self.assertIn("--proposal", selected._arguments(pairs))
        with self.assertRaises(ValueError):
            selected._arguments(pairs + ["--candidate", "p"])
        with TemporaryDirectory() as folder:
            target = Path(folder) / "selected.txt"
            target.write_bytes(_ORIGINAL)
            with patch.object(selected, "_selected_path", return_value=target), \
                    patch.object(selected, "_read_stable") as reader:
                with self.assertRaises(ValueError):
                    selected._pinned_proposal_inputs(selected._arguments(pairs), Path("install"))
                reader.assert_not_called()
