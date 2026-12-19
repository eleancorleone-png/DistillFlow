"""No external traffic: transport patched; real R31 + R32 on Windows."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from distillflow import (FilePersonal, InferenceError, LocalContext, LocalEntry,
                         LocalVersion, manifest_sha256)
from distillflow.deepseek import Budget, DeepSeek, _normalize, _request
from distillflow._ollama import wire, digest


MODEL = "deepseek-flash"
DATA = b"x = 42\n"


def reply():
    return dict(model=MODEL, id="test-id", object="chat.completion",
                choices=[dict(index=0, finish_reason="stop",
                              message=dict(role="assistant", content="synthetic-answer"))],
                usage=dict(prompt_tokens=1000, completion_tokens=100, total_tokens=1100,
                           prompt_cache_hit_tokens=800, prompt_cache_miss_tokens=200,
                           prompt_tokens_details={"cached_tokens": 800},
                           completion_tokens_details={"reasoning_tokens": 50}))


class Normalization(unittest.TestCase):
    def test_cache_and_reasoning_not_double_billed(self):
        raw = wire(reply())
        text, r = _normalize(raw, MODEL, 1024)
        self.assertEqual(text, "synthetic-answer")
        self.assertEqual(r["usage"], dict(input=1000, cached_input=800, uncached_input=200,
                                           output=100, reasoning=50, safety=None, total=1100))
        self.assertEqual(r["priced_cny"], dict(peak="0.001232000", off_peak="0.000616000",
                                                actual=None))
        obj = reply()
        obj["model"] = "deepseek-v4-pro"
        del obj["usage"]["completion_tokens_details"]
        obj["choices"][0]["finish_reason"] = "length"
        _, r = _normalize(wire(obj), obj["model"], 1024)
        self.assertEqual(r["priced_cny"]["peak"], "0.004740000")
        self.assertEqual(r["finish"], "length")
        self.assertIsNone(r["usage"]["reasoning"])

    def test_bad_usage(self):
        for field, bad in (("prompt_cache_hit_tokens", True),
                           ("prompt_cache_miss_tokens", 199),
                           ("prompt_tokens_details", {"cached_tokens": 1}),
                           ("completion_tokens_details", {"reasoning_tokens": 101}),
                           ("total_tokens", 1000), ("prompt_tokens", -1),
                           ("completion_tokens", 99.0)):
            obj = reply()
            obj["usage"][field] = bad
            with self.subTest(field=field), self.assertRaises(InferenceError):
                _normalize(wire(obj), MODEL, 1024)
        for raw in [wire(dict(reply(), model="different")), wire(reply()),
                    b'{"id":"x","id":"y"}']:
            with self.assertRaises(InferenceError):
                _normalize(raw, MODEL, 50)

    @patch("distillflow.deepseek._key", return_value="transport-fixture")
    @patch("distillflow.deepseek.HTTPSConnection")
    def test_no_redirect_or_retry(self, https, unused):
        conn = https.return_value
        response = conn.getresponse.return_value.__enter__.return_value
        response.status = 307
        with self.assertRaisesRegex(InferenceError, "HTTP_307"):
            _request("/chat/completions", b"{}")
        self.assertEqual(https.call_args.args[0], "api.deepseek.com")
        self.assertTrue(https.call_args.kwargs["context"].check_hostname)
        self.assertEqual(conn.request.call_count, 1)
        with self.assertRaises(InferenceError):
            _request("https://example.invalid", b"{}")
        self.assertEqual(conn.request.call_count, 1)


@unittest.skipUnless(os.name == "nt", "Windows native FILE")
class Product(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path.cwd(), prefix="adapter-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        files = FilePersonal.initialize(self.root / "p.p30db", principal_id="op", project_id="p")
        self.pin = files.installation
        path = self.root / "source.py"
        path.write_bytes(DATA)
        token = files.approve_new(path, sha256=digest(DATA), length=len(DATA))
        entries = (LocalEntry("main.py", LocalVersion.from_delivery(files.deliver(token))),)
        self.view = LocalContext.open(files, retained_installation=self.pin, entries=entries,
                                      expected_manifest_sha256=manifest_sha256(self.pin, entries))
        self.addCleanup(self.view.close)
        self.path = self.root / "campaign.sqlite3"
        self.budget = Budget.initialize(self.path)
        self.sdk = DeepSeek(installation=self.pin, budget=self.budget)
        self.args = dict(task="Explain main", selection=(("main.py", 0, len(DATA)),),
                         public_data=True, attempt_key="r34-test")
        self.sent = []
        self.answer = wire(reply())
        self.balance = "50.00"
        self.requests = self.enterContext(patch("distillflow.deepseek._request", side_effect=self.send))
        self.credential = self.enterContext(patch("distillflow.deepseek._key", return_value="no-live-credentials"))

    def send(self, path, body=None):
        if path == "/user/balance":
            return wire(dict(is_available=True,
                             balance_infos=[dict(total_balance=self.balance, currency="CNY",
                                                 granted_balance="0", topped_up_balance=self.balance)]))
        if path == "/models":
            return wire(dict(data=[{"id": MODEL}, {"id": "not-priced"}]))
        self.assertEqual(path, "/chat/completions")
        self.sent.append(body)
        self.assertEqual(Budget.open(self.path).summary()["unresolved"], 1)
        if not self.answer:
            raise TimeoutError("not-for-logs")
        return self.answer

    def approve(self, **changes):
        return self.sdk.approve_new(self.view, **{**self.args, **changes})

    def test_public_request_reconciliation(self):
        self.assertEqual(self.sdk.models(), [MODEL])
        a = self.approve(estimate=(100, 30))
        self.assertFalse(self.sent)
        result = self.sdk.generate(a)
        r = result["receipt"]
        self.assertEqual((r["status"], r["generate_requests"]), ("COMPLETE", 1))
        self.assertEqual(r["estimate"], dict(input=100, output=30))
        self.assertEqual(result["raw"], self.answer)
        self.assertEqual(self.sent, [a.payload])
        self.assertEqual(json.loads(a.payload),
                         dict(model=MODEL, temperature=0, stream=False, thinking={"type":"disabled"},
                              max_tokens=1024, response_format={"type":"json_object"},
                              messages=[{"role":"user","content":"--- main.py (current, byte 0) ---\n"
                                        "x = 42\n\n--- Task ---\nExplain main"}]))
        restarted = DeepSeek(installation=self.pin, budget=Budget.open(self.path))
        self.assertEqual(restarted.reconcile(a.attempt_id, receipt=r), r)
        self.assertEqual(self.budget.summary()["peak_plus_holds_cny"], "0.001232000")
        for marker in (b"synthetic-answer", b"no-live", b"main.py", b"Explain main"):
            self.assertNotIn(marker, self.path.read_bytes())
        forged = deepcopy(r)
        forged["generate_requests"] = True
        with self.assertRaises(InferenceError):
            restarted.reconcile(a.attempt_id, receipt=forged)
        with self.assertRaisesRegex(InferenceError, "ATTEMPT_EXISTS"):
            restarted.approve_new(self.view, **self.args)
        with self.assertRaises(InferenceError):
            self.sdk.generate(a)

    def test_scope_and_options(self):
        other = DeepSeek(installation=replace(self.pin, project_id="b"), budget=self.budget)
        a = self.approve()
        for action in (lambda: other.reconcile(a.attempt_id),
                       lambda: other.generate(a),
                       lambda: other.approve_new(self.view, **self.args),
                       lambda: Budget.initialize(self.path)):
            with self.assertRaises(InferenceError):
                action()
        for change in (dict(model="any"), dict(max_tokens=True), dict(max_tokens=8193),
                       dict(public_data=1), dict(estimate=(1,False)), dict(thinking=1),
                       dict(json_output=1), dict(attempt_key="")):
            with self.assertRaises(InferenceError):
                self.approve(**change)
        self.assertFalse(self.sent)

    def test_attempt_cap_rejects_invalid_and_inadequate_reserve_without_mutation(self):
        before = self.path.read_bytes()
        for cap in (None, True, False, 0, -1, 2.25, "2250000000", 100_000_000_001):
            with self.subTest(cap=cap), self.assertRaisesRegex(InferenceError, "^ATTEMPT_CAP$"):
                self.approve(attempt_cap_nano=cap)
        for cap in (20_000_000, 2_249_999_999):
            with self.subTest(cap=cap), self.assertRaisesRegex(InferenceError, "^ATTEMPT_CAP_HOLD$"):
                self.approve(attempt_cap_nano=cap)
        self.assertIsNone(self.sdk.check_budget_admission(model=MODEL, attempt_cap_nano=2_250_000_000))
        self.assertIsNone(self.sdk.check_budget_admission(model=MODEL, attempt_cap_nano=2_250_000_001))
        self.assertEqual(self.path.read_bytes(), before)
        self.requests.assert_not_called()
        self.credential.assert_not_called()

    def test_attempt_cap_exact_boundary_persists_with_request_and_no_replay(self):
        cap = 2_250_000_000
        approved = self.approve(attempt_cap_nano=cap)
        self.requests.assert_not_called()
        self.credential.assert_not_called()
        reopened = DeepSeek(installation=self.pin, budget=Budget.open(self.path))
        self.assertEqual(reopened.reconcile(approved.attempt_id)["attempt_cap_nano"], cap)
        self.assertEqual(reopened.reconcile(approved.attempt_id)["request_sha256"], digest(approved.payload))
        result = self.sdk.generate(approved)["receipt"]
        self.assertEqual((result["status"], result["attempt_cap_nano"]), ("COMPLETE", cap))
        self.assertEqual(self.sent, [approved.payload])
        self.assertEqual(reopened.reconcile(approved.attempt_id, receipt=result), result)
        altered = dict(result, attempt_cap_nano=cap + 1)
        with self.assertRaises(InferenceError):
            reopened.reconcile(approved.attempt_id, receipt=altered)
        self.requests.reset_mock()
        self.credential.reset_mock()
        with self.assertRaises(InferenceError):
            self.sdk.generate(approved)
        self.requests.assert_not_called()
        self.credential.assert_not_called()

    def test_attempt_cap_generate_rechecks_spend_without_credentials_or_balance(self):
        cap = 2_250_000_000
        scoped = DeepSeek(installation=self.pin, budget=Budget.open(self.path, peak_ceiling_nano=cap))
        approved = scoped.approve_new(self.view, **{**self.args, "attempt_key": "capped",
                                                  "attempt_cap_nano": cap})
        self.sdk.generate(self.approve(task="Different task"))
        self.requests.reset_mock()
        self.credential.reset_mock()
        before = self.path.read_bytes()
        with self.assertRaisesRegex(InferenceError, "^BUDGET_HOLD$"):
            scoped.generate(approved)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(scoped.reconcile(approved.attempt_id)["status"], "APPROVED")
        self.requests.assert_not_called()
        self.credential.assert_not_called()

    def test_attempt_cap_generate_rechecks_at_reservation_after_balance(self):
        cap = 2_250_000_000
        scoped = DeepSeek(installation=self.pin, budget=Budget.open(self.path, peak_ceiling_nano=cap))
        approved = scoped.approve_new(self.view, **{**self.args, "attempt_key": "capped",
                                                  "attempt_cap_nano": cap})
        other = self.approve(task="Budget changes while scoped checks the balance")

        def change_budget_before_reserve():
            self.assertEqual(self.sdk.generate(other)["receipt"]["status"], "COMPLETE")
            return {"is_available": True, "total_balance": "50"}

        with patch.object(scoped, "account_balance", side_effect=change_budget_before_reserve) as checked:
            with self.assertRaisesRegex(InferenceError, "^BUDGET_HOLD$"):
                scoped.generate(approved)
            checked.assert_called_once_with()
        self.assertEqual(self.sent, [other.payload])
        self.assertEqual(scoped.reconcile(approved.attempt_id)["status"], "APPROVED")
        self.assertEqual(self.budget.summary()["unresolved"], 0)

    def test_atomic_budget_guard(self):
        a = self.approve()
        self.balance = "2.1"
        with self.assertRaisesRegex(InferenceError, "INSUFFICIENT_BALANCE"):
            self.sdk.generate(a)
        self.balance = "50"
        with patch("distillflow.deepseek._LIMIT", 2249999999):
            with self.assertRaisesRegex(InferenceError, "BUDGET_HOLD"):
                self.sdk.generate(a)
        self.assertFalse(self.sent)
        def call(_):
            try:
                return self.sdk.generate(a)["receipt"]["status"]
            except InferenceError:
                return "refused"
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual(sorted(pool.map(call, range(4))), ["COMPLETE"] + 3*["refused"])
        self.assertEqual(len(self.sent), 1)
        with patch("distillflow.deepseek._LIMIT", 2250000000):
            with self.assertRaisesRegex(InferenceError, "BUDGET_HOLD"):
                self.sdk.generate(self.approve(attempt_key="second"))
        self.assertEqual(len(self.sent), 1)

    def test_reopened_scoped_ceiling_counts_history_and_reserve(self):
        self.sdk.generate(self.approve())
        budget = Budget.open(self.path, peak_ceiling_nano=2_250_000_000)
        sdk = DeepSeek(installation=self.pin, budget=budget)
        self.assertEqual(budget.summary()["peak_plus_holds_cny"], "0.001232000")
        self.assertEqual(budget.summary()["ceiling_cny"], "2.250000000")
        request = sdk.approve_new(self.view, **{**self.args, "attempt_key":"scoped-new"})
        with self.assertRaisesRegex(InferenceError, "BUDGET_HOLD"):
            sdk.generate(request)
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(Budget.open(self.path).summary()["complete"], 1)
        for ceiling in (True, 0, -1, 100_000_000_001):
            with self.assertRaisesRegex(InferenceError, "SCOPED_BUDGET"):
                Budget.open(self.path, peak_ceiling_nano=ceiling)

    def test_timeout_is_durable_unknown(self):
        self.answer = None
        a = self.approve()
        r = self.sdk.generate(a)["receipt"]
        self.assertEqual(r["failure"], "TimeoutError")
        self.assertIsNone(r["usage"])
        self.assertIsNone(r["generate_requests"])
        self.assertEqual(r["status"], "UNKNOWN")
        self.assertEqual(Budget.open(self.path).summary()["peak_plus_holds_cny"], "2.250000000")
        with self.assertRaisesRegex(InferenceError, "BUDGET_HOLD"):
            self.sdk.generate(self.approve(attempt_key="other"))
        self.assertEqual(len(self.sent), 1)
        self.assertNotIn(b"not-for-logs", self.path.read_bytes())

    def test_commit_failure_after_send(self):
        a = self.approve()
        db = sqlite3.connect(self.path)
        try:
            db.execute("""CREATE TRIGGER fail BEFORE UPDATE ON attempts
                        WHEN instr(NEW.body,'COMPLETE')>0
                        BEGIN SELECT RAISE(ABORT, 'test rollback'); END""")
            with self.assertRaisesRegex(InferenceError, "LEDGER_HOLD"):
                self.sdk.generate(a)
        finally:
            db.close()
        self.assertEqual(self.sdk.reconcile(a.attempt_id)["status"], "UNKNOWN")
        self.assertEqual(self.budget.summary()["unresolved"], 1)
        self.assertEqual(len(self.sent), 1)
