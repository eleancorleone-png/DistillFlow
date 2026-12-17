"""Focused behavior for the installed-product pair implementation."""
from base64 import b64decode
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from distillflow import workspace_research as subject
from distillflow.state import digest


class MachineReferencePairTests(unittest.TestCase):
    def _scenario(self, response):
        frames, approvals, states = [], [], []
        continuation = dict(recheck=True)
        original_approve = subject.reuse.TaskReuse.approve
        original_seed = subject._seed

        def seed(state, broker):
            states.append((state, broker, state._lease))
            return original_seed(state, broker)

        def approve(lane, policy, **kwargs):
            approvals.append((lane._revision, lane._state._lease, lane._source.sha256))
            return original_approve(lane, policy, **kwargs)

        def read(timeout):
            return response(frames, continuation)

        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            with patch.object(subject, "_seed", seed), patch.object(
                subject.reuse.TaskReuse, "approve", approve
            ):
                result = subject._machine_prepare(
                    None, home, pair=True, recheck=lambda _: continuation["recheck"],
                    emit=frames.append, read=read,
                )
        self.assertEqual(len(states), 1)
        state, broker, lease = states[0]
        self.assertTrue(state._closed)
        self.assertFalse(broker.policy._tickets)
        self.assertTrue(all(entry[1] is lease for entry in approvals))
        self.assertEqual(len({frame["sequence_sha256"] for frame in frames + ([result] if result else [])}), 1)
        self.assertEqual(len(broker.fixture_effects()), 2 + len(approvals))
        return frames, approvals, result

    def test_both_only_read_their_selected_payload(self):
        frames, approvals, result = self._scenario(lambda f, _: f[-1]["confirm"].encode())
        self.assertIsNone(result)
        self.assertEqual([f["status"] for f in frames], ["MATCH", "UNSENT", "MATCH", "UNSENT"])
        self.assertEqual([f["turn"] for f in frames], [1, 1, 2, 2])
        self.assertEqual([x[0] for x in approvals], [1, 2])
        self.assertNotEqual(approvals[0][2], approvals[1][2])
        for frame, example in zip(frames[1::2], subject.reuse._EXAMPLES, strict=True):
            pin = example.pin
            reference = frame["reference_only"]
            self.assertEqual(reference["source"]["line"], example.line)
            self.assertEqual(reference["source"]["resource"], pin.resource)
            self.assertEqual(digest(b64decode(reference["original_b64"])), pin.content_sha256)
            self.assertEqual(len(b64decode(reference["original_b64"])), pin.byte_count)
            self.assertFalse(frame["dispatch"])
            self.assertFalse(frame["release"])

    def test_first_eof_does_not_invite_second(self):
        frames, approvals, result = self._scenario(lambda f, _: None)
        self.assertEqual([f["status"] for f in frames], ["MATCH"])
        self.assertEqual(approvals, [])
        self.assertEqual((result["turn"], result["status"], result["read_observation"]),
                         (1, "HOLD", "NO_READ_REQUESTED"))

    def test_replayed_first_answer_does_not_approve_second(self):
        frames, approvals, result = self._scenario(lambda f, _: f[0]["confirm"].encode())
        self.assertEqual([f["status"] for f in frames], ["MATCH", "UNSENT", "MATCH"])
        self.assertEqual([x[0] for x in approvals], [1])
        self.assertEqual((result["turn"], result["status"], result["read_observation"]),
                         (2, "HOLD", "NO_READ_REQUESTED"))
        self.assertNotEqual(frames[0]["confirm"], frames[2]["confirm"])

    def test_directory_recheck_failure_before_second_effect(self):
        def refuse_second(frames, gate):
            if frames[-1]["turn"] == 2:
                gate["recheck"] = False
            return frames[-1]["confirm"].encode()

        frames, approvals, result = self._scenario(refuse_second)
        self.assertEqual([f["status"] for f in frames], ["MATCH", "UNSENT", "MATCH"])
        self.assertEqual([x[0] for x in approvals], [1])
        self.assertEqual((result["turn"], result["status"], result["read_observation"]),
                         (2, "HOLD", "NO_READ_REQUESTED"))
