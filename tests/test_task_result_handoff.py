"""Synthetic data-only contract tests, not evidence for a browser or a producer."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from time import monotonic
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from distillflow import patch_transaction as tx, task_result_handoff as handoff
from distillflow import workspace_preview as pane
from distillflow._ollama import digest, wire
from distillflow.patch_test_policy import policy_sha256


def _sample():
    f = tx._half_fixture()
    p = json.loads(tx._half_proposal())
    plan = dict(target=f["target"], symbol=f["symbol"], source_sha256=p["source_sha256"],
                candidate_sha256=p["proposed_sha256"], proposal_sha256=digest(tx._half_proposal()),
                policy_sha256=policy_sha256(f["policy"]), case_count=2, diff=p["diff"])

    def report(before):
        return dict(status="FAIL" if before else "PASS", policy_sha256=plan["policy_sha256"],
                    source_sha256=plan["source_sha256" if before else "candidate_sha256"],
                    case_count=2, passed=1 if before else 2, failed=1 if before else 0,
                    results=[dict(observed=2, passed=True),
                             dict(observed=2 if before else 3, passed=not before)])

    return wire(handoff._project(plan, report(True), report(False)))


class PublicResult(unittest.TestCase):
    def test_read_is_pure_and_unpinned_is_not_provenance(self):
        raw = _sample()
        with patch.object(tx, "_read", side_effect=AssertionError), \
                patch.object(tx, "run_policy", side_effect=AssertionError), \
                patch.object(tx, "_half_cases", side_effect=AssertionError):
            obj = handoff.validate_public(raw)
            self.assertEqual(wire(obj), raw)
            self.assertEqual(obj["task_utf8"], "Round odd values up.")
            self.assertEqual(obj["task_sha256"], digest(obj["task_utf8"].encode()))
            self.assertEqual(obj["plan_sha256"], digest(wire(obj["plan"])))
            self.assertEqual(obj["baseline"]["passed"], 1)
            self.assertEqual(obj["candidate"]["passed"], 2)
            self.assertFalse(obj["release"] or obj["authorized_dispatch"] or obj["restore_authority"])
            for options, pin in [([], "NOT_PROVIDED"), (["--sha256", digest(raw)], "MATCH")]:
                with patch.object(handoff, "_read", return_value=raw) as read, \
                        redirect_stdout(StringIO()) as output:
                    status = handoff.main(["--file", "sample", *options], installed_root=Path("."))
                    self.assertEqual(status, 0)
                    read.assert_called_once()
                    answer = json.loads(output.getvalue())
                    self.assertEqual(answer["pin"], pin)
                    self.assertEqual(answer["origin"], "UNVERIFIED")
                    self.assertEqual(answer["result"], obj)

    def test_wrong_pin_and_unexpected_arguments_have_no_result(self):
        for args in (["--file", "sample", "--sha256", "0" * 64],
                     ["--file", "sample", "--file", "other"], ["--file", "sample", "--resume"]):
            with self.subTest(args=args), patch.object(handoff, "_read", return_value=_sample()), \
                    redirect_stdout(StringIO()) as output, redirect_stderr(StringIO()) as errors:
                self.assertEqual(handoff.main(args, installed_root=Path(".")), 2)
                self.assertFalse(output.getvalue())
                self.assertEqual(json.loads(errors.getvalue()),
                                 dict(status="HOLD", authorized_dispatch=False, release=False))

    def test_schema_and_noncanonical_refusals(self):
        raw = _sample()
        for body in (raw + b"\n", raw[:-1], b"", b"{}",
                     b'{"release":false,' + raw[1:], b" " * 8193):
            with self.assertRaises(ValueError):
                handoff.validate_public(body)
        for method in (lambda d: d.update(schema="other"), lambda d: d.pop("limits"),
                       lambda d: d.update(approval="no"), lambda d: d.update(release=0),
                       lambda d: d.update(formal_acceptance=True),
                       lambda d: d.update(status="VERIFIED"),
                       lambda d: d.update(task_utf8="other", task_sha256=digest(b"other")),
                       lambda d: d["policy"]["cases"].reverse(),
                       lambda d: d["plan"].update(target="another.py"),
                       lambda d: d["plan"].update(diff="not this change"),
                       lambda d: d["plan"].update(policy_sha256="f" * 64)):
            obj = json.loads(raw)
            method(obj)
            obj["plan_sha256"] = digest(wire(obj["plan"]))
            with self.assertRaises(ValueError):
                handoff.validate_public(wire(obj))

    def test_measured_order_and_exact_types_required(self):
        for arm in ("baseline", "candidate"):
            for change in (lambda a: a.update(passed=True),
                           lambda a: a.update(case_count=2.0),
                           lambda a: a.update(policy_sha256="f" * 64),
                           lambda a: a.update(source_sha256="e" * 64),
                           lambda a: a["results"][0].update(observed=2.0),
                           lambda a: a["results"][1].update(observed=12),
                           lambda a: a["results"][1].update(passed=1),
                           lambda a: a["results"].reverse(),
                           lambda a: a["results"].pop()):
                obj = json.loads(_sample())
                change(obj[arm])
                with self.assertRaises(ValueError):
                    handoff.validate_public(wire(obj))

class RetainedReviewPanel(unittest.TestCase):
    def test_exact_workspace_option_envelope(self):
        valid = ["--review-result", "--file", "fixture", "--sha256", "a" * 64]
        self.assertTrue(pane._review_args(valid))
        for invalid in [valid[:-1], valid[:-2], valid + valid[-2:],
                        ["--half", *valid], [*valid[:2], "--sha256", *valid[3:]],
                        [*valid[:-1], "A" * 64]]:
            self.assertFalse(pane._review_args(invalid))

    def test_review_routes_exclude_every_other_local_action(self):
        host = "127.0.0.1:43210"
        for path, length in (("/pair", 21), ("/stop", 54)):
            raw = (f"POST {path} HTTP/1.1\r\nHost: {host}\r\nOrigin: http://{host}\r\n"
                   f"Content-Type: application/x-www-form-urlencoded\r\nContent-Length: {length}").encode()
            self.assertEqual(pane._headers(raw, host, review=True), ("POST", path, length))
            for forbidden in ("/prepare", "/approve", "/preview", "/apply", "/test",
                              "/discover", "/upload", "/restore"):
                with self.assertRaises(pane._Deny):
                    pane._headers(raw.replace(path.encode(), forbidden.encode(), 1), host, review=True)

    def test_single_read_pair_render_order_replay_and_stop(self):
        raw = _sample()
        pin = digest(raw)
        with patch.object(handoff, "_read", return_value=raw) as read:
            verified = handoff.read_verified_result("private-staging-path", Path("."), expected_sha256=pin)
            panel = pane._ReviewPanel(verified, monotonic() + 30)
        read.assert_called_once()
        start = panel.handle("GET", "/", b"")
        self.assertNotIn(pin, start)
        self.assertNotIn('id="task-result-review"', start)
        with self.assertRaises(pane._Deny):
            panel.handle("POST", "/pair", b"code=incorrect")
        code = b"code=" + panel.code.encode()
        html = panel.handle("POST", "/pair", code)
        self.assertIn('id="review-sha256">' + pin, html)
        self.assertIn('id="review-origin">UNVERIFIED / 来源未认证', html)
        self.assertIn('<tr id="review-case-0"><td>4</td><td>2</td><td>2</td><td>MATCH</td>'
                      '<td>2</td><td>MATCH</td></tr>', html)
        self.assertIn('<tr id="review-case-1"><td>5</td><td>3</td><td>2</td><td>MISMATCH</td>'
                      '<td>3</td><td>MATCH</td></tr>', html)
        self.assertNotIn("private-staging-path", html)
        self.assertEqual(html.count("<form "), 1)
        with self.assertRaises(pane._Deny):
            panel.handle("POST", "/pair", code)
        nonce = b"nonce=" + panel.nonce.encode()
        self.assertIn("已停止", panel.handle("POST", "/stop", nonce))
        self.assertIsNone(panel.body)
        with self.assertRaises(pane._Deny):
            panel.handle("POST", "/stop", nonce)

    def test_expired_pair_cannot_reveal_snapshot(self):
        raw = _sample()
        with patch.object(handoff, "_read", return_value=raw):
            panel = pane._ReviewPanel(handoff.read_verified_result(
                "staging", Path("."), expected_sha256=digest(raw)), monotonic() + 30)
        panel.until = monotonic() - 1
        with self.assertRaises(pane._Deny):
            panel.handle("POST", "/pair", b"code=" + panel.code.encode())
