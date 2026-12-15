"""Exercise both Windows operators with real local stores; HTTP only is synthetic."""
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
from distillflow.edit_cli import main as edit


@unittest.skipUnless(os.name == "nt", "R31 Windows snapshots")
class PatchCLI(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.work = self.root / "private"
        self.work.mkdir()
        self.ledger = self.root / "test.sqlite3"
        self.budget = Budget.initialize(self.ledger)
        self.spec = self.root / "edit.json"
        self.review = self.root / "review.json"
        self.policy = self.root / "cases.json"
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        self.source = self.workspace / "blocks.py"
        self.before = b"def blocks(size):\n    return size // 512\n"
        self.source.write_bytes(self.before)
        f = FilePersonal.initialize(self.root / "local.p30db", principal_id="operator",
                                    project_id="blocks")
        delivery = f.deliver(f.approve_new(self.source, sha256=digest(self.before),
                                           length=len(self.before)))
        entry = LocalEntry("blocks.py", LocalVersion.from_delivery(delivery))
        pin = manifest_sha256(f.installation, (entry,))
        self.spec.write_bytes(wire(dict(installation=asdict(f.installation),
                                        files={"blocks.py": delivery},
                                        task="Count blocks, rounding up for a partial block.",
                                        target="blocks.py", symbol="blocks", required=[])))
        self.policy.write_bytes(wire(dict(symbol="blocks", timeout_ms=5000, cases=[
            dict(args=[0], expected=0), dict(args=[512], expected=1),
            dict(args=[513], expected=2), dict(args=[777], expected=2)])))
        self.catalog = ["--spec", str(self.spec), "--manifest-sha256", pin]
        self.common = ["--root", str(self.work), "--transaction-id", "block-test"]

    def generate(self, replacement="(size + 511) // 512"):
        def fake(path, body=None):
            if path == "/user/balance":
                return wire(dict(is_available=True, balance_infos=[dict(
                    currency="CNY", total_balance="3", granted_balance="3", topped_up_balance="0")]))
            self.assertEqual(path, "/chat/completions")
            text = json.dumps(dict(before="size // 512", after=replacement))
            return wire(dict(model="deepseek-flash", id="fixture-id", object="chat.completion",
                             choices=[dict(index=0, finish_reason="stop",
                                           message=dict(role="assistant", content=text))],
                             usage=dict(prompt_tokens=70, completion_tokens=20, total_tokens=90,
                                        prompt_cache_hit_tokens=0, prompt_cache_miss_tokens=70)))

        out = io.StringIO()
        with patch("distillflow.deepseek._key", return_value="fixture"), \
                patch("distillflow.deepseek._request", side_effect=fake), \
                contextlib.redirect_stdout(out):
            self.assertEqual(edit(["preview", *self.catalog, "--out",
                                   str(self.root / "preview.json")]), 0)
            request = json.loads(out.getvalue())["request_sha256"]
            self.assertEqual(edit(["send", *self.catalog, "--out", str(self.review),
                                   "--ledger", str(self.ledger), "--attempt-key", "fixture",
                                   "--approve-public-request", request]), 0)
        self.pin = json.loads(out.getvalue().splitlines()[-1])["artifact_sha256"]
        self.inputs = [*self.catalog, "--ledger", str(self.ledger), "--source", str(self.source),
                       "--source-root", str(self.workspace), "--policy", str(self.policy),
                       "--review", str(self.review),
                       "--review-sha256", self.pin]
        self.spent = self.ledger.read_bytes()

    def cli(self, action, *args, expected=0):
        result = subprocess.run(
            [sys.executable, "-B", "-S", "-m", "distillflow.patch_cli", action,
             *self.common, *args], stdin=subprocess.DEVNULL, capture_output=True,
            cwd=Path(__file__).resolve().parents[1], timeout=30,
            env={k: v for k, v in os.environ.items() if k.upper() != "DEEPSEEK_API_KEY"})
        self.assertEqual(result.returncode, expected, (result.stdout, result.stderr))
        self.assertNotIn(b"return size", result.stdout + result.stderr)
        self.assertEqual(self.ledger.read_bytes(), self.spent)
        return json.loads(result.stdout or result.stderr)

    def plan(self):
        p = self.cli("preview", *self.inputs)
        self.assertEqual(p["status"], "PREVIEW")
        self.assertNotEqual(p["test_sha256"], p["apply_sha256"])
        self.assertFalse(list(self.work.iterdir()))
        self.approvals = ["--approve-apply", p["apply_sha256"], "--approve-test", p["test_sha256"]]
        self.lookup = ["--intent-sha256", p["intent_sha256"]]

    def test_two_approvals_private_delivery_and_readback_without_review(self):
        self.generate()
        self.plan()
        swapped = ["--approve-test", self.approvals[1], "--approve-apply", self.approvals[3]]
        self.assertEqual(self.cli("execute", *self.inputs, *swapped, expected=2)["status"], "HOLD")
        self.assertFalse(list(self.work.iterdir()))
        result = self.cli("execute", *self.inputs, *self.approvals)
        self.assertEqual(result["status"], "VERIFIED")
        delivery = Path(result["delivery"]).resolve()
        self.assertIn(self.work, delivery.parents)
        self.assertEqual(delivery.read_bytes(), self.before.replace(b"size //", b"(size + 511) //"))
        self.assertEqual(self.source.read_bytes(), self.before)
        self.review.unlink()
        self.assertEqual(self.cli("status", *self.lookup)["status"], "VERIFIED")
        self.assertEqual(self.cli("preview", *self.inputs, expected=2)["status"], "HOLD")

    def test_bad_logic_restored(self):
        self.generate("(size + 510) // 512")
        self.plan()
        result = self.cli("execute", *self.inputs, *self.approvals, expected=2)
        self.assertEqual(result["status"], "RESTORED")
        self.assertTrue(result["restored"])
        self.assertIsNone(result["delivery"])
        self.assertEqual(self.cli("recover", *self.lookup, expected=2)["status"], "RESTORED")
        self.assertEqual(self.source.read_bytes(), self.before)

    def test_drift_never_authorized(self):
        self.generate()
        self.plan()
        for path in (self.spec, self.policy, self.review, self.source):
            before = path.read_bytes()
            if path == self.spec:
                path.write_bytes(wire(dict(json.loads(before), task="Different task.")))
            elif path == self.policy:
                path.write_bytes(wire(dict(json.loads(before), timeout_ms=4000)))
            else:
                path.write_bytes(before + b"\n")
            self.assertEqual(self.cli("execute", *self.inputs, *self.approvals,
                                      expected=2)["status"], "HOLD")
            self.assertEqual(list(self.work.iterdir()), [])
            path.write_bytes(before)

    def test_source_workspace_must_be_distinct_and_contain_target(self):
        self.generate()
        self.plan()
        disjoint = self.root / "other-project"
        disjoint.mkdir()
        for other in (self.root, self.work, disjoint):
            bad = [str(other) if item == str(self.workspace) else item for item in self.inputs]
            self.assertEqual(self.cli("preview", *bad, expected=2)["status"], "HOLD")
            self.assertEqual(self.cli("execute", *bad, *self.approvals,
                                      expected=2)["status"], "HOLD")
        # Check both overlap directions, including a private sibling of the
        # source file that would be safe by file containment alone.
        nested = self.workspace / "inside"
        nested.mkdir()
        sandbox = self.common[1]
        try:
            for overlapping in (self.root, nested):
                self.common[1] = str(overlapping)
                self.assertEqual(self.cli("preview", *self.inputs, expected=2)["status"], "HOLD")
                self.assertEqual(self.cli("execute", *self.inputs, *self.approvals,
                                          expected=2)["status"], "HOLD")
        finally:
            self.common[1] = sandbox
        self.assertFalse(list(nested.iterdir()))
        self.assertFalse(list(self.work.iterdir()))
        self.assertFalse(list(self.workspace.glob("tx-*")))
        self.assertFalse(list(self.root.glob("tx-*")))
        self.assertEqual(self.source.read_bytes(), self.before)
