"""064 internal retention probes. Installed Firefox/package coverage is separate."""
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from copy import deepcopy
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from distillflow import patch_transaction as tx, task_result_handoff as handoff
from distillflow import workspace_half as half, workspace_preview as site
from distillflow._ollama import digest, wire
from distillflow.pure_integer_data import half_binding


def reports():
    f = tx._half_fixture()
    minimal = {"pinned_data": half_binding()}
    return (tx._pinned_run(f["source_utf8"].encode(), minimal, baseline=True),
            tx._pinned_run(f["candidate_utf8"].encode(), minimal, baseline=False))


class PinnedRetention(unittest.TestCase):
    def done(self, *, enabled=True):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = half.HalfPanel(Path(tmp.name), Mock(), monotonic() + 180,
                           pinned_data=True, pinned_retention=enabled)
        self.addCleanup(p.state.close)
        p.handle("POST", "/pair", b"code=" + p.code.encode())
        f = half._fixed()
        i = dict(profile=tx._PROFILE, fixture_profile=f["profile"], target=f["target"],
                 symbol=f["symbol"], source_sha256=half._SOURCE,
                 candidate_sha256=digest(f["candidate_utf8"].encode()),
                 proposal_sha256=digest(tx._half_proposal()),
                 policy_sha256=tx.policy_sha256(f["policy"]), case_count=2, release=False,
                 transaction_id=p.txid, root=str(p.root), source_root=str(p.source.parent),
                 source=str(p.source), scope=f["profile"] + ":" + "1" * 64, pinned_data=half_binding())
        p.plan = dict(intent=i, intent_sha256=digest(wire(i)), diff="fixed")
        p.plan_pin = digest(wire(p.plan))
        baseline, candidate = reports()
        folder = p.root / ("tx-" + p.txid)
        p.result = dict(status="VERIFIED", reason=tx._PINNED_PASS, release=False, restored=False,
                        transaction_id=p.txid, intent_sha256=p.plan["intent_sha256"],
                        delivery=str(folder / "work.py"), baseline=baseline, result=candidate)
        p.verified_retention_pin = digest(wire([p.plan_pin, p.result]))
        p.run.return_value = deepcopy(p.result)
        p.phase, p.pins = "done", ("a" * 64, "b" * 64)
        p.record = {"request_utf8": "fixed"}
        p._review = Mock(side_effect=AssertionError("never reread original source/spec/preview"))
        return p

    @contextmanager
    def bounded_writer(self, p, leaf, read):
        # Real unused-leaf logic, staging, flush, rename and readback. Only
        # Windows path validation and its native missing-leaf errno are shimmed.
        native_lstat = type(leaf).lstat

        def lstat(path):
            try:
                return native_lstat(path)
            except FileNotFoundError as exc:
                if path == leaf:
                    exc.winerror = 2
                raise

        engine = Mock()
        engine.local_path.side_effect = lambda path: path
        with patch.object(p, "_result_path", return_value=leaf), \
                patch.object(tx, "_engine", return_value=engine), \
                patch.object(type(leaf), "lstat", lstat), \
                patch.object(tx, "_read", side_effect=read):
            yield

    def test_explicit_save_once_and_new_reader_only(self):
        p = self.done()
        leaf = p.home / "task-result.json"
        old_row = wire(p.result)
        show = p._render()
        self.assertIn('id="retain-result"', show)
        self.assertFalse(leaf.exists())
        p.run.assert_not_called()
        body = b"nonce=" + p.nonce.encode()
        with self.bounded_writer(p, leaf, lambda path, _: path.read_bytes()):
            self.assertIn('id="retention">SAVED', p.handle("POST", "/retain-result", body))
        p.run.assert_called_once_with("fixture-status", *p._common(), "--intent-sha256",
                                      p.plan["intent_sha256"])
        p._review.assert_not_called()
        raw = leaf.read_bytes()
        self.assertEqual(p.result_pin, digest(raw))
        self.assertEqual(raw, handoff.encode_pinned_result(*reports()))
        self.assertEqual(wire(p.result), old_row)
        self.assertFalse(p.source.exists())
        for nonce in (body, b"nonce=" + p.nonce.encode()):
            with self.assertRaises(site._Deny):
                p.handle("POST", "/retain-result", nonce)
        self.assertEqual(leaf.read_bytes(), raw)
        p.run.assert_called_once()
        with patch.object(handoff, "_read", return_value=raw) as read, \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(handoff.main(["--file", str(leaf), "--sha256", digest(raw)],
                                          installed_root=p.home), 0)
            self.assertIn("DF.PUBLIC.HALF.PINNED.RESULT/1", out.getvalue())
        read.assert_called_once()
        with patch.object(handoff, "_read", return_value=raw), \
                redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
            self.assertEqual(handoff.main(["--file", str(leaf)], installed_root=p.home), 2)
            self.assertEqual(out.getvalue(), "")
            with self.assertRaises(ValueError):
                handoff.read_verified_result(leaf, p.home, expected_sha256=digest(raw))

    def test_done_only_dedicated_route(self):
        for enabled, phase in ((False, "done"), (True, "approve")):
            p = self.done(enabled=enabled)
            p.phase = phase
            self.assertNotIn('id="retain-result"', p._render())
            with self.assertRaises(site._Deny):
                p.handle("POST", "/retain-result", b"nonce=" + p.nonce.encode())
            p.run.assert_not_called()
        host = "127.0.0.1:41414"
        raw = (f"POST /retain-result HTTP/1.1\r\nHost: {host}\r\nOrigin: http://{host}\r\n"
               "Content-Type: application/x-www-form-urlencoded\r\nContent-Length: 54").encode()
        self.assertEqual(site._headers(raw, host, half=True, pinned_retention=True),
                         ("POST", "/retain-result", 54))
        for modes in ({}, {"half": True}, {"review": True}, {"research": True}):
            with self.assertRaises(site._Deny):
                site._headers(raw, host, **modes)

    def test_expired_terminal_cannot_retain(self):
        p = self.done()
        p._render()
        p.until = monotonic() - 1
        with self.assertRaises(site._Deny):
            p.handle("POST", "/retain-result", b"nonce=" + p.nonce.encode())
        self.assertFalse((p.home / "task-result.json").exists())
        p.run.assert_not_called()

    def test_mutated_terminal_state_and_occupied_leaf_are_not_published(self):
        for case in ("status", "intent", "occupied"):
            with self.subTest(case=case):
                p = self.done()
                leaf = p.home / "task-result.json"
                if case == "status":
                    p.run.return_value["result"]["results"][1]["observed"] = 2
                if case == "intent":
                    p.plan["intent"]["scope"] = "changed"
                if case == "occupied":
                    leaf.write_bytes(b"retained evidence already exists")
                old_row = wire(p.result)
                p._render()
                with self.bounded_writer(p, leaf, lambda path, _: path.read_bytes()):
                    page = p.handle("POST", "/retain-result", b"nonce=" + p.nonce.encode())
                self.assertIn('id="retention">FAILED', page)
                self.assertIsNone(p.result_pin)
                self.assertEqual(wire(p.result), old_row)
                self.assertEqual(list(p.home.glob("new-*")), [])
                if case == "occupied":
                    self.assertEqual(leaf.read_bytes(), b"retained evidence already exists")
                else:
                    self.assertFalse(leaf.exists())
                p._review.assert_not_called()

    def test_write_readback_uncertain_and_response_loss_do_not_repeat(self):
        for failure in ("readback", "send"):
            with self.subTest(failure=failure):
                p = self.done()
                leaf = p.home / "task-result.json"
                frozen = wire(p.result)
                p._render()
                cmd = b"nonce=" + p.nonce.encode()
                def read(path, _):
                    if failure == "readback" and path == leaf:
                        raise OSError("injected after publish")
                    return path.read_bytes()

                with self.bounded_writer(p, leaf, read), \
                        patch.object(half.os, "rename", wraps=half.os.rename) as publish:
                    if failure == "send":
                        # done() has already exercised pairing directly. This
                        # harness enters only the response-send phase, so feed
                        # _serve's startup announcement a non-secret placeholder.
                        # It is never submitted and cannot affect the done nonce.
                        p.code = "0" * 16
                        listener, peer = Mock(), Mock()
                        peer.__enter__, peer.__exit__ = Mock(return_value=peer), Mock(return_value=False)
                        listener.getsockname.return_value = ("127.0.0.1", 41414)
                        listener.accept.return_value = (peer, None)
                        with patch.object(site, "_receive", return_value=("POST", "/retain-result", cmd)), \
                                patch.object(site, "_respond", side_effect=OSError("injected send")), \
                                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                            self.assertEqual(site._serve(listener, p, p.deadline), 2)
                    else:
                        self.assertIn('id="retention">UNKNOWN', p.handle("POST", "/retain-result", cmd))
                    for retry in (cmd, b"nonce=" + p.nonce.encode()):
                        with self.assertRaises(site._Deny):
                            p.handle("POST", "/retain-result", retry)
                    publish.assert_called_once()
                p.run.assert_called_once()
                self.assertEqual(p.retention, "UNKNOWN")
                self.assertIsNone(p.result_pin)
                self.assertEqual(wire(p.result), frozen)
                self.assertEqual(leaf.read_bytes(), handoff.encode_pinned_result(*reports()))

    def test_consistency_checks_use_installed_case_and_role_anchors(self):
        baseline, candidate = reports()
        raw = handoff.encode_pinned_result(baseline, candidate)
        self.assertEqual(handoff._cli_result(raw, digest(raw))["pin"], "MATCH")
        for b, c in ((candidate, baseline), (baseline, {**candidate, "passed": True}),
                     (baseline, {**candidate, "fixture_sha256": "0" * 64}),
                     (baseline, {**candidate, "results": list(reversed(candidate["results"]))})):
            with self.assertRaises(ValueError):
                handoff.encode_pinned_result(b, c)
