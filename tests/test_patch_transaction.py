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


class PublicHalfVerdictTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        f = tx._half_fixture()
        cls.intent = dict(profile=tx._PROFILE, fixture_profile=f["profile"],
                          root="test-journal", transaction_id="unit", source_root="fixture",
                          source="fixture/logic.py", scope=f["profile"] + ":" + "1" * 64,
                          target="logic.py", symbol="half", release=False, case_count=2,
                          proposal_sha256=tx.digest(tx._half_proposal()),
                          source_sha256=tx.digest(ORIGINAL), candidate_sha256=tx.digest(FIX),
                          policy_sha256=tx.policy_sha256(f["policy"]))
        cls.arms = [tx.run_policy(source, f["policy"], expected_policy_sha256=cls.intent["policy_sha256"])
                    for source in (ORIGINAL, FIX)]

    def test_real_ordered_policy_and_coherent_failure(self):
        before, after = self.arms
        self.assertTrue(tx._verdict(before, self.intent, baseline=True))
        self.assertTrue(tx._verdict(after, self.intent, baseline=False))
        # A complete candidate failure is a negative verdict, not an exception.
        failure = dict(before, source_sha256=after["source_sha256"])
        self.assertFalse(tx._verdict(failure, self.intent, baseline=False))
        mixed = [dict(observed=2, passed=True), dict(observed=7, passed=False)]
        self.assertFalse(tx._verdict(dict(before, results=mixed), self.intent, baseline=True))

    def test_exact_report_and_frozen_bindings(self):
        for baseline, row in zip((True, False), self.arms):
            first, last = row["results"]
            for change in (dict(results=[first]), dict(results=[last, first]),
                           dict(results=[dict(first, observed=2.0), last]),
                           dict(results=[dict(first, observed=True), last]),
                           dict(results=[dict(first, passed=1), last]),
                           dict(results=[dict(first, expected=2), last]),
                           dict(results=[first, dict(last, observed=3 if baseline else 2)]),
                           dict(case_count=2.0), dict(failed=baseline), dict(extra=1),
                           dict(source_sha256="0" * 64), dict(policy_sha256="0" * 64)):
                with self.subTest(baseline=baseline, change=change), self.assertRaises(ValueError):
                    tx._verdict(dict(row, **change), self.intent, baseline=baseline)
            for field in ("source_sha256", "candidate_sha256", "proposal_sha256", "policy_sha256"):
                altered = dict(self.intent, **{field: "0" * 64})
                matching = dict(row, source_sha256=altered["source_sha256" if baseline else "candidate_sha256"],
                                policy_sha256=altered["policy_sha256"])
                with self.subTest(field=field, baseline=baseline), self.assertRaises(ValueError):
                    tx._verdict(matching, altered, baseline=baseline)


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

    def _public(self, name):
        f = tx._half_fixture()
        source = self.args["source_root"] / f["target"]
        source.write_bytes(ORIGINAL)
        return dict(self.args, source=source, transaction_id=name, fixture=True,
                    scope=f["profile"] + ":" + "1" * 64, proposal=tx._half_proposal())

    def test_half_first_decision_and_limited_compensation(self):
        run = tx.run_policy
        for case in ("BASELINE", "CONFLICT_PASS", "CONFLICT_FAIL", "MISSING",
                     "TIMEOUT", "UNKNOWN", "REJECTED", "FAIL"):
            args = self._public(case)
            plan = tx.preview(**args)

            def observed(source, policy, **kw):
                row = run(source, policy, **kw)
                if source == ORIGINAL:
                    if case == "BASELINE":
                        row["results"][1]["observed"] = 3
                elif case == "CONFLICT_PASS":
                    row["results"][1]["observed"] = 2
                elif case in ("FAIL", "CONFLICT_FAIL"):
                    row.update(status="FAIL", passed=1, failed=1)
                    row["results"][1]["passed"] = False
                    if case == "FAIL":
                        row["results"][1]["observed"] = 2
                elif case == "MISSING":
                    row["results"].pop()
                else:
                    row.update(status=case, results=[], passed=0, failed=0)
                return row

            with self.subTest(case=case), patch.object(tx, "run_policy", side_effect=observed) as runner:
                report = invoke(args, plan)
                self.assertEqual(runner.call_count, 1 if case == "BASELINE" else 2)
                self.assertEqual(report["status"], "RESTORED" if case == "FAIL" else "HOLD", report)
                self.assertIs(report["restored"], True)
                self.assertIs(report["release"], False)
                self.assertIsNone(report["delivery"])
                self.assertEqual((args["root"] / ("tx-" + case) / "work.py").read_bytes(), ORIGINAL)
                self.assertEqual(args["source"].read_bytes(), ORIGINAL)

    def test_half_verified_reentry_never_runs_or_repairs(self):
        args = self._public("request")
        plan = tx.preview(**args)
        valid = invoke(args, plan)
        self.assertEqual(valid["status"], "VERIFIED", valid)
        ref = dict(self._ref(args), fixture_only=True)
        journal = self.work.parent / "state.json"
        state, _ = json.loads(journal.read_bytes())

        def snapshot():
            return {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.work.parent.iterdir()}

        def check(expected):
            before = snapshot()
            with patch.object(tx, "run_policy") as runner, patch.object(tx, "_restore") as restore:
                for read in (lambda: tx.status(**ref), lambda: tx.recover(**ref), lambda: invoke(args, plan)):
                    row = read()
                    if expected is not None:
                        self.assertEqual(row, expected)
                    else:
                        self.assertEqual(row["status"], "HOLD", row)
                        self.assertIs(row["restored"], False)
                        self.assertIs(row["release"], False)
                        self.assertIsNone(row["delivery"])
                    self.assertEqual(snapshot(), before)
                    self.assertEqual(args["source"].read_bytes(), ORIGINAL)
                runner.assert_not_called()
                restore.assert_not_called()

        check(valid)
        state["result"]["results"][1]["observed"] = 2
        journal.write_bytes(tx.wire([state, tx.digest(tx.wire(state))]))
        check(None)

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
