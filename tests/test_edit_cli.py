"""Exercise the actual CLI and ledger with network transport replaced only."""
import contextlib
from dataclasses import asdict
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import FilePersonal, LocalEntry, LocalVersion, manifest_sha256
from distillflow._ollama import digest, wire
from distillflow.deepseek import Budget
from distillflow.edit_cli import main


@unittest.skipUnless(os.name == "nt", "R31 Windows snapshots")
class EditCLI(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.ledger = self.root / "test.sqlite3"
        self.budget = Budget.initialize(self.ledger)
        self.preview = self.root / "preview.json"
        self.out = self.root / "proposal.json"
        self.spec = self.root / "edit.json"
        self.raw = b"def bump(i):\n    return i - 1\n"
        source = self.root / "drop.txt"
        source.write_bytes(self.raw)
        f = FilePersonal.initialize(self.root / "local.p30db", principal_id="operator", project_id="demo")
        delivery = f.deliver(f.approve_new(source, sha256=digest(self.raw), length=len(self.raw)))
        source.unlink()  # The CLI uses the approved snapshot and requires no source path.
        entry = LocalEntry("app.py", LocalVersion.from_delivery(delivery))
        self.pin = manifest_sha256(f.installation, (entry,))
        self.job = dict(installation=asdict(f.installation), files={"app.py": delivery},
                        task="Increment instead of decrement.", target="app.py", symbol="bump", required=[])
        self.spec.write_bytes(wire(self.job))
        self.common = ["--spec", str(self.spec), "--manifest-sha256", self.pin]
        self.account = ["--ledger", str(self.ledger), "--attempt-key", "job-36"]
        transport = patch("distillflow.deepseek._request", side_effect=self.mock_http)
        self.http = transport.start()
        self.addCleanup(transport.stop)
        key = patch("distillflow.deepseek._key", return_value="transport-fixture")
        self.key = key.start()
        self.addCleanup(key.stop)

    def mock_http(self, path, body=None):
        if path == "/user/balance":
            return wire(dict(is_available=True, balance_infos=[dict(
                currency="CNY", total_balance="3", granted_balance="3", topped_up_balance="0")]))
        self.assertEqual(path, "/chat/completions")
        self.assertEqual(digest(body), self.sha)
        self.assertEqual(json.loads(self.out.read_bytes())["status"], "HOLD")
        if self.uncertain:
            raise OSError("reply lost")
        text = json.dumps({"before": "i - 1", "after": "i + 1"})
        return wire(dict(model="deepseek-flash", id="test-id", object="chat.completion",
                         choices=[dict(index=0, finish_reason="stop",
                                       message=dict(role="assistant", content=text))],
                         usage=dict(prompt_tokens=70, completion_tokens=20, total_tokens=90,
                                    prompt_cache_hit_tokens=0, prompt_cache_miss_tokens=70)))

    def invoke(self, *args, expected=0):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual(main([*args, *self.common]), expected, out.getvalue())
        self.assertNotIn("return i", out.getvalue())
        return json.loads(out.getvalue().splitlines()[-1])

    def plan(self, uncertain=False):
        self.uncertain = uncertain
        result = self.invoke("preview", "--out", str(self.preview))
        self.sha = result["request_sha256"]
        self.assertEqual(result["artifact_sha256"], digest(self.preview.read_bytes()))
        self.assertEqual(self.sha, digest(json.loads(self.preview.read_bytes())["request_utf8"].encode()))
        self.http.assert_not_called()
        self.key.assert_not_called()
        self.send = ["send", *self.account, "--approve-public-request", self.sha, "--out", str(self.out)]

    def assert_cap_hold_without_side_effects(self, *args, parser_error=False):
        original = self.ledger.read_bytes()
        names = {item.name for item in self.root.iterdir()}
        if parser_error:
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                with self.assertRaises(SystemExit) as exc:
                    main([*args, *self.common])
            self.assertEqual(exc.exception.code, 2)
        else:
            self.assertEqual(self.invoke(*args, expected=2)["status"], "HOLD")
        self.assertFalse(self.out.exists())
        self.assertEqual(self.ledger.read_bytes(), original)
        self.assertEqual({item.name for item in self.root.iterdir()}, names)
        self.http.assert_not_called()
        self.key.assert_not_called()

    def test_attempt_cap_refuses_before_review_or_credentials(self):
        self.plan()
        for amount in ("0.02", "2.249999999"):
            with self.subTest(amount=amount):
                self.assert_cap_hold_without_side_effects(*self.send, "--attempt-cap-cny", amount)
        with patch("distillflow.edit_cli.CodeEdit.check_budget_admission") as check:
            changed = [("0" if self.sha[0] != "0" else "1") + self.sha[1:] if value == self.sha
                       else value for value in self.send]
            self.assert_cap_hold_without_side_effects(*changed, "--attempt-cap-cny", "2.25")
            check.assert_not_called()

    def test_attempt_cap_rejects_ambiguous_or_malformed_input(self):
        self.plan()
        for amount in ("", "0", "00.02", "+0.02", "-0.02", "2e-2", "0.0200000001", "100.01"):
            with self.subTest(amount=amount):
                self.assert_cap_hold_without_side_effects(*self.send, "--attempt-cap-cny=" + amount, parser_error=True)
        self.assert_cap_hold_without_side_effects(
            *self.send, "--attempt-cap-cny", "0.02", "--attempt-cap-cny", "2.25", parser_error=True)

    def test_attempt_cap_boundary_and_completed_attempt_no_replay(self):
        self.plan()
        args = [*self.send, "--attempt-cap-cny", "2.25"]
        self.assertEqual(self.invoke(*args)["status"], "PROPOSAL_READY")
        self.assertEqual([call.args[0] for call in self.http.call_args_list],
                         ["/user/balance", "/chat/completions"])
        self.out.unlink()
        self.key.reset_mock()
        self.http.reset_mock()
        before = self.ledger.read_bytes()
        self.assertEqual(self.invoke(*args, expected=2)["status"], "HOLD")
        self.assertEqual(self.ledger.read_bytes(), before)
        self.http.assert_not_called()
        self.key.assert_not_called()
        self.out.unlink(missing_ok=True)
        newer = ["job-36-new" if value == "job-36" else value for value in args]
        with patch("distillflow.deepseek._LIMIT", 2_250_000_000):
            self.assert_cap_hold_without_side_effects(*newer)

    def test_attempt_cap_fresh_key_cannot_get_past_existing_unknown(self):
        self.plan(uncertain=True)
        args = [*self.send, "--attempt-cap-cny", "2.25"]
        self.assertEqual(self.invoke(*args, expected=2)["status"], "HOLD")
        self.assertEqual(self.budget.summary()["unresolved"], 1)
        self.assertEqual([call.args[0] for call in self.http.call_args_list],
                         ["/user/balance", "/chat/completions"])
        self.out.unlink()
        self.key.reset_mock()
        self.http.reset_mock()
        newer = ["job-36-new" if value == "job-36" else value for value in args]
        self.assert_cap_hold_without_side_effects(*newer)

    def test_plan_subprocess(self):
        cmd = [sys.executable, "-B", "-S", "-m", "distillflow.edit_cli", "preview",
               *self.common, "--out", str(self.preview)]
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True,
                                cwd=Path(__file__).resolve().parents[1], timeout=15,
                                env={k:v for k,v in os.environ.items() if k.upper() != "DEEPSEEK_API_KEY"})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "PREVIEW")

    def test_review_no_replay_and_readonly_accounting(self):
        self.plan()
        self.assertEqual(self.invoke(*self.send)["status"], "PROPOSAL_READY")
        data = json.loads(self.out.read_bytes())
        self.assertEqual(data["proposed_utf8"].encode(), self.raw.replace(b"-", b"+"))
        self.assertEqual(data["source_sha256"], digest(self.raw))
        self.assertEqual(data["proposed_sha256"], digest(data["proposed_utf8"].encode()))
        self.assertIsNone(data["receipt"]["priced_cny"]["actual"])
        self.assertEqual(self.http.call_count, 2)
        self.http.reset_mock()
        self.key.reset_mock()
        self.out.unlink()
        state = self.invoke("reconcile", *self.account, expected=2)
        self.assertEqual((state["ledger_status"], state["status"]), ("COMPLETE", "HOLD"))
        self.assertEqual(state["reason"], "PROPOSAL_UNAVAILABLE")
        self.assertIs(state["usage_receipt_binding"], True)
        self.assertEqual(state["usage"], data["receipt"]["usage"])
        self.assertEqual(state["priced_cny"], data["receipt"]["priced_cny"])
        self.assertIs(state["authorized_dispatch"], False)
        self.assertFalse(self.out.exists())
        self.invoke(*self.send, expected=2)
        self.http.assert_not_called()
        self.key.assert_not_called()

    def test_unknown_remains_hold(self):
        self.plan(uncertain=True)
        self.assertEqual(self.invoke(*self.send, expected=2)["status"], "HOLD")
        self.assertEqual(self.budget.summary()["unresolved"], 1)
        state = self.invoke("reconcile", *self.account, expected=2)
        self.assertEqual((state["status"], state["ledger_status"]), ("HOLD", "UNKNOWN"))
        self.assertIs(state["usage_receipt_binding"], False)
        self.assertIsNone(state["usage"])
        self.assertIsNone(state["priced_cny"])
        self.assertEqual(self.http.call_count, 2)

    def test_lost_review_does_not_use_duplicate_provider_receipt(self):
        self.plan()
        self.assertEqual(self.invoke(*self.send)["status"], "PROPOSAL_READY")
        self.out.unlink()
        second = ["--ledger", str(self.ledger), "--attempt-key", "job-36-second"]
        self.assertEqual(self.invoke("send", *second, "--approve-public-request", self.sha,
                                     "--out", str(self.out))["status"], "PROPOSAL_READY")
        self.out.unlink()
        ledger = self.ledger.read_bytes()
        self.http.reset_mock()
        self.key.reset_mock()
        state = self.invoke("reconcile", *self.account, expected=2)
        self.assertEqual((state["status"], state["reason"], state["ledger_status"]),
                         ("HOLD", "PROPOSAL_UNAVAILABLE", "COMPLETE"))
        self.assertIsNone(state["usage"])
        self.assertIsNone(state["priced_cny"])
        self.assertIs(state["usage_receipt_binding"], False)
        self.assertEqual(state["reconciliation_status"], "HOLD_USAGE_RECONCILIATION")
        self.assertIs(state["authorized_dispatch"], False)
        self.assertFalse(self.out.exists())
        self.assertEqual(self.ledger.read_bytes(), ledger)
        self.http.assert_not_called()
        self.key.assert_not_called()

    def test_refuse_overwrite_and_changed_request_before_approval(self):
        self.plan()
        self.out.write_bytes(b"must survive")
        self.invoke(*self.send, expected=2)
        self.assertEqual(self.out.read_bytes(), b"must survive")
        self.out.unlink()
        self.job["task"] += " Changed!"
        self.spec.write_bytes(wire(self.job))
        self.invoke(*self.send, expected=2)
        self.assertFalse(self.out.exists())
        self.http.assert_not_called()
        self.key.assert_not_called()

    def test_wrong_pin_alias_duplicate_json_key_and_hard_link(self):
        args = ["preview", "--out", str(self.preview)]
        self.common[-1] = "0" * 64
        with patch("distillflow.edit_cli.FilePersonal") as ctor:
            self.invoke(*args, expected=2)
            ctor.assert_not_called()
        self.common[-1] = self.pin
        self.invoke("preview", "--out", str(self.root / ".." / "alias.json"), expected=2)
        self.spec.write_bytes(b'{"task":"different",' + wire(self.job)[1:])
        self.invoke(*args, expected=2)
        self.spec.write_bytes(wire(self.job))
        (self.root / "alias.json").hardlink_to(self.spec)
        self.invoke(*args, expected=2)
        self.assertFalse(self.preview.exists())
        self.http.assert_not_called()
