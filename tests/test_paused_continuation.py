"""055 contract units; installed witnesses use the genuine separate producer."""
import base64
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from distillflow import paused_continuation as subject
from distillflow.state import digest


def fixture(**changes):
    row = dict(synthetic_only=True, dispatch=False, release=False, execution_eligible=False,
               status="RESTAGED_PAUSED", state_role="restaged-task/fixture.sqlite",
               task_original="Goal: Continue the synthetic handoff.\n",
               task="fixture-restaged-" + "a"*32, snapshot_sha256="b"*64, stage_sha256="c"*64)
    row.update(changes)
    return json.dumps(row, sort_keys=True).encode("ascii") + b"\n"


class PausedContinuationTests(unittest.TestCase):
    def test_only_goal_and_unverified_history(self):
        line = fixture()
        path = Path.cwd() / "retained-terminal"
        with patch.object(subject, "_stage", return_value=path), \
                patch.object(subject, "_read_stable", return_value=line) as read:
            out = subject.prepare(str(path), digest(line), path.parent / "install")
        read.assert_called_once_with(path, subject._MAX_TERMINAL)
        self.assertEqual(out["status"], "UNSENT")
        self.assertEqual(out["origin"], "UNVERIFIED")
        self.assertEqual(out["historical"], dict(state="PAUSED_DECLARED", current_state="UNVERIFIED",
                                               pending="UNKNOWN"))
        self.assertEqual(out["selected_sha256"], digest(line))
        for flag in ("dispatch", "release", "execution_eligible", "formal_acceptance"):
            self.assertIs(out[flag], False)
        payload = base64.b64decode(out["instruction_request"]["original_b64"], validate=True)
        doc = json.loads(payload)
        self.assertEqual(doc["records"], [{"role": "goal", "text": "Continue the synthetic handoff.",
                                           "ranges": [[6, 37]]}])
        self.assertEqual(doc["task_id"], "public-paused-handoff")
        self.assertEqual(out["instruction_request"]["sha256"], digest(payload))
        for historical_id in ("a"*32, "b"*64, "c"*64, "restaged-task/fixture.sqlite"):
            self.assertNotIn(historical_id, json.dumps(out))
            self.assertNotIn(historical_id, payload.decode())

    def test_reject_bad_wire_and_repin_changed_semantics(self):
        valid = fixture()
        for line in (valid, valid[:-1] + b"\r\n"):
            self.assertEqual(subject._terminal_source(line, digest(line)).task_id, "public-paused-handoff")
        for invalid in (valid[:-1], valid + valid, b" " + valid,
                        b'{"dispatch": false, ' + valid[1:], fixture(dispatch=0),
                        fixture(status="UNKNOWN"), fixture(status="COMPLETE"),
                        fixture(task_original="Goal: Different.\n"), fixture(extra="untrusted"),
                        fixture(state_role="bad.db"), fixture(stage_sha256="C"*64),
                        b"x" * (subject._MAX_TERMINAL + 1)):
            with self.subTest(invalid=invalid[:60]), self.assertRaises(ValueError):
                subject._terminal_source(invalid, digest(invalid))
        with self.assertRaises(ValueError):
            subject._terminal_source(valid, "d"*64)

    def test_project_database_is_not_read(self):
        path = Path.cwd() / "restaged-task" / "fixture.sqlite"
        with patch.object(subject, "_stage", return_value=path), \
                patch.object(subject, "_read_stable") as read:
            with self.assertRaises(ValueError):
                subject.prepare(str(path), "a"*64, path.parent / "install")
        read.assert_not_called()
