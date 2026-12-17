"""034 fixed retained follow-up: separate current assent and native scope."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import os
import tempfile
import unittest
from unittest.mock import patch

from distillflow import edit_cli as cli
from distillflow import retained_followup as rf
from distillflow._ollama import InferenceError, digest


class Consent(unittest.TestCase):
    def test_challenge_resists_old_scope_reuse_and_does_not_renew(self):
        seen = []
        with patch.object(rf.ui, "_emit", side_effect=seen.append), \
                patch.object(rf.ui, "_fresh_challenge", return_value="a"*64), \
                patch.object(rf.ui, "_now", return_value=10) as clock, \
                patch.object(rf.ui, "_read_line", side_effect=lambda _: seen[0]["confirm"].encode()):
            alive = rf._confirm({"task": rf._NEW}, ["first-output"])
            with self.assertRaises(InferenceError):
                rf._confirm({"task": rf._NEW}, ["different-output"])
            self.assertNotEqual(seen[0]["confirm"], seen[1]["confirm"])
            self.assertLess(len(seen[0]["confirm"]) + 2, rf.ui._MAX_LINE)
            clock.return_value = 10 + rf.ui._INPUT_SECONDS
            with self.assertRaises(InferenceError):
                alive()

    def test_confirmation_cannot_be_silent_or_prewritten(self):
        with patch.object(rf.ui, "_emit"):
            for reply in (None, b"yes", b"CANCEL", b"CONFIRM RETAINED", b"\r"):
                with self.subTest(reply=reply), patch.object(rf.ui, "_read_line", return_value=reply):
                    with self.assertRaises(InferenceError):
                        rf._confirm({"task": rf._NEW}, ["output"])

    def test_followup_never_falls_back_to_ordinary_preview(self):
        flag = "--retained-followup-task"
        args = ["preview", "--spec", "edit-spec.json", "--manifest-sha256", "1"*64,
                "--out", "review.json", flag, rf._NEW]
        pin = ["--expected-edit-intent-sha256", "2"*64]
        with patch.object(cli, "_run") as old, patch.object(rf, "run") as new:
            for bad in (args, args + pin + [flag, rf._NEW], args + pin + ["--context", "original"],
                        ["send"] + args[1:] + pin, args + pin + ["--ledger", "unrelated"],
                        args[:-2] + pin + ["--retained-followup", rf._NEW]):
                out, err = StringIO(), StringIO()
                with self.subTest(args=bad), redirect_stdout(out), redirect_stderr(err):
                    self.assertEqual(cli.main(bad), 2)
                    self.assertEqual(out.getvalue(), "")
                    self.assertNotIn(rf._NEW, err.getvalue())
                    self.assertIn("EDIT_INTENT_PIN_UNAVAILABLE", err.getvalue())
            old.assert_not_called()
            new.assert_not_called()


@unittest.skipUnless(os.name == "nt", "R30 dedicated Windows store")
class DedicatedStore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.source = root / "main.py"
        self.source.write_bytes(rf._MAIN)
        self.writer = cli.FilePersonal.initialize(root / "local.p30db",
                                                   principal_id="operator", project_id=rf._PROJECT)
        self.pin = self.writer.installation
        self.receipt = self.deliver()
        self.entries = (cli.LocalEntry("main.py", cli.LocalVersion.from_delivery(self.receipt)),)
        self.manifest = cli.manifest_sha256(self.pin, self.entries)
        self.engine = cli._engine()

    def deliver(self):
        return self.writer.deliver(self.writer.approve_new(
            self.source, sha256=digest(rf._MAIN), length=len(rf._MAIN)))

    def test_no_source_needed_for_exact_recovery(self):
        self.source.unlink()
        with patch.object(self.engine, "read_source", side_effect=AssertionError) as source:
            with rf._single_delivery(self.engine, self.pin, self.receipt):
                out = rf._compile(self.pin, self.entries, self.manifest, rf._NEW)
            self.assertEqual(out["status"], "RETAINED_REVIEW")
            self.assertTrue(out["historical_snapshot"])
            self.assertFalse(out["authorized_dispatch"])
            self.assertEqual(out["source_sha256"], digest(rf._MAIN))
            self.assertEqual(out["request_sha256"], digest(out["request_utf8"].encode()))
            source.assert_not_called()

    def test_extra_delivery_denied_before_payload_audit(self):
        other = self.deliver()
        self.assertNotEqual(other["task"], self.receipt["task"])
        self.assertEqual(cli.manifest_sha256(self.pin, self.entries), self.manifest)
        with patch.object(self.engine, "audit", side_effect=AssertionError) as audit:
            with self.assertRaisesRegex(InferenceError, "DEDICATED_STORE"):
                with rf._single_delivery(self.engine, self.pin, self.receipt):
                    self.fail("multi-delivery store admitted")
            audit.assert_not_called()
