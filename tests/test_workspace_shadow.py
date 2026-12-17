import unittest
from distillflow.workspace_shadow import compare


class ShadowTests(unittest.TestCase):
    def test_observation_changes_only_shadow(self):
        r = {"status":"VERIFIED","result":{"results":[{"passed":True,"observed":2}]}}
        stable, shadow = compare(r, 4)
        self.assertEqual(stable, compare(r, 4, ignore=True)[0])
        self.assertEqual(shadow["status"], "SHADOW_DIFFERENCE")
        self.assertEqual(shadow["observation"]["observed"], 2)
        self.assertFalse(shadow["applied"])
        self.assertEqual(compare(r, 6)[1]["status"], "NOT_APPLICABLE")

    def test_failed_and_unsupported(self):
        for args in (({"status":"HOLD"},4), ({}, True), ({}, 5)):
            with self.assertRaises(ValueError):
                compare(*args)
