"""Portable contract regression for hosted witness inputs; not native coverage."""

from base64 import b64decode
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from distillflow.selected_task_intent import _draft_capsule, _prepare_raw
from distillflow.state import canonical, digest

TOOLS = str(Path(__file__).resolve().parents[1] / "tools")
with patch.object(sys, "path", [TOOLS, *sys.path]):
    import check_installed_local_confirmed_intent_preview_120 as legacy
    import check_installed_local_result_registration_140 as witness


class RegistrationFixtureWire(unittest.TestCase):
    def emitted(self, original):
        pin = digest(original)
        packet = _prepare_raw(original, pin)
        endings = os.linesep.encode("ascii")
        return packet, iter((SimpleNamespace(returncode=0, stderr=b"", stdout=canonical(packet)+endings),
                             SimpleNamespace(returncode=0, stderr=b"",
                                             stdout=canonical(_draft_capsule(original, pin, packet))+endings)))

    def test_old_fixture_default_and_new_ordered_roles(self):
        packet, frames = self.emitted(legacy.GUIDE_TASK)
        with patch.object(legacy, "launch", side_effect=lambda *_a, **_kw: next(frames)):
            self.assertEqual(legacy.byte_oracle(None, None, None, legacy.GUIDE_TASK)[1], packet)
        _, frames = self.emitted(witness.ORIGINAL)
        with patch.object(legacy, "launch", side_effect=lambda *_a, **_kw: next(frames)):
            with self.assertRaisesRegex(legacy.Hold, "NATIVE_ROLES_AND_PINS"):
                legacy.byte_oracle(None, None, None, witness.ORIGINAL)
        packet, frames = self.emitted(witness.ORIGINAL)
        with patch.object(legacy, "launch", side_effect=lambda *_a, **_kw: next(frames)):
            self.assertEqual(legacy.byte_oracle(None, None, None, witness.ORIGINAL,
                expected_roles=("goal", "confirmed", "confirmed", "inferred"))[1], packet)
        base = json.loads(b64decode(packet["instruction_request"]["original_b64"], validate=True))
        revised, _ = self.emitted(witness.REVISION)
        revised_base = json.loads(b64decode(revised["instruction_request"]["original_b64"], validate=True))
        for frame, selected in ((base, witness.ORIGINAL_INTENT), (revised_base, witness.REVISION_INTENT)):
            self.assertEqual([{"role": r["role"], "text": r["text"]} for r in frame["records"]
                              if r["role"] in ("goal", "confirmed")], selected)

    def test_guided_expected_shape_is_decoded_ir_not_native_envelope(self):
        packet, frames = self.emitted(witness.ORIGINAL)
        projection = json.loads(b64decode(packet["instruction_request"]["original_b64"], validate=True))
        checkpoint = RuntimeError("stop immediately after expected projection")
        shown = []

        def fake_guided(_launcher, _caller, _workspace, _old, expected):
            shown.append(expected)
            raise checkpoint

        with patch.object(legacy, "launch", side_effect=lambda *_a, **_kw: next(frames)):
            with patch.object(witness, "staged_guided", side_effect=fake_guided):
                with self.assertRaises(RuntimeError) as stop:
                    witness.seed(None, None, None, None, None, None, None)
        self.assertIs(stop.exception, checkpoint)
        self.assertEqual({"status": "UNSENT_PREVIEW", "w06": shown[0]},
                         {"status": "UNSENT_PREVIEW", "w06": projection})
        self.assertNotEqual(shown[0], packet)


if __name__ == "__main__":
    unittest.main()
