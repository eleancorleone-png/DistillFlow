"""050 fixed source and isolated state checks; hosted install evidence is separate."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from distillflow import handoff_review_cli as review
from distillflow.state import FixtureAuthority, State, StateError, digest


def result_line():
    return dict(dispatch=False, release=False, execution_eligible=False, synthetic_only=True,
                task="fixture-installed", source_role="fixture.sqlite",
                recovery_role="recovered.sqlite", snapshot_status="SUSPENDED_HISTORY_ONLY",
                status="RECOVERED_SNAPSHOT", stage_sha256="a" * 64, backup_sha256="b" * 64,
                task_original="Goal: Continue the synthetic handoff.\n")


def wire(row, ending=b"\n"):
    return json.dumps(row, sort_keys=True, allow_nan=False).encode("ascii") + ending


class FixedRestage(unittest.TestCase):
    def test_exact_ascii_line_with_pin_and_no_additional_inputs(self):
        row = result_line()
        for ending in (b"\n", b"\r\n"):
            data = wire(row, ending)
            self.assertEqual(review._restage_original(data, digest(data)),
                             row["task_original"].encode())
        for key, value in (("task_original", "other"), ("dispatch", 0), ("synthetic_only", 1),
                           ("permission", True), ("stage_sha256", "A" * 64),
                           ("status", "CONFIRM"), ("result", None)):
            bad = deepcopy(row)
            bad[key] = value
            raw = wire(bad)
            with self.subTest(key=key), self.assertRaises(ValueError):
                review._restage_original(raw, digest(raw))
        data = wire(row)
        for bad in (data + b"\n", b" " + data, data[:-1],
                    b'{"dispatch": false, ' + data[1:], b"x" * 8193):
            with self.subTest(length=len(bad)), self.assertRaises(ValueError):
                review._restage_original(bad, digest(bad))
        with self.assertRaises(ValueError):
            review._restage_original(data, "0" * 64)

    def test_one_fresh_state_with_no_claim_permission_or_old_metadata(self):
        with tempfile.TemporaryDirectory() as path:
            root = Path(path).resolve()
            installed, work = root / "install", root / "work"
            installed.mkdir()
            work.mkdir()
            snapshot = root / "snapshot.json"
            raw = wire(result_line())
            snapshot.write_bytes(raw)
            prompts = []
            def confirm(_):
                self.assertEqual(list(work.iterdir()), [])
                return prompts[0]["confirm"].encode("ascii")
            # Test-state creation uses the OS's exclusive mkdir with a private
            # temporary parent. Native installed Windows DACL is witnessed separately.
            def exclusive(directory, _):
                child = directory / "restaged-task"
                child.mkdir(mode=0o700)
                return child
            with patch.object(review, "_restage_create_home", side_effect=exclusive):
                reply = review._restage_run(str(snapshot), digest(raw), work, installed,
                                            "1" * 64, recheck=lambda: not list(work.iterdir()),
                                            emit=prompts.append, read=confirm)
            self.assertEqual(reply["status"], "RESTAGED_PAUSED")
            self.assertRegex(reply["task"], r"^fixture-restaged-[0-9a-f]{32}$")
            target = work / "restaged-task" / "fixture.sqlite"
            with closing(sqlite3.connect(target.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
                self.assertEqual(db.execute("SELECT bytes FROM artifact").fetchall(),
                                 [(result_line()["task_original"].encode(),)])
                [(record, body)] = db.execute("SELECT id,body FROM record").fetchall()
                self.assertEqual(record, "w09-fixture:" + reply["task"] + ":stage")
                self.assertEqual(json.loads(body)["task_id"], reply["task"])
                self.assertNotIn(b"fixture-installed", body)
                self.assertEqual(db.execute("SELECT count(*) FROM ledger").fetchone()[0], 0)
            with self.assertRaises(StateError):
                State(target, FixtureAuthority())
            self.assertEqual(snapshot.read_bytes(), raw)

    def test_cancel_replaced_source_correct_bytes_and_target_drift_leave_no_project(self):
        for case in ("cancel", "source", "target"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as path:
                root = Path(path).resolve()
                installed, work = root / "install", root / "work"
                installed.mkdir()
                work.mkdir()
                snapshot = root / "snapshot.json"
                raw = wire(result_line())
                snapshot.write_bytes(raw)
                prompts = []

                def answer(_):
                    self.assertEqual(list(work.iterdir()), [])
                    if case == "source":
                        alternate = root / "second.json"
                        alternate.write_bytes(raw)
                        alternate.replace(snapshot)
                    if case == "target":
                        (work / "occupied.txt").write_text("synthetic neighbour")
                    return b"CANCEL" if case == "cancel" else prompts[0]["confirm"].encode("ascii")

                with patch.object(review, "_restage_create_home") as create:
                    reply = review._restage_run(str(snapshot), digest(raw), work, installed,
                                                "1" * 64, recheck=lambda: not list(work.iterdir()),
                                                emit=prompts.append, read=answer)
                create.assert_not_called()
                self.assertEqual(reply["status"], "HOLD")
                self.assertFalse((work / "restaged-task").exists())
