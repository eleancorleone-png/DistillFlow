"""W12 research: same-chain instrumented checks, not a browser or real ACL."""
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import patch

from distillflow import workspace_preview as ui, workspace_research as research
from distillflow.execution import FixtureFile
from distillflow.state import StateError, canonical, digest


class ResearchTests(unittest.TestCase):
    def panel(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = research.ResearchPanel(Path(tmp.name), monotonic() + 180)
        self.addCleanup(p.stop)
        self.assertFalse(p.authority.permits(p.session, "write"))
        self.assertIsNot(p.life.a, p.authority)
        self.assertEqual(p.state.revision(p.session), 2)
        self.assertEqual(len(p.broker.fixture_effects()), 2)
        return p

    def track(self, p):
        files = [p.broker._files[("fixture-w10", name)]
                 for name in ("fixtures/w06-literal.txt", "fixtures/w06-suggestion.txt")]
        reads = []
        lookup = FixtureFile.__getattribute__

        def watch(item, name):
            if name == "content":
                reads.append(next((i for i, f in enumerate(files) if item is f), -1))
            return lookup(item, name)

        observer = patch.object(FixtureFile, "__getattribute__", watch)
        observer.start()
        self.addCleanup(observer.stop)
        return reads

    def pair(self, p):
        page = p.handle("GET", "/", b"")
        p.present(page)
        self.assertNotIn(p.code, page)
        self.assertNotIn("Goal: run", page)
        choice = p.handle("POST", "/pair", b"code=" + p.code.encode())
        p.present(choice)
        self.assertNotIn('id="approve"', choice)
        self.assertIsNone(p.lane)
        self.assertFalse(p.policy._tickets)
        return self.nonce(p)

    def nonce(self, p):
        return b"nonce=" + p.nonce.encode()

    def choose(self, p, path="/discover"):
        page = p.handle("POST", path, self.pair(p))
        p.present(page)
        self.assertIn("NO_READ_REQUESTED", page)
        self.assertNotIn("reference_only", page)
        self.assertNotIn('id="receipt"', page)
        self.assertFalse(p.policy._tickets)
        self.assertEqual(len(p.broker.fixture_effects()), 2)
        self.assertEqual('id="approve"' in page, path == "/discover")
        return self.nonce(p)

    def test_checked_read_once_and_no_replay_or_mislabeled_receipt(self):
        p = self.panel()
        seen = self.track(p)
        body = self.choose(p)
        self.assertEqual(seen, [])
        html = p.handle("POST", "/approve", body)
        p.present(html)
        self.assertIn("reference_only", html)
        self.assertIn('<details id="research-unsent">', html)
        self.assertIn('id="research-instruction"', html)
        self.assertIn('id="constraints">Do not save backups\nKeep logs</pre>', html)
        self.assertNotIn("Do save", html)
        self.assertNotIn("approval_ref", html)
        rows = [row for row in p.authority.fixture_audit() if row["action"] == "read"]
        self.assertEqual([r["outcome"] for r in rows], ["approved_fixture", "allowed_synthetic"])
        self.assertEqual(rows[1]["approval_ref"], rows[0]["sequence"])
        self.assertIn(f'id="receipt">{digest(canonical(rows[1]))}</code>', html)
        self.assertFalse(p.policy._tickets)
        with self.assertRaises(ui._Deny):
            p.handle("POST", "/approve", body)
        self.assertIn("已停止", p.handle("POST", "/stop", self.nonce(p)))
        self.assertEqual(seen, [0])
        self.assertTrue(p.window._closed and p.state._closed)

    def test_unmatched_never_offers_read(self):
        p = self.panel()
        reads = self.track(p)
        body = self.choose(p, "/unmatched")
        with self.assertRaises(ui._Deny):
            p.handle("POST", "/approve", body)
        p.handle("POST", "/stop", body)
        self.assertEqual(reads, [])
        self.assertFalse(p.policy._tickets)

    def test_other_session_and_stop_before_approval(self):
        p, q = self.panel(), self.panel()
        reads = self.track(p)
        body = self.choose(p)
        foreign = self.choose(q)
        with self.assertRaises(ui._Deny):
            p.handle("POST", "/approve", foreign)
        p.handle("POST", "/stop", body)
        with self.assertRaises(ui._Deny):
            p.handle("POST", "/approve", body)
        self.assertEqual(reads, [])
        self.assertEqual(len(p.broker.fixture_effects()), 2)
        self.assertFalse(p.policy._tickets)

    def test_stale_authority_or_window_cannot_start_read(self):
        for change in (lambda p: p.policy.stop(p.session, p.task),
                       lambda p: p.life.cancel(research._WINDOW, p.task),
                       lambda p: p.authority.set_grant(p.session, read=True),
                       lambda p: setattr(p, "until", 0)):
            p = self.panel()
            body = self.choose(p)
            change(p)
            with self.assertRaises((StateError, ui._Deny)):
                p.handle("POST", "/approve", body)
            self.assertEqual(len(p.broker.fixture_effects()), 2)
            self.assertFalse(p.policy._tickets)

    def test_late_revocation_after_sdk_keeps_recorded_read_but_no_report(self):
        p = self.panel()
        reads = self.track(p)
        body = self.choose(p)
        real = p.lane.prepare

        def revoked(source):
            out = real(source)
            self.assertEqual(out["status"], "PREPARED")
            p.authority.set_grant(p.session, read=False)
            return out

        with patch.object(p.lane, "prepare", revoked), self.assertRaises((StateError, ui._Deny)):
            p.handle("POST", "/approve", body)
        self.assertEqual((p.phase, p.observed, reads), ("closed", "RECORDED", [0]))
        self.assertFalse(p.policy._tickets)

    def test_final_gate_checks_once_after_html_and_before_response(self):
        for change in (lambda p: p.life.cancel(research._WINDOW, p.task),
                       lambda p: setattr(p.lane, "_expires", 0),
                       lambda p: p.authority.set_grant(p.session, read=False)):
            p = self.panel()
            html = p.handle("POST", "/approve", self.choose(p))
            self.assertIn('id="research-instruction"', html)
            change(p)
            with self.assertRaises((StateError, ui._Deny)):
                p.present(html)
            self.assertEqual((p.phase, p.observed), ("closed", "RECORDED"))
            self.assertFalse(p.policy._tickets)
            self.assertEqual([e["action"] for e in p.broker.fixture_effects()], ["write", "write", "read"])

    def test_wrong_certificate_and_rehashed_wrong_body_never_deliver(self):
        for field in ("read_receipt_ref", "selection_sha256", "source", "candidate"):
            p = self.panel()
            body = self.choose(p)
            real = p.lane.prepare

            def corrupt(source):
                result = real(source)
                if field == "candidate":
                    result[field] = result[field].replace("reference_only", "instruction")
                    result["output_sha256"] = digest(result[field].encode())
                else:
                    result[field] = 1 if field == "read_receipt_ref" else "wrong"
                return result

            with patch.object(p.lane, "prepare", corrupt), self.assertRaises(ui._Deny):
                p.handle("POST", "/approve", body)
            self.assertEqual((p.phase, p.observed), ("closed", "RECORDED"))

    def test_oversize_full_page_keeps_read_without_delivery(self):
        p = self.panel()
        reads = self.track(p)
        approve = self.choose(p)
        with patch.object(research, "_MAX_RESPONSE", 512), self.assertRaises(ui._Deny):
            p.handle("POST", "/approve", approve)
        self.assertEqual((p.phase, p.observed, reads), ("closed", "RECORDED", [0]))
        self.assertFalse(p.policy._tickets)
        with self.assertRaises(ui._Deny):
            p.handle("POST", "/approve", approve)
        self.assertEqual(reads, [0])

    def test_exact_research_routes_only(self):
        host = "127.0.0.1:53859"
        raw = (f"POST /discover HTTP/1.1\r\nHost: {host}\r\nOrigin: http://{host}\r\n"
               "Content-Type: application/x-www-form-urlencoded\r\nContent-Length: 54").encode()
        for name in ("discover", "unmatched", "approve", "stop"):
            request = raw.replace(b"discover", name.encode())
            self.assertEqual(ui._headers(request, host, research=True), ("POST", "/" + name, 54))
        for mode in ({}, {"half": True}, {"half": True, "research": True}):
            with self.assertRaises(ui._Deny):
                ui._headers(raw, host, **mode)
        for bad in (raw.replace(b"discover", b"preview"), raw.replace(b"discover", b"apply"),
                    raw.replace(b"discover", b"discover?task"), raw.replace(b"54", b"55"),
                    raw.replace(b"http://", b"https://")):
            with self.assertRaises(ui._Deny):
                ui._headers(bad, host, research=True)
