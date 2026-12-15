"""Real Windows filesystem/process tests using an offline R36-shaped proposal."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from distillflow import patch_transaction as tx


ORIGINAL = b"def half(n):\n    return n // 2\n"
FIX = b"def half(n):\n    return (n + 1) // 2\n"
BAD = b"def half(n):\n    return (n + 2) // 2\n"


def inputs(directory, candidate=FIX, transaction_id="request"):
    workspace = Path(directory) / "workspace"
    workspace.mkdir(exist_ok=True)
    source = workspace / "working.py"
    policy = {"symbol": "half", "timeout_ms": 5000,
              "cases": [{"args": [4], "expected": 2}, {"args": [5], "expected": 3}]}
    meta = dict(target="logic.py", symbol="half", source_sha256=tx.digest(ORIGINAL))
    proposal = dict(status="PROPOSAL_READY", decision="SEMANTIC_REVIEW_REQUIRED", **meta,
                    proposed_sha256=tx.digest(candidate), proposed_utf8=candidate.decode(),
                    diff=tx._display_diff(ORIGINAL, candidate, "logic.py"))
    return dict(root=Path(directory) / "private", transaction_id=transaction_id,
                source_root=workspace, source=source, **meta, scope="synthetic-policy", candidate=candidate,
                policy=policy, proposal=json.dumps(proposal).encode())


def invoke(args, plan):
    return tx.execute(**args, approve_apply=plan["apply_sha256"], approve_test=plan["test_sha256"])


def _interrupted(directory, point):
    # Test process only. Kill before applying, between renames, while testing,
    # after collecting a verdict or during rollback; no production crash hooks.
    args = inputs(directory, BAD if point == "ROLLBACK" else FIX)
    save, move = tx._save, tx._move

    def save_and_stop(folder, state, phase, **updates):
        if point == "RESULT" and phase == "VERIFIED":
            os._exit(71)
        save(folder, state, phase, **updates)
        if point == phase:
            os._exit(71)

    def move_and_stop(folder, origin, dest, expected):
        move(folder, origin, dest, expected)
        if (point == "BETWEEN" and dest == "before.bin" or
                point == "ROLLBACK" and dest == "rejected.bin"):
            os._exit(71)

    tx._save, tx._move = save_and_stop, move_and_stop
    if point == "CHILD":
        run = subprocess.Popen

        def start(*args, **kwargs):
            child = run(*args, **kwargs)
            if (Path(directory) / "private/tx-request/before.bin").exists():
                os._exit(71)
            return child
        subprocess.Popen = start
    invoke(args, tx.preview(**args))


@unittest.skipUnless(os.name == "nt", "Windows private local filesystem")
class PatchTransactionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(dir=Path.cwd())
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.args = inputs(self.directory)
        self.args["source"].write_bytes(ORIGINAL)
        self.args["root"].mkdir()
        self.work = self.args["root"] / "tx-request" / "work.py"

    def _ref(self, args):
        return dict(root=args["root"], transaction_id=args["transaction_id"],
                    intent_sha256=tx.preview(**args)["intent_sha256"])

    def test_verified_and_repeat_status_only(self):
        plan = tx.preview(**self.args)
        self.assertFalse(self.work.parent.exists())
        row = invoke(self.args, plan)
        self.assertEqual(row["status"], "VERIFIED", row)
        self.assertEqual(row["baseline"]["failed"], 1)
        self.assertEqual(row["result"]["passed"], 2)
        self.assertEqual(Path(row["delivery"]).read_bytes(), FIX)
        self.assertFalse(row["release"])
        self.assertEqual(self.args["source"].read_bytes(), ORIGINAL)
        with patch.object(tx, "run_policy") as runner:
            self.assertEqual(invoke(self.args, plan), row)
            self.assertEqual(tx.recover(**self._ref(self.args)), row)
            runner.assert_not_called()
        self.work.write_bytes(b"later edits")
        self.assertEqual(tx.status(**self._ref(self.args))["status"], "HOLD")
        self.assertEqual(self.work.read_bytes(), b"later edits")

    def test_logic_error_restores_controlled_bytes(self):
        args = inputs(self.directory, BAD)
        row = invoke(args, tx.preview(**args))
        self.assertEqual(row["status"], "RESTORED", row)
        self.assertTrue(row["restored"])
        self.assertEqual(row["result"]["status"], "FAIL")
        self.assertEqual(self.work.read_bytes(), ORIGINAL)
        self.assertIsNone(row["delivery"])
        self.assertEqual(tx.recover(**self._ref(args)), row)

    def test_stale_or_swapped_approvals_rejected_before_creation(self):
        plan = tx.preview(**self.args)
        for updated in [dict(proposal=self.args["proposal"] + b" "),
                        dict(candidate=BAD), dict(symbol="wrong"), dict(scope="other"),
                        dict(transaction_id="../outside"), dict(transaction_id="other"),
                        dict(policy=dict(self.args["policy"], timeout_ms=6000))]:
            with self.assertRaises(ValueError):
                invoke(dict(self.args, **updated), plan)
        for a, b in [("", ""), (plan["test_sha256"], plan["apply_sha256"]),
                     (plan["apply_sha256"], plan["apply_sha256"])]:
            with self.assertRaises(ValueError):
                tx.execute(**self.args, approve_apply=a, approve_test=b)
        self.args["source"].write_bytes(b"uncommitted")
        with self.assertRaises(ValueError):
            invoke(self.args, plan)
        self.assertEqual(self.args["source"].read_bytes(), b"uncommitted")
        self.assertFalse(list(self.args["root"].iterdir()))

    def test_sandbox_and_original_tree_are_disjoint(self):
        project = self.args["source_root"]
        child = project / "nested"
        child.mkdir()
        for root in (project, self.directory, child, Path(str(child).upper())):
            with self.assertRaises(ValueError):
                tx.preview(**dict(self.args, root=root))
        with self.assertRaises(ValueError):
            tx.preview(**dict(self.args, source_root=child))
        self.assertFalse(list(child.iterdir()))

    def test_outside_function_rejected(self):
        with self.assertRaises(ValueError):
            tx.preview(**inputs(self.directory, FIX + b"\nother = 1\n"))

    def test_intervening_edit_is_not_clobbered(self):
        args = inputs(self.directory, BAD)
        run = tx.run_policy

        def changed(source, policy, **kw):
            if source == BAD:
                self.work.write_bytes(b"operator edit")
            return run(source, policy, **kw)

        with patch.object(tx, "run_policy", changed):
            row = invoke(args, tx.preview(**args))
        self.assertEqual(row["status"], "HOLD")
        self.assertFalse(row["restored"])
        self.assertEqual(tx.recover(**self._ref(args))["status"], "HOLD")
        self.assertEqual(self.work.read_bytes(), b"operator edit")

    def test_failed_application_compensates_without_replay(self):
        persist = tx._persist

        def fail(folder, name, data, **kwargs):
            if name == "work.py" and data == FIX:
                raise OSError("controlled application failure")
            return persist(folder, name, data, **kwargs)

        with patch.object(tx, "_persist", fail):
            row = invoke(self.args, tx.preview(**self.args))
        self.assertEqual(row["status"], "HOLD")
        self.assertTrue(row["restored"])
        self.assertEqual(self.work.read_bytes(), ORIGINAL)

    def test_unknown_outcome_holds_even_after_restore(self):
        run = tx.run_policy
        for kind in ["UNKNOWN", "ENVIRONMENT_ERROR", "TIMEOUT", "INTERRUPTED"]:
            args = inputs(self.directory, transaction_id=kind)

            def unknown(source, policy, **kw):
                if source == ORIGINAL:
                    return run(source, policy, **kw)
                return dict(status=kind, policy_sha256=kw["expected_policy_sha256"],
                            source_sha256=tx.digest(source), case_count=2)

            with patch.object(tx, "run_policy", unknown):
                row = invoke(args, tx.preview(**args))
            self.assertEqual((row["status"], row["reason"], row["restored"]),
                             ("HOLD", "TEST_" + kind, True))

    def _crash(self, point):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            args = inputs(d, BAD if point == "ROLLBACK" else FIX)
            args["source"].write_bytes(ORIGINAL)
            args["root"].mkdir()
            ref = self._ref(args)
            script = ("import sys; sys.path.insert(0, 'tests'); "
                      "from test_patch_transaction import _interrupted; "
                      "_interrupted(sys.argv[1],sys.argv[2])")
            result = subprocess.run([sys.executable, "-B", "-S", "-c", script, d, point],
                                    timeout=30)
            self.assertEqual(result.returncode, 71)
            self.assertEqual(tx.status(**ref)["status"], "IN_PROGRESS")
            with patch.object(tx, "run_policy") as runner:
                row = tx.recover(**ref)
                self.assertEqual(row["status"], "RESTORED" if point == "ROLLBACK" else "HOLD", row)
                self.assertTrue(row["restored"], row)
                self.assertEqual((args["root"] / "tx-request/work.py").read_bytes(), ORIGINAL)
                self.assertEqual(args["source"].read_bytes(), ORIGINAL)
                self.assertEqual(tx.recover(**ref), row)
                self.assertEqual(invoke(args, tx.preview(**args)), row)
                runner.assert_not_called()

    def test_both_verdict_bindings_and_counts(self):
        intent = tx.preview(**self.args)["intent"]
        for baseline, data in ((True, ORIGINAL), (False, FIX)):
            row = tx.run_policy(data, self.args["policy"],
                                expected_policy_sha256=intent["policy_sha256"])
            self.assertTrue(tx._verdict(row, intent, baseline=baseline))
            for change in [dict(policy_sha256="0" * 64), dict(source_sha256="0" * 64),
                           dict(case_count=3), dict(results=[]), dict(passed=99)]:
                with self.assertRaises(ValueError):
                    tx._verdict(dict(row, **change), intent, baseline=baseline)

    def test_corrupt_journal_does_not_authorize_reentry(self):
        plan = tx.preview(**self.args)
        row = invoke(self.args, plan)
        self.assertEqual(row["status"], "VERIFIED")
        (self.work.parent / "state.json").write_bytes(b"partial")
        with patch.object(tx, "run_policy") as runner:
            self.assertEqual(invoke(self.args, plan)["status"], "HOLD")
            self.assertEqual(tx.recover(**self._ref(self.args))["status"], "HOLD")
            runner.assert_not_called()
        self.assertEqual(self.work.read_bytes(), FIX)

    def test_concurrent_transaction_cannot_restore_or_retest(self):
        plan = tx.preview(**self.args)
        ref = self._ref(self.args)
        original = tx.run_policy
        entered = []

        def contender(*args, **kwargs):
            entered.append(True)
            self.assertEqual(invoke(self.args, plan)["status"], "HOLD")
            self.assertEqual(tx.recover(**ref)["status"], "HOLD")
            return original(*args, **kwargs)

        with patch.object(tx, "run_policy", contender):
            row = invoke(self.args, plan)
        self.assertEqual(row["status"], "VERIFIED", row)
        self.assertEqual(len(entered), 2)

    def test_real_process_exit(self):
        for phase in ("BASELINE", "BETWEEN", "TESTING", "CHILD", "RESULT", "ROLLBACK"):
            with self.subTest(phase=phase):
                self._crash(phase)
