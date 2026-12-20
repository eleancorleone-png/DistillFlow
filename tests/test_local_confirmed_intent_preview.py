"""Focused synthetic projection tests; hosted native witness tests the guarded CLI."""

from base64 import b64encode
import json
import unittest

from distillflow.intent import Source, analyze_intent
from distillflow.local_verify_result import _confirmed_intent


def preview(lines, *, change=None):
    frame = analyze_intent(Source.capture("synthetic-projection-test", lines.encode("utf-8")))
    if change is not None:
        change(frame)
    frame_bytes = json.dumps(frame).encode("ascii")
    return _confirmed_intent({"instruction_request": {"original_b64": b64encode(frame_bytes).decode("ascii")}})


class ConfirmedIntentProjectionTests(unittest.TestCase):
    def test_order_and_unselected_path_not_emitted(self):
        self.assertEqual(preview("Goal: Café.\nSuggestion: Check /synthetic/thing.\n"
                                 "Requirement: Retain the heading.\nInference: Omit this.\n"
                                 "Requirement: Preserve its order.\n"), [
            {"role": "goal", "text": "Café."},
            {"role": "confirmed", "text": "Retain the heading."},
            {"role": "confirmed", "text": "Preserve its order."},
        ])

    def test_unsupported_input_is_not_shortened_or_guessed(self):
        cases = [
            "A plain starter task.",
            "Goal: A.\nInference: B.\n",
            "Goal: A.\nRequirement: B.\nRequirement: B.\n",
            "Goal: A.\nRequirement: A.\n",
            "Goal: A.\nConflict: B.\nRequirement: C.\n",
            "Goal: A.\nRequirement: Do B.\nRequirement: Do not B.\n",
            "Goal: A.\nRequirement: Go to /synthetic/path.\n",
            "Goal: A.\nRequirement: B\u2028C.\n",
            "Goal: A.\nRequirement: " + "é" * 513 + "\n",
            "Goal: " + "a" * 1024 + "\n" + "".join(
                "Requirement: " + ch * 1024 + "\n" for ch in "bcde"),
            "Goal: A.\n" + "".join(f"Requirement: Line {i}.\n" for i in range(8)),
        ]
        for case in cases:
            with self.subTest(kind=cases.index(case)):
                with self.assertRaises(ValueError):
                    preview(case)

    def test_unknown_shapes_are_refused(self):
        base = "Goal: A.\nRequirement: B.\n"
        def wrong_role(frame):
            frame["records"][1]["role"] = "unknown"
        def extra_attribute(frame):
            frame["records"][1]["extra"] = True
        def version(frame):
            frame["schema_version"] = "999"
        for mutate in (wrong_role, extra_attribute, version):
            with self.assertRaises(ValueError):
                preview(base, change=mutate)
