"""Injected boundaries only. No FILE, server, browser or worker success claims."""
from contextlib import nullcontext
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from distillflow import workspace_half as half, workspace_preview as base
from distillflow.state import StateError


def form(panel, value=None):
    return ("nonce=" + panel.nonce + ("" if value is None else "&digest=" + value)).encode()


class HalfGuards(unittest.TestCase):
    def session(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = half.HalfPanel(Path(tmp.name), Mock(), monotonic() + 180)
        self.addCleanup(p.state.close)
        page = p.handle("POST", "/pair", b"code=" + p.code.encode())
        self.assertIn("public-half-fixture", page)
        self.assertNotIn(base.PROJECT, page)
        self.assertFalse(p.authority.permits(p.session, "execute"))
        self.assertFalse(p.authority.permits(p.session, "egress"))
        self.assertFalse(p.source.exists())
        p.run.assert_not_called()
        return p

    def pending(self):
        # Inject a previously reviewed stage. Actual package planning is
        # exercised independently through the installed browser witness.
        p = self.session()
        p.phase = "apply"
        p.plan = dict(apply_sha256="a" * 64, test_sha256="b" * 64, intent_sha256="c" * 64,
                      intent=dict(policy_sha256="d" * 64, candidate_sha256="e" * 64), diff="diff")
        p.pins = ("f" * 64, "1" * 64)
        p.artifact = "2" * 64
        p.record = dict(request_utf8="public")
        p._unused = Mock()
        p._review = Mock()
        p._render()
        first = p.nonce
        html = p.handle("POST", "/apply", form(p, "a" * 64))
        self.assertNotEqual(first, p.nonce)
        self.assertNotIn('value="' + "b" * 64, html)
        self.assertNotIn("a" * 64, html)
        self.assertFalse(p.root.exists())
        p.run.assert_not_called()
        return p

    def test_stale_after_first_approval(self):
        for change in [
            lambda p: p.authority.set_grant(p.session, read=True),
            lambda p: p.authority.set_grant(p.session, write=True),
            lambda p: p.authority.set_grant(p.session, read=True, write=True),
            lambda p: p.policy.stop(p.session, p.task),
            lambda p: p.life.cancel(p.session, p.task),
            lambda p: p.life.task(p.session, p.task, 2, 30),
            lambda p: setattr(p, "until", monotonic() - 1),
            lambda p: setattr(p, "deadline", monotonic() + 34),
            lambda p: setattr(p, "agreed", "b" * 64),
            lambda p: setattr(p._unused, "side_effect", FileExistsError()),
        ]:
            p = self.pending()
            change(p)
            with patch.object(half.select, "select", return_value=([], [], [])), \
                    self.assertRaises((StateError, base._Deny, FileExistsError)):
                p.handle("POST", "/test", form(p, "b" * 64), peer=object())
            self.assertEqual(p.phase, "closed")
            self.assertIsNone(p.agreed)
            p.run.assert_not_called()

    def test_swap_refusal_and_replay(self):
        p, other = self.pending(), self.pending()
        body = form(p, "b" * 64)
        with self.assertRaises(base._Deny):
            other.handle("POST", "/test", body)
        p.handle("POST", "/stop", form(p))
        with self.assertRaises(base._Deny):
            p.handle("POST", "/test", body)
        with self.assertRaises(base._Deny):
            other.handle("POST", "/test", form(other, "a" * 64))
        p.run.assert_not_called()
        other.run.assert_not_called()

    def test_eof_and_exact_framing(self):
        p = self.pending()
        host = "127.0.0.1:41414"
        raw = (f"POST /test HTTP/1.1\r\nHost: {host}\r\nOrigin: http://{host}\r\n"
               "Content-Type: application/x-www-form-urlencoded\r\nContent-Length: 126").encode()
        self.assertEqual(base._headers(raw, host, half=True), ("POST", "/test", 126))
        with self.assertRaises(base._Deny):
            base._headers(raw, host)
        with self.assertRaises(base._Deny):
            base._headers(raw.replace(b"126", b"54"), host, half=True)
        with patch.object(half.select, "select", return_value=([object()], [], [])), \
                self.assertRaises(base._Deny):
            p.handle("POST", "/test", form(p, "b" * 64), peer=object())
        p.run.assert_not_called()

    def test_changed_intent_pin_before_preview(self):
        p = self.session()
        p.spec_pin = half.digest(b'{"installation":{}}')
        p.retained = ("a" * 64, "b" * 64)
        p.pins = ("a" * 64, "c" * 64)
        p.phase = "preview"
        with patch.object(half.tx, "_read", side_effect=[
                half._fixed()["source_utf8"].encode(), b'{"installation":{}}']), self.assertRaises(base._Deny):
            p.handle("POST", "/preview", form(p))
        p.run.assert_not_called()

    def test_uncertain_after_launch_does_not_repeat_or_recover(self):
        fx = half._fixed()
        for event, error, calls in (
                ("timeout", subprocess.TimeoutExpired, ["fixture-execute"]),
                ("lost-status", OSError, ["fixture-execute", "fixture-status"]),
                ("contradictory-status", base._Deny, ["fixture-execute", "fixture-status"])):
            with self.subTest(event=event):
                p = self.pending()
                i = dict(profile="DF.W07.PATCH.ISOLATED/1", fixture_profile=fx["profile"],
                         target=fx["target"], symbol=fx["symbol"], source_sha256=half._SOURCE,
                         candidate_sha256=half.digest(fx["candidate_utf8"].encode()),
                         proposal_sha256=half.digest(half.tx._half_proposal()),
                         policy_sha256=half.tx.policy_sha256(fx["policy"]), case_count=2,
                         release=False, transaction_id=p.txid, root=str(p.root),
                         source_root=str(p.source.parent), source=str(p.source),
                         scope=fx["profile"] + ":" + "1" * 64)
                p.plan["intent"] = i
                p.plan["intent_sha256"] = half.digest(half.wire(i))

                def arm(before):
                    return dict(status="FAIL" if before else "PASS",
                                policy_sha256=i["policy_sha256"], case_count=2,
                                source_sha256=i["source_sha256" if before else "candidate_sha256"],
                                passed=1 if before else 2, failed=1 if before else 0,
                                results=[dict(observed=2, passed=True),
                                         dict(observed=2 if before else 3, passed=not before)])

                folder = p.root / ("tx-" + p.txid)
                row = dict(status="VERIFIED", reason="FIXED_POLICY_PASS", release=False,
                           restored=False, transaction_id=p.txid, intent_sha256=p.plan["intent_sha256"],
                           delivery=str(folder / "work.py"), baseline=arm(True), result=arm(False))
                # Prove that the execute receipt can pass the real 027 predicate.
                # This is not a test of execution; the contradiction is in status.
                half._verified(row, p.plan, folder)
                p.run.side_effect = {
                    "timeout": [subprocess.TimeoutExpired("fixture-execute", 20)],
                    "lost-status": [row, OSError()],
                    "contradictory-status": [row, dict(row, status="HOLD")],
                }[event]
                body = form(p, "b" * 64)
                with patch.object(half.select, "select", return_value=([], [], [])), \
                        self.assertRaises(error):
                    p.handle("POST", "/test", body, peer=object())
                self.assertEqual(p.phase, "closed")
                self.assertIsNone(p.agreed)
                with self.assertRaises(base._Deny):
                    p.handle("POST", "/test", body)
                self.assertEqual([c.args[0] for c in p.run.call_args_list], calls)

    def test_occupied_leaf_at_exclusive_create_never_substitutes_status(self):
        p = self.session()
        plan = dict(intent=dict(source=str(p.source), root=str(p.root), transaction_id=p.txid),
                    intent_sha256="c" * 64, apply_sha256="a" * 64, test_sha256="b" * 64)
        with patch.object(half.tx, "preview", return_value=plan), \
                patch.object(half.tx, "_folder", return_value=p.home), \
                patch.object(half.tx, "_engine") as engine, patch.object(half.tx, "status") as status:
            engine.return_value.held.return_value = nullcontext()
            plan["intent"]["source_sha256"] = half._SOURCE
            with patch.object(half.tx, "_verify"):
                row = half.tx.execute(approve_apply="a" * 64, approve_test="b" * 64, _fresh_only=True)
            status.assert_not_called()
            self.assertEqual(row["reason"], "NEW_TRANSACTION_REQUIRED")
