"""Portable contract regression for hosted witness inputs; not native coverage."""

from base64 import b64decode
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from distillflow.local_draft_revision_review import compare_captured
from distillflow.local_verify_result import _confirmed_intent
from distillflow.one_local_reviewed_revision import _review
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

    def test_revision_needs_semantic_change_and_keeps_exact_reordered_preview(self):
        reorder_only = (b"Goal: Count synthetic lighthouse cards.\n"
                        b"Requirement: Keep the north stack last.\n"
                        b"Requirement: Keep the west stack.\n"
                        b"Inference: Leave this out.\n")
        old, old_pin = witness.ORIGINAL, digest(witness.ORIGINAL)
        baseline = (old, old_pin, _prepare_raw(old, old_pin))
        self.assertEqual(_confirmed_intent(baseline[2]), witness.ORIGINAL_INTENT)
        negative, dry_packet, code = compare_captured(*baseline, reorder_only, digest(reorder_only))
        self.assertEqual((code, negative["status"]), (0, "LOCAL_DRAFT_INTENT_REVIEW"))
        self.assertTrue(negative["comparison"]["source_bytes_changed"])
        self.assertFalse(negative["comparison"]["projected_content_changed"])
        unchanged_projection = _confirmed_intent(dry_packet)
        self.assertEqual(unchanged_projection,
                         [witness.ORIGINAL_INTENT[0], witness.ORIGINAL_INTENT[2], witness.ORIGINAL_INTENT[1]])
        with self.assertRaisesRegex(ValueError, "PERSONAL_DRAFT_WORKSPACE_HOLD"):
            _review(baseline, reorder_only, digest(reorder_only))

        revised, revised_pin = witness.REVISION, digest(witness.REVISION)
        positive, projected, code = compare_captured(*baseline, revised, revised_pin)
        self.assertEqual((code, positive["status"]), (0, "LOCAL_DRAFT_INTENT_REVIEW"))
        self.assertTrue(positive["comparison"]["source_bytes_changed"])
        self.assertTrue(positive["comparison"]["projected_content_changed"])
        review_pin, retained = _review(baseline, revised, revised_pin)
        self.assertEqual(review_pin, digest(canonical(positive) + b"\n"))
        self.assertEqual(retained, projected)
        self.assertEqual(_confirmed_intent(retained), witness.REVISION_INTENT)
        self.assertNotEqual(_confirmed_intent(retained), witness.ORIGINAL_INTENT)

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
