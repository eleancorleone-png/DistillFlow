from contextlib import ExitStack, redirect_stderr, redirect_stdout
import base64
import json
import io
import os
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import proposal_review_copy as copy
from distillflow import proposal_scope_review as scope
from distillflow._ollama import digest, wire


SRC = "def plus(n):\r\n    # café\r\n    return n + 1\r\n# retained".encode("utf-8")
PROPOSAL = wire({"before": "n + 1", "after": "n + 12"})
CHANGED = SRC.replace(b"n + 1", b"n + 12")
ARGV = [
    "--source", "/in/file.py", "--source-sha256", digest(SRC),
    "--proposal", "/in/change.json", "--proposal-sha256", digest(PROPOSAL),
    "--target", "selected.py", "--symbol", "plus", "--output", "/private/new",
]


class ReviewCopyTests(unittest.TestCase):
    def test_exact_copy_is_canonical_and_data_only(self):
        changed, report = scope._inspect_exact(SRC, PROPOSAL, "selected.py", "plus")
        self.assertEqual(changed, CHANGED)
        self.assertEqual(scope._inspect(SRC, PROPOSAL, "selected.py", "plus"), report)
        data = copy._record(changed, report)
        row = json.loads(data)
        self.assertEqual(set(row), {
            "schema", "purpose", "proposed_utf8_b64", "source_sha256", "proposal_sha256",
            "proposed_sha256", "target", "symbol", "range", "origin", "execution",
        })
        self.assertEqual(row["purpose"], "MANUAL_REVIEW_ONLY")
        self.assertEqual(row["execution"], "NOT_RUN")
        self.assertEqual(base64.b64decode(row["proposed_utf8_b64"], validate=True), CHANGED)
        self.assertEqual(row["proposed_sha256"], digest(CHANGED))
        self.assertNotIn(b"/in/", data)
        with self.assertRaises(Exception):
            copy._verify(data + b" ", row, changed)
        with self.assertRaises(Exception):
            copy._verify(data, row, SRC)

    def test_confirm_binds_new_action_and_rejects_prior_challenge(self):
        _, report = scope._inspect_exact(SRC, PROPOSAL, "selected.py", "plus")
        args = (report, Path("/private/new"), (1, 7), ((1, 1), (1, 2)), (SRC, PROPOSAL),
                (Path("/in/file.py"), Path("/in/change.json")), "3" * 64)
        with patch.object(copy.ui, "_fresh_challenge", side_effect=["1" * 64, "2" * 64]), \
                patch.object(copy.ui, "_emit") as emit:
            def confirm(_):
                return emit.call_args.args[0]["challenge"].encode("ascii")

            with patch.object(copy.ui, "_read_line", side_effect=confirm):
                self.assertGreater(copy._confirm(*args)(), 0)
            prior = emit.call_args.args[0]["challenge"].encode("ascii")
            with patch.object(copy.ui, "_read_line", return_value=prior):
                with self.assertRaises(Exception):
                    copy._confirm(*args)
            self.assertNotEqual(emit.call_args.args[0]["challenge"].encode("ascii"), prior)

    def test_no_approval_or_drift_has_no_write(self):
        paths = Path("/in/file.py"), Path("/in/change.json")
        pair = paths, ((1, 1), (1, 2)), SRC, PROPOSAL
        for decline in (True, False):
            with self.subTest(decline=decline), ExitStack() as stack:
                stack.enter_context(patch.object(copy, "_ordinary_install"))
                stack.enter_context(patch.object(copy.scope, "_read_pair", side_effect=[
                    pair, (paths, ((1, 8), (1, 2)), SRC, PROPOSAL)]))
                stack.enter_context(patch.object(copy, "_output", return_value=(
                    Path("/private/new"), (1, 6))))
                home = stack.enter_context(patch.object(copy.pane, "_private_home"))
                if decline:
                    stack.enter_context(patch.object(copy, "_confirm", side_effect=TimeoutError))
                else:
                    stack.enter_context(patch.object(copy, "_confirm", return_value=lambda: 5))
                row = copy._run(ARGV, Path("/install"))
                self.assertEqual(row["status"], "HOLD")
                self.assertFalse(row["private_writes_possible"])
                home.assert_not_called()

    def test_try_once_and_leave_failed_storage_unknown(self):
        paths = Path("/in/file.py"), Path("/in/change.json")
        dest = Path("/private/new")
        pair = paths, ((1, 1), (1, 2)), SRC, PROPOSAL
        with patch.object(copy, "_ordinary_install"), \
                patch.object(copy.scope, "_read_pair", return_value=pair), \
                patch.object(copy, "_output", return_value=(dest, (1, 6))), \
                patch.object(copy, "_confirm", return_value=lambda: 5), \
                patch.object(copy, "_directory_id", return_value=(1, 7)), \
                patch.object(copy.pane, "_private_home", return_value=dest) as home, \
                patch.object(copy, "_publish", side_effect=OSError) as publish:
            row = copy._run(ARGV, Path("/install"))
        self.assertEqual(row["status"], "UNKNOWN")
        self.assertTrue(row["private_writes_possible"])
        home.assert_called_once()
        publish.assert_called_once()

    @unittest.skipUnless(os.name == "nt", "Windows publication semantics only")
    def test_real_no_replace_when_destination_appears(self):
        with tempfile.TemporaryDirectory() as temp:
            path = copy.txn._local(Path(temp), directory=True)
            anchor, home_id = copy._directory_id(path.parent), copy._directory_id(path)
            changed, report = scope._inspect_exact(SRC, PROPOSAL, "selected.py", "plus")
            data = copy._record(changed, report)
            expected = json.loads(data)
            target = path / copy._LEAF
            original = os.rename

            def competing(staged, out):
                self.assertEqual(out, target)
                with target.open("xb") as stream:
                    stream.write(b"existing")
                return original(staged, out)

            with patch.object(copy.os, "rename", side_effect=competing) as attempted:
                with self.assertRaises(OSError):
                    copy._publish(path, anchor, home_id, data, expected, changed,
                                  lambda: None, lambda: 5)
            attempted.assert_called_once()
            self.assertEqual(target.read_bytes(), b"existing")


@unittest.skipUnless(os.name == "nt" or sys.platform.startswith("linux"), "installed platforms")
class ReviewCopyReceiverTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.installed = self.root / "installed"
        self.installed.mkdir()
        self.source = self.root / "selected.py"
        self.proposal = self.root / "change.json"
        self.artifact = self.root / "review.json"
        self.source.write_bytes(SRC)
        self.proposal.write_bytes(PROPOSAL)
        self.changed, self.report = scope._inspect_exact(SRC, PROPOSAL, "selected.py", "plus")
        self.raw = copy._record(self.changed, self.report)
        self.artifact.write_bytes(self.raw)
        self.args = [
            "--source", str(self.source), "--source-sha256", digest(SRC),
            "--proposal", str(self.proposal), "--proposal-sha256", digest(PROPOSAL),
            "--target", "selected.py", "--symbol", "plus",
            "--copy", str(self.artifact), "--copy-sha256", digest(self.raw),
        ]

    def _assert_hold(self, args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = copy.verify_main(args, installed_root=self.installed)
        self.assertEqual(code, 2)
        self.assertEqual(out.getvalue(), "")
        self.assertEqual(err.getvalue().strip(), copy._RECEIVER_HOLD)

    def test_exact_receiver_is_read_only_and_reports_no_body(self):
        before = {f: f.read_bytes() for f in (self.source, self.proposal, self.artifact)}
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err), patch.object(copy, "_publish") as writer:
            self.assertEqual(copy.verify_main(self.args, installed_root=self.installed), 0)
            writer.assert_not_called()
        self.assertFalse(err.getvalue())
        row = json.loads(out.getvalue())
        self.assertEqual(row, {"status": "MATCH", "origin": "UNVERIFIED", "execution": "NOT_RUN",
                              "authorized_dispatch": False, "release": False, "target": "selected.py",
                              "symbol": "plus", "range": self.report["range"],
                              "copy_sha256": digest(self.raw), "source_sha256": digest(SRC),
                              "proposal_sha256": digest(PROPOSAL), "proposed_sha256": digest(CHANGED)})
        self.assertEqual(before, {f: f.read_bytes() for f in before})

    def test_correct_outer_pin_does_not_accept_another_proposal(self):
        other = wire({"before": "n + 1", "after": "n + 98"})
        changed, report = scope._inspect_exact(SRC, other, "selected.py", "plus")
        manufactured = copy._record(changed, report)
        self.artifact.write_bytes(manufactured)
        self._assert_hold(self.args[:-1] + [digest(manufactured)])

    def test_rejects_duplicate_missing_wrong_pin_and_same_file(self):
        self._assert_hold(self.args + self.args[-2:])
        self._assert_hold(self.args[:-2])
        self._assert_hold(self.args[:-1] + ["0" * 64])
        self._assert_hold(self.args[:-3] + [str(self.proposal), "--copy-sha256", digest(PROPOSAL)])

    def test_final_three_file_identity_recheck_rejects_local_drift(self):
        rebuild = copy._record

        def drift(changed, report):
            content = rebuild(changed, report)
            self.artifact.write_bytes(self.raw + b" ")
            return content

        with patch.object(copy, "_record", side_effect=drift):
            self._assert_hold(self.args)


if __name__ == "__main__":
    unittest.main()
