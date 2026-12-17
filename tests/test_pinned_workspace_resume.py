"""Focused defensive checks; hosted installed Windows supplies native proof."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from distillflow import patch_transaction as tx
from distillflow import personal_fixture_cli as cli
from distillflow._ollama import digest, wire
from distillflow.patch_test_policy import policy_sha256


class ResumeConfirmationTests(TestCase):
    def _exercise(self, answer, *, drift=False, write_raises=False, late=False):
        prompts, observations = [], []
        depth = 0

        @contextmanager
        def lock(folder):
            nonlocal depth
            self.assertEqual(depth, 0)
            depth += 1
            observations.append("lock")
            try:
                yield ("same-lock",)
            finally:
                depth -= 1
                observations.append("unlock")

        def capture(folder, txid, pin, held):
            self.assertEqual(depth, 1)
            observations.append("snapshot")
            return {"fixed": True}, ("5" if drift and prompts else "4") * 64

        def emit(prompt):
            self.assertEqual(depth, 0)
            prompts.append(prompt)

        def read(remaining):
            self.assertEqual(depth, 0)
            self.assertGreater(remaining, 0)
            return prompts[0]["challenge"].encode("ascii") if answer == "current" else answer

        def restore(folder, state, reason, *, uncertain):
            self.assertEqual(depth, 1)
            self.assertEqual(state, {"fixed": True})
            self.assertEqual(reason, "INTERRUPTED_APPLYING")
            self.assertTrue(uncertain)
            observations.append("restore")
            if write_raises:
                raise OSError()
            return {"status": "HOLD", "restored": True, "release": False}

        times = [0, 1, 40 * 10**9] if late else [0, 1, 2, 3, 4]
        with patch.object(tx, "_resume_folder", return_value=Path("fixed")), \
             patch.object(tx, "_lock", lock), patch.object(tx, "_resume_snapshot", capture), \
             patch.object(tx, "_restore", restore), patch.object(cli, "monotonic_ns", side_effect=times):
            result = cli._resume_run("fixed", "a"*32, "b"*64, "install", emit=emit, read=read)
        return result, prompts, observations

    def test_requires_fresh_confirmation_outside_lock_then_restores_once(self):
        result, prompts, events = self._exercise("current")
        self.assertTrue(result["restored"])
        self.assertEqual(prompts[0]["scope"], "RESTORE_ONE_FIXED_PINNED_ISOLATED_COPY")
        self.assertRegex(prompts[0]["challenge"], "^CONFIRM ISOLATED RECOVERY [0-9a-f]{64}$")
        self.assertEqual(events, ["lock", "snapshot", "unlock", "lock", "snapshot", "restore", "unlock"])

    def test_rejects_absent_cancel_old_expired_and_current_snapshot_drift(self):
        for answer, drift, late in ((None, False, False), (b"CANCEL", False, False),
                                    (b"CONFIRM ISOLATED RECOVERY " + b"0"*64, False, False),
                                    ("current", False, True), ("current", True, False)):
            with self.subTest(answer=answer, drift=drift, late=late):
                result, _, events = self._exercise(answer, drift=drift, late=late)
                self.assertEqual(result["status"], "HOLD")
                self.assertFalse(result["restored"])
                self.assertNotIn("restore", events)

    def test_write_uncertainty_is_not_success_or_retry(self):
        result, _, events = self._exercise("current", write_raises=True)
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertIsNone(result["restored"])
        self.assertEqual(events.count("restore"), 1)


class ResumeSnapshotTests(TestCase):
    def test_exact_applying_with_both_isolated_bytes_and_fixed_baseline(self):
        f = tx._half_fixture()
        original, candidate = f["source_utf8"].encode(), f["candidate_utf8"].encode()
        txid = "a"*32
        with TemporaryDirectory() as temp:
            home = Path(temp)
            root, source = home / "transactions", home / "source"
            folder = root / ("tx-" + txid)
            folder.mkdir(parents=True)
            intent = dict(profile=tx._PROFILE, root=str(root), transaction_id=txid,
                          scope=tx._HALF_PROFILE + ":" + "3"*64, source_root=str(source),
                          source=str(source / "logic.py"), target=f["target"], symbol=f["symbol"],
                          source_sha256=digest(original), proposal_sha256=digest(tx._half_proposal()),
                          candidate_sha256=digest(candidate), policy_sha256=policy_sha256(f["policy"]),
                          case_count=2, release=False, fixture_profile=tx._HALF_PROFILE,
                          pinned_data=tx.half_binding())
            state = dict(intent=intent, phase="APPLYING", reason=None, restored=False,
                         result=None, baseline=tx._pinned_run(original, intent, baseline=True))
            bodies = {"state.json": b"", "before.bin": original, "work.py": candidate}

            def read(path, limit):
                return bodies[path.name], (path.name, 1, 2, 3, 4)

            for name in tx._RESUME_FILES:
                (folder / name).touch()
            pin = digest(wire(intent))

            def save(row):
                bodies["state.json"] = wire([row, digest(wire(row))])

            with patch.object(tx, "_resume_read", read), patch.object(tx, "_resume_dir", return_value=(1, 2, 3, 4)):
                save(state)
                checked, stamp = tx._resume_snapshot(folder, txid, pin, ("lock",))
                self.assertEqual(checked, state)
                self.assertEqual(len(stamp), 64)
                with self.assertRaises(ValueError):
                    tx._resume_snapshot(folder, txid, "e"*64, ("lock",))
                for phase in ("TESTING", "VERIFIED", "RESTORING", "HOLD"):
                    save(dict(state, phase=phase))
                    with self.assertRaises(ValueError):
                        tx._resume_snapshot(folder, txid, pin, ("lock",))
                save(state)
                bodies["work.py"] = original
                with self.assertRaises(ValueError):
                    tx._resume_snapshot(folder, txid, pin, ("lock",))
                bodies["work.py"] = candidate
                (folder / "rejected.bin").touch()
                with self.assertRaises(ValueError):
                    tx._resume_snapshot(folder, txid, pin, ("lock",))
