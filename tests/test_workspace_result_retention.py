"""035 producer boundaries; verified rows and projection here are stand-ins.

The installed ordinary-user Firefox witness exercises the actual transaction
and exporter. These controls inject timing, file and terminal failures only.
"""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from distillflow.state import StateError
from distillflow import task_result_handoff as fmt
from distillflow import workspace_half as half, workspace_preview as base


class RetentionTests(unittest.TestCase):
    def panel(self, *, keep=True):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = Path(tmp.name).resolve() / ("df24-" + "2" * 16)
        home.mkdir()
        p = half.HalfPanel(home, Mock(), monotonic() + 180, keep_result=keep)
        self.addCleanup(p.state.close)
        page = p.handle("POST", "/pair", b"code=" + p.code.encode())
        self.assertEqual('id="keep-result-notice"' in page, keep)
        p.phase = "test"
        p.plan = dict(test_sha256="b" * 64, intent_sha256="c" * 64, diff="fixed",
                      intent=dict(policy_sha256="d" * 64, candidate_sha256="e" * 64))
        p.record = dict(request_utf8="fixed")
        p.pins = ("f" * 64, "1" * 64)
        p._review = Mock()

        def verified(*args):
            p.result = dict(status="VERIFIED",
                            baseline=dict(results=[dict(observed=2), dict(observed=2)], passed=1),
                            result=dict(results=[dict(observed=2), dict(observed=3)], passed=2))

        p._execute = Mock(side_effect=verified)
        return p

    def submit(self, p):
        body = ("nonce=" + p.nonce + "&digest=" + "b" * 64).encode()
        page = p.handle("POST", "/test", body, peer=object())
        with self.assertRaises(base._Deny):
            p.handle("POST", "/test", body, peer=object())
        p._execute.assert_called_once()
        p.run.assert_not_called()
        return page

    def test_exact_selection_and_no_default_write(self):
        prefix = ["python", "-I", "-B", "-S", "-c", "bootstrap", "root", "workspace"]
        with patch.object(base.sys, "orig_argv", prefix + ["--half", "--keep-result"]):
            base._runner("root", 100, half=True, keep_result=True)
            with self.assertRaises(base._Deny):
                base._runner("root", 100, half=True)
        with patch.object(base.sys, "orig_argv", prefix + ["--keep-result"]):
            with self.assertRaises(base._Deny):
                base._runner("root", 100, keep_result=True)
        with patch.object(fmt, "encode_result") as encode:
            p = self.panel(keep=False)
            self.assertNotIn('id="retention"', self.submit(p))
            self.assertFalse((p.home / "task-result.json").exists())
            encode.assert_not_called()

    def test_stop_and_unknown_never_publish(self):
        with patch.object(fmt, "encode_result") as encode:
            p = self.panel()
            p.handle("POST", "/stop", ("nonce=" + p.nonce).encode())
            p._execute.assert_not_called()
            q = self.panel()
            q._execute.side_effect = OSError()
            with self.assertRaises(OSError):
                self.submit(q)
            self.assertEqual(q._execute.call_count, 1)
            for panel in (p, q):
                self.assertFalse((panel.home / "task-result.json").exists())
            encode.assert_not_called()

    def test_gate_after_stop_or_expiry_denies_projection(self):
        for change in (lambda p: p.policy.stop(p.session, p.task),
                       lambda p: p.life.cancel(p.session, p.task),
                       lambda p: p.authority.set_grant(p.session, read=True),
                       lambda p: setattr(p, "until", 0)):
            p = self.panel()
            with patch.object(fmt, "encode_result") as encode, p.authority._lock:
                p._execute()
                p.phase = "done"
                change(p)
                p._retain()
                encode.assert_not_called()
                self.assertEqual(p.retention, "FAILED")
                self.assertFalse((p.home / "task-result.json").exists())
                with self.assertRaises(base._Deny):
                    p._retain()
                with self.assertRaises((base._Deny, StateError)):
                    p._render()

    @unittest.skipUnless(os.name == "nt", "Windows no-replace publication")
    def test_occupied_leaf_leaves_verdict_intact(self):
        p = self.panel()
        leaf = p.home / "task-result.json"
        leaf.write_bytes(b"existing")
        with patch.object(fmt, "encode_result") as encode:
            page = self.submit(p)
            encode.assert_not_called()
        self.assertIn('id="retention">FAILED', page)
        self.assertIn("VERIFIED", page)
        self.assertEqual(leaf.read_bytes(), b"existing")
        self.assertNotIn('id="result-sha256"', page)

    @unittest.skipUnless(os.name == "nt", "Windows no-replace publication")
    def test_lost_confirmation_after_rename_never_replays(self):
        p = self.panel()
        blob = b"test-only"
        rename = os.rename

        def lose(src, dest):
            rename(src, dest)
            raise OSError("lost after publish")

        with patch.object(fmt, "encode_result", return_value=blob) as encode, \
                patch.object(half.os, "rename", side_effect=lose) as publish:
            page = self.submit(p)
            self.assertIn('id="retention">UNKNOWN', page)
            self.assertIn("VERIFIED", page)
            self.assertNotIn('id="result-path"', page)
            p._render()
            encode.assert_called_once_with(p.plan, p.result)
            publish.assert_called_once()
        self.assertEqual((p.home / "task-result.json").read_bytes(), blob)

    @unittest.skipUnless(os.name == "nt", "Windows no-replace publication")
    def test_publish_rechecks_scope_and_deadline_after_fsync(self):
        p = self.panel()
        flush = os.fsync

        def expire(fd):
            flush(fd)
            p.until = monotonic() - 1

        with patch.object(fmt, "encode_result", return_value=b"test-only"), \
                patch.object(half.os, "fsync", side_effect=expire) as done, \
                patch.object(half.os, "rename") as publish, self.assertRaises(base._Deny):
            self.submit(p)
        done.assert_called_once()
        publish.assert_not_called()
        self.assertEqual(p.result["status"], "VERIFIED")
        self.assertFalse((p.home / "task-result.json").exists())
        p._execute.assert_called_once()
