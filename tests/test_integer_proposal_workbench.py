"""Product-only tests for the installed integer review view and prebind checks."""
from copy import deepcopy
import io
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from distillflow import selected_integer_review as compare
from distillflow import workspace_preview as viewer


_PINS = "b" * 64
_FLAGS = ["--review-integer-proposal",
          "--baseline", "/chosen/original", "--baseline-sha256", _PINS,
          "--proposal", "/chosen/proposal", "--proposal-sha256", _PINS,
          "--policy", "/chosen/policy", "--policy-sha256", _PINS]


def _record():
    return dict(
        compare._SAFETY, schema=compare._PROPOSAL_RESULT_SCHEMA,
        status="CANDIDATE_MISMATCH", profile=compare.integer._PROFILE[0],
        profile_sha256="a" * 64, policy_sha256="c" * 64,
        baseline=dict(source_sha256="d" * 64, totals=dict(matched=1, mismatch=0)),
        candidate=dict(source_sha256="e" * 64, totals=dict(matched=0, mismatch=1)),
        proposal=dict(source_sha256="f" * 64, baseline_range=[28, 29], candidate_range=[28, 30]),
        cases=[dict(number=1, expected=-5, baseline=dict(actual=-5, status="matched"),
                    candidate=dict(actual=-4, status="mismatch"))],
    )


class WorkbenchIntegerReviewTest(unittest.TestCase):
    def test_pair_exposes_only_typed_result_and_never_reruns_review(self):
        with patch.object(compare, "review", return_value=_record()) as evaluate:
            panel = viewer._integer_review_panel(_FLAGS, "/installed", viewer.monotonic() + 180)
            self.assertNotIn("CANDIDATE_MISMATCH", panel.handle("GET", "/", b""))
            with self.assertRaises(viewer._Deny):
                panel.handle("POST", "/pair", b"code=0000000000000000X")
            pair = b"code=" + panel.code.encode("ascii")
            html = panel.handle("POST", "/pair", pair)
            self.assertIn("CANDIDATE_MISMATCH", html)
            self.assertIn('<tr id="integer-review-case-1"><td>1</td><td>-5</td><td>-5</td>'
                          '<td>MATCH</td><td>-4</td><td>MISMATCH</td></tr>', html)
            self.assertIn("[28, 30)", html)
            self.assertIn('action="/stop"', html)
            self.assertNotIn("/chosen/", html)
            self.assertNotIn("source_sha256", html)
            with self.assertRaises(viewer._Deny):
                panel.handle("GET", "/", b"")
            with self.assertRaises(viewer._Deny):
                panel.handle("POST", "/pair", pair)
            panel.handle("POST", "/stop", b"nonce=" + panel.nonce.encode("ascii"))
            self.assertEqual(panel.phase, "closed")
            evaluate.assert_called_once_with(compare._arguments(_FLAGS[1:]), "/installed")

    def test_reject_bad_projection_before_socket(self):
        bad = []
        for branch, values in [
            ("proposal", {"baseline_range": [True, 29]}),
            ("baseline", {"totals": {"matched": True, "mismatch": 0}}),
            ("candidate", {"source_sha256": "<script>private</script>"}),
        ]:
            record = deepcopy(_record())
            record[branch].update(values)
            bad.append(record)
        bad.extend([{"status": "HOLD"}, dict(_record(), dispatch=True),
                    dict(_record(), status="CANDIDATE_MATCHED"), dict(_record(), cases=[])])
        isolated = SimpleNamespace(flags=SimpleNamespace(isolated=True, no_site=True),
                                   dont_write_bytecode=True, stderr=None)
        for record in bad:
            with self.subTest(record=record), patch.object(viewer, "os", SimpleNamespace(name="nt")), \
                    patch.object(compare, "review", return_value=record), \
                    patch.object(viewer.socket, "socket") as bind, \
                    patch.object(viewer, "sys", isolated):
                isolated.stderr = io.StringIO()
                self.assertEqual(viewer.main(_FLAGS, installed_root="/installed"), 2)
                self.assertEqual(isolated.stderr.getvalue(), "WORKSPACE_INTEGER_REVIEW_HOLD\n")
                bind.assert_not_called()

    def test_output_limit_is_checked_before_bind_and_candidate_mode_refused(self):
        with patch.object(compare, "review", return_value=_record()) as evaluate, \
                patch.object(viewer, "_MAX_RESPONSE", 1):
            with self.assertRaises(viewer._Deny):
                viewer._integer_review_panel(_FLAGS, "/installed", viewer.monotonic() + 180)
            candidate_flags = [key.replace("proposal", "candidate") if key in
                               ("--proposal", "--proposal-sha256") else key for key in _FLAGS]
            with self.assertRaises(viewer._Deny):
                viewer._integer_review_panel(candidate_flags, "/installed", viewer.monotonic() + 180)
            evaluate.assert_called_once()

    def test_non_windows_mode_redacted_before_socket_or_compare(self):
        isolated = SimpleNamespace(flags=SimpleNamespace(isolated=True, no_site=True),
                                   dont_write_bytecode=True, stderr=io.StringIO())
        with patch.object(viewer, "os", SimpleNamespace(name="posix")), \
                patch.object(viewer, "sys", isolated), patch.object(compare, "review") as evaluate, \
                patch.object(viewer.socket, "socket") as bind:
            self.assertEqual(viewer.main(_FLAGS, installed_root="/installed"), 2)
        self.assertEqual(isolated.stderr.getvalue(), "WORKSPACE_INTEGER_REVIEW_HOLD\n")
        evaluate.assert_not_called()
        bind.assert_not_called()
