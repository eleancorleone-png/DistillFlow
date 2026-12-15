"""R38 operator CLI: real isolated local stores, synthetic response only."""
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
from distillflow.deepseek import Budget, DeepSeek
from distillflow.local_inference import _save
from distillflow.edit_cli import main as edit


@unittest.skipUnless(os.name == "nt", "R31 Windows file custody")
class ContextEvidenceCLI(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.ledger = self.root / "campaign.sqlite3"
        Budget.initialize(self.ledger)
        self.spec = self.root / "operator-spec.json"
        self.review = self.root / "review.json"
        self.out = self.root / "report.json"
        source = self.root / "blocks_secret.py"
        content = b"def blocks(size):\n    return size // 512\n"
        source.write_bytes(content)
        files = FilePersonal.initialize(self.root / "files.p30db",
                                        principal_id="local", project_id="test")
        delivery = files.deliver(files.approve_new(source, sha256=digest(content),
                                                  length=len(content)))
        label = "blocks_secret.py"
        entry = LocalEntry(label, LocalVersion.from_delivery(delivery))
        manifest = manifest_sha256(files.installation, (entry,))
        self.spec.write_bytes(wire(dict(installation=asdict(files.installation),
                                        files={label: delivery},
                                        task="Fix rounding for partial blocks.",
                                        target=label, symbol="blocks", required=[])))
        self.catalog = ["--spec", str(self.spec), "--manifest-sha256", manifest]
        self.campaign = ["--ledger", str(self.ledger)]

    def generate(self, *, interrupted=False):
        def fake(path, body=None):
            if path == "/user/balance":
                return wire(dict(is_available=True, balance_infos=[dict(
                    currency="CNY", total_balance="3", granted_balance="3", topped_up_balance="0")]))
            self.assertEqual(path, "/chat/completions")
            if interrupted:
                raise OSError("Synthetic lost reply")
            answer = json.dumps(dict(before="size // 512", after="(size + 511) // 512"))
            return wire(dict(model="deepseek-flash", id="fixture-generated", object="chat.completion",
                             choices=[dict(index=0, finish_reason="stop",
                                           message=dict(role="assistant", content=answer))],
                             usage=dict(prompt_tokens=70, completion_tokens=20, total_tokens=90,
                                        prompt_cache_hit_tokens=0, prompt_cache_miss_tokens=70)))
        stdout = io.StringIO()
        with patch("distillflow.deepseek._key", return_value="fixture"), \
                patch("distillflow.deepseek._request", side_effect=fake), \
                contextlib.redirect_stdout(stdout):
            self.assertEqual(edit(["preview", *self.catalog, "--out",
                                   str(self.root / "preview.json")]), 0)
            approved = json.loads(stdout.getvalue())["request_sha256"]
            self.assertEqual(edit(["send", *self.catalog, "--out", str(self.review),
                                   *self.campaign, "--attempt-key", "fixture",
                                   "--approve-public-request", approved]), 2 if interrupted else 0)
        self.review_sha256 = digest(self.review.read_bytes())
        stdout_record = json.loads(stdout.getvalue().splitlines()[-1])
        self.assertEqual(stdout_record["artifact_sha256"], self.review_sha256)
        self.cmd = [*self.catalog, *self.campaign, "--review", str(self.review),
                    "--review-sha256", self.review_sha256, "--out", str(self.out)]
        self.before = self.ledger.read_bytes()

    def cli(self, *args, expected=0):
        env = {k: v for k, v in os.environ.items()
               if k.upper() not in ("DEEPSEEK_API_KEY", "PYTHONPATH", "PYTHONHOME")}
        cmd = [sys.executable, "-B", "-S", "-m", "distillflow.context_evidence_cli"]
        result = subprocess.run(cmd + list(args), env=env, cwd=Path(__file__).resolve().parents[1],
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
        self.assertEqual(expected, result.returncode, result.stdout + result.stderr)
        self.assertEqual(self.before, self.ledger.read_bytes())
        for private in (b"blocks_secret.py", b"size // 512", b"rounding for partial"):
            self.assertNotIn(private, result.stdout + result.stderr)
        return json.loads(result.stdout or result.stderr)

    def test_complete_report_links_review_without_export_and_cannot_be_overwritten(self):
        self.generate()
        info = self.cli(*self.cmd)
        self.assertEqual(info["status"], "BOUND_TO_PROVIDER_COMPLETION")
        self.assertTrue(info["complete"])
        raw = self.out.read_bytes()
        self.assertEqual(info["artifact_sha256"], digest(raw))
        result = json.loads(raw)
        self.assertEqual(result["review_sha256"], self.review_sha256)
        self.assertEqual(result["provider_requests"], 1)
        self.assertFalse(result["authorized_dispatch"])
        self.assertIsNone(result["actual_bill_cny"])
        self.assertTrue(result["usage_receipt_binding"])
        self.assertTrue(result["usage_evidence"]["complete"])
        self.assertEqual(result["usage_evidence"]["totals"]["total"], 90)
        for private in (b"blocks_secret.py", b"size // 512", b"rounding for partial"):
            self.assertNotIn(private, raw)
        self.assertEqual(self.cli(*self.cmd, expected=2)["status"], "HOLD")
        self.assertEqual(raw, self.out.read_bytes())

    def test_review_and_spec_drift_rejected_without_report(self):
        self.generate()
        raw = self.review.read_bytes()
        self.review.write_bytes(raw + b"\n")
        self.assertEqual(self.cli(*self.cmd, expected=2)["status"], "HOLD")
        self.assertFalse(self.out.exists())
        self.review.write_bytes(raw)
        spec = json.loads(self.spec.read_bytes())
        self.spec.write_bytes(wire(dict(spec, task="Fix a different problem.")))
        self.assertEqual(self.cli(*self.cmd, expected=2)["status"], "HOLD")
        self.assertFalse(self.out.exists())

    def test_duplicate_provider_id_holds_even_when_context_is_bound(self):
        self.generate()
        original = json.loads(self.review.read_bytes())["receipt"]
        collision = dict(original, attempt_id=DeepSeek.attempt_id("second-attempt"))
        with Budget.open(self.ledger)._db(write=True) as db:
            _save(db, collision, new=True)
        self.before = self.ledger.read_bytes()
        info = self.cli(*self.cmd, expected=2)
        self.assertEqual(info["status"], "HOLD_USAGE_RECONCILIATION")
        report = json.loads(self.out.read_bytes())
        self.assertTrue(report["context_evidence_complete"])
        self.assertEqual(report["context_evidence_status"], "BOUND_TO_PROVIDER_COMPLETION")
        self.assertFalse(report["usage_receipt_binding"])
        self.assertIsNone(report["usage_evidence"]["totals"])
        self.assertEqual(report["usage_evidence"]["attempts"][0]["status"], "PROVIDER_ID_CONFLICT")

    def test_optional_current_source_is_redacted_and_drift_holds(self):
        self.generate()
        info = self.cli(*self.cmd, "--source-root", str(self.root))
        self.assertTrue(info["complete"])
        raw = self.out.read_bytes()
        checked = json.loads(raw)["current_source_evidence"]
        self.assertEqual(checked["status"], "MATCHED_CURRENT_SELECTION")
        self.assertEqual(checked["sources"][0]["status"], "MATCH")
        self.assertNotIn(b"blocks_secret.py", raw)
        f = self.root / "blocks_secret.py"
        f.write_bytes(f.read_bytes().replace(b"512", b"513"))
        second = self.root / "drift.json"
        args = [*self.cmd[:-1], str(second), "--source-root", str(self.root)]
        info = self.cli(*args, expected=2)
        self.assertEqual(info["status"], "HOLD_CURRENT_SOURCE_UNCONFIRMED")
        report = json.loads(second.read_bytes())
        self.assertIs(report["complete"], False)
        self.assertIs(report["context_evidence_complete"], True)
        self.assertEqual(report["current_source_evidence"]["sources"][0]["status"], "CONTENT_DRIFT")

    def test_retained_unknown_does_not_report_complete(self):
        self.generate(interrupted=True)
        info = self.cli(*self.cmd, expected=2)
        self.assertEqual(info["status"], "HOLD_UNCERTAIN_SEND")
        self.assertFalse(info["complete"])
        receipt = json.loads(self.out.read_bytes())
        self.assertEqual(receipt["state"], "UNKNOWN")
        self.assertIsNone(receipt["provider_requests"])
        self.assertFalse(receipt["authorized_dispatch"])
        self.assertFalse(receipt["usage_receipt_binding"])
        self.assertEqual(receipt["usage_evidence"]["attempts"][0]["status"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
