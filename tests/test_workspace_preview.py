"""Internal gate tests only. Real browser and installed FILE evidence are separate."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from distillflow import workspace_preview as pane
from distillflow.state import StateError


class PreviewGuards(unittest.TestCase):
    def panel(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = pane._Panel(Path(tmp.name), Mock())

        def close():
            try:
                p.stop()
            except StateError:
                # Revoked sessions cannot journal cancellation.
                self.assertTrue(p.state._closed)
        self.addCleanup(close)
        return p

    def pair(self, p):
        html = p.handle("GET", "/", b"")
        self.assertNotIn(p.code, html)
        self.assertNotIn("nonce", html)
        self.assertNotIn(pane.TASK, html)
        p.handle("POST", "/pair", b"code=" + p.code.encode())
        self.assertIsNone(p.code)
        p.run.assert_not_called()
        self.assertFalse((p.home / "source").exists())
        return b"nonce=" + p.nonce.encode()

    def test_revoked_read_blocks_even_first_render(self):
        p = self.panel()
        p.authority.set_grant(p.session, write=True)
        with self.assertRaises(StateError):
            p.handle("GET", "/", b"")
        p.run.assert_not_called()

    def test_stale_page_is_not_permission(self):
        changes = {
            "acl": lambda p: p.authority.set_grant(p.session, read=True),
            "new_epoch": lambda p: p.authority.set_grant(p.session, read=True, write=True),
            "policy": lambda p: p.policy.stop(p.session, p.task),
            "version": lambda p: p.life.task(p.session, p.task, 2, 30),
            "stop": lambda p: p.life.cancel(p.session, p.task),
        }
        for name, change in changes.items():
            with self.subTest(change=name):
                p = self.panel()
                body = self.pair(p)
                change(p)
                with self.assertRaises((StateError, pane._Deny)):
                    p.handle("POST", "/approve", body)
                p.run.assert_not_called()
                self.assertFalse((p.home / "source").exists())

    def test_lifecycle_expiry_even_when_form_deadline_has_not_elapsed(self):
        p = self.panel()
        body = self.pair(p)
        later = pane.monotonic() + pane.LIFETIME + 1
        p.until = later + 60
        with patch.object(pane, "monotonic", return_value=later), self.assertRaises(pane._Deny):
            p.handle("POST", "/approve", body)
        p.run.assert_not_called()
        self.assertFalse((p.home / "source").exists())

    def test_cross_session_nonce_and_replay_never_start_a_child(self):
        p, q = self.panel(), self.panel()
        body = self.pair(p)
        self.pair(q)
        with self.assertRaises(pane._Deny):
            q.handle("POST", "/approve", body)
        p.handle("POST", "/stop", body)
        with self.assertRaises(pane._Deny):
            p.handle("POST", "/approve", body)
        p.run.assert_not_called()
        q.run.assert_not_called()

    def test_lost_retained_pin_never_invokes_preview_or_repeats_prepare(self):
        for pins in (None, ("a" * 64, None), ("", "b" * 64)):
            with self.subTest(pins=pins):
                p = self.panel()
                p.run.return_value = dict(status="PREPARED", spec=str(p.spec),
                                          authorized_dispatch=False,
                                          manifest_sha256="a" * 64,
                                          edit_intent_sha256="b" * 64)
                p.handle("POST", "/approve", self.pair(p))
                self.assertEqual(p.run.call_args.args[0], "prepare")
                p.pins = pins
                body = b"nonce=" + p.nonce.encode()
                with self.assertRaises(pane._Deny):
                    p.handle("POST", "/preview", body)
                with self.assertRaises(pane._Deny):
                    p.handle("POST", "/preview", body)
                p.run.assert_called_once()
                self.assertFalse(p.out.parent.exists())

    def test_only_exact_origin_host_path_and_length(self):
        host = "127.0.0.1:53217"
        raw = (f"POST /approve HTTP/1.1\r\nHost: {host}\r\nOrigin: http://{host}\r\n"
               "Content-Type: application/x-www-form-urlencoded\r\nContent-Length: 54").encode()
        self.assertEqual(pane._headers(raw, host), ("POST", "/approve", 54))
        for altered in (raw.replace(b"Host: 127.0.0.1", b"Host: localhost"),
                        raw.replace(b"http://", b"https://"),
                        raw.replace(b"/approve ", b"/approve? "),
                        raw.replace(b"54", b"53"), raw + b"\r\nContent-Length: 54",
                        raw + b"\r\nTransfer-Encoding: chunked"):
            with self.assertRaises(pane._Deny):
                pane._headers(altered, host)
