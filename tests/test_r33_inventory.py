"""Bounded policy fix; oracle checks are not evaluations of a real model."""
from hashlib import sha256
import os
import unittest

from benchmarks.r33 import benchmark_case, grade, prepare
from distillflow import LocalContextError
from pathlib import Path


class InventoryBenchmarkTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Native FILE custody requires Windows")
    def test_arms_match_reviewed_requests_without_dispatch(self):
        pair = prepare()
        self.assertEqual(pair["dispatch"], "NOT_RUN")
        self.assertTrue(all(pair[x] is None for x in ("provider_usage", "bill", "answer_quality")))
        self.assertEqual(pair["physical_io"], "UNKNOWN")
        self.assertEqual(pair["fixture_sha256"],
                         "6013c9c3c69823d7ef14ec96176427f239cf8d1c81432d5d5b6e7078e6698f71")
        for name, size, digest in (
            ("original", 1349, "295bc5466178c3c27f06de9b240b42b54dcc7466e5cda635dacd7267552d579d"),
            ("optimized", 776, "ed22ebaa5a5b891ef4958bfc8306c8c2ef3e8475faea97a051b91e5aaf057025"),
        ):
            arm = pair["arms"][name]
            raw = arm["prompt"].encode("utf-8")
            self.assertEqual(arm["prompt_bytes"], size)
            self.assertEqual(len(raw), size)
            self.assertEqual(arm["prompt_sha256"], digest)
            self.assertEqual(sha256(raw).hexdigest(), digest)
            self.assertEqual(sha256(raw.split(b"\n\n", 1)[0]).hexdigest(), pair["task_sha256"])
        self.assertEqual(set(pair["arms"]["optimized"]["source_sha256"]),
                         {"orders.py", "inventory.py"})

    @unittest.skipUnless(os.name == "nt", "Native FILE custody requires Windows")
    def test_live_selections_bind_same_catalog_until_exit(self):
        with benchmark_case(scratch=Path.cwd()) as (view, pin, pair):
            self.assertEqual(pin.project_id, "inventory")
            self.assertTrue(Path(pin.database).is_file())
            for arm in pair["arms"].values():
                self.assertTrue(arm["prompt"].startswith(pair["task"] + "\n\n"))
                self.assertEqual(len(arm["selection"]), len(arm["source_sha256"]))
                for label, offset, length in arm["selection"]:
                    item = view.read(label, offset=offset, length=length)
                    self.assertEqual(item["manifest_sha256"], pair["manifest_sha256"])
                    self.assertEqual(item["sha256"], arm["source_sha256"][label])
        with self.assertRaisesRegex(LocalContextError, "CONTEXT_CLOSED"):
            view.find()

    def test_quality_oracle_rejects_ambiguous_or_wrong_answers(self):
        right = '{"operator":">=","results":[true,false,false,false,true]}'
        self.assertTrue(grade(right))
        for wrong in (right.replace(">=", ">"), right.replace("true", "1"),
                      right.replace("false", "true"), right.replace(">=", "eval()"),
                      '{"operator":"<",' + right[1:], right[:-1] + ',"extra":1}',
                      right + "\n" + right, "[]", None, ""):
            self.assertFalse(grade(wrong))
