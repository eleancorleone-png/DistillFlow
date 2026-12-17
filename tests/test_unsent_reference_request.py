"""Exercise W06 validation after approved fixed reference acquisition."""
from base64 import b64decode
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from distillflow import workspace_research as product
from distillflow.intent import Source, render_intent


class UnsentReferenceRequest(unittest.TestCase):
    def test_two_native_requests_and_separate_material(self):
        for case, line in (("no-backups", 67), ("no-save", 68), ("no-backups-variant", 67)):
            with self.subTest(case=case), TemporaryDirectory() as d:
                rows = []
                result = product._machine_prepare(case, Path(d), recheck=lambda _: True,
                    emit=rows.append, read=lambda _: rows[0]["confirm"].encode(), unsent=True)
                self.assertIsNone(result)
                self.assertEqual(len(rows), 2)
                prompt, packet = rows
                self.assertEqual(prompt["purpose"], "READ_REFERENCE_AND_COMPILE_UNSENT")
                self.assertEqual(packet["status"], "UNSENT")
                self.assertFalse(packet["dispatch"])
                native = b64decode(packet["instruction_request"]["original_b64"])
                source = Source.capture(product._TASK, prompt["task_original"].encode())
                self.assertEqual(render_intent(source, representation="json",
                                 proposed_json=native).mode, "json")
                self.assertNotIn("history_reference", json.loads(native))
                self.assertEqual(packet["reference_only"]["role"], "reference_only")
                self.assertEqual(packet["reference_only"]["source"]["line"], line)

    def test_native_validation_failure_does_not_erase_read(self):
        with TemporaryDirectory() as d:
            rows = []
            def refuse(*args, **kwargs):
                return render_intent(*args, **dict(kwargs, limit=1))
            with patch.object(product, "render_intent", side_effect=refuse):
                result = product._machine_prepare("no-backups", Path(d), recheck=lambda _: True,
                    emit=rows.append, read=lambda _: rows[0]["confirm"].encode(), unsent=True)
            self.assertEqual(len(rows), 1)
            self.assertEqual(result["status"], "HOLD")
            self.assertEqual(result["read_observation"], "RECORDED")
