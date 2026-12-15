import unittest
from unittest.mock import Mock, patch
from distillflow import python_workflow as workflow

ORIGINAL=(("app.py",0,33),("usage.py",0,28))
REDUCED=(("app.py",0,33),)
FACTS={"task_sha256":"task","manifest_sha256":"manifest","prompt_sha256":"prompt","selection_sha256":"selection"}


class Workflow(unittest.TestCase):
    def setUp(self):
        self.view=Mock()
        self.p=self.enterContext(patch.object(workflow,"select_python_context",
            return_value={"original":ORIGINAL,"optimized":REDUCED,"fallback_reason":None}))
        self.prep=self.enterContext(patch.object(workflow,"_prepare", return_value=(b"ignored",FACTS)))
        self.econ=self.enterContext(patch.object(workflow,"assess_pair",return_value={"route":"optimized",
            "reason":"ROBUST_AT_FIXED_COUNTS","quality_gate":True,"comparable":True}))
        self.feedback={"original":dict(FACTS,settings_sha256="settings"),
                       "optimized":dict(FACTS,settings_sha256="settings"),
                       "settings_sha256":"settings","quality":(True,True)}

    def call(self, **kwargs):
        return workflow.advise_python_context(self.view,allowed=("app.py","usage.py"),
                     roots=(("app.py","cmp"),),task="compare",required=("usage.py",),**kwargs)

    def test_without_evidence_keeps_conservative_and_explicit_constraints(self):
        result=self.call()
        self.assertEqual(result["selection"],ORIGINAL)
        self.assertEqual(result["candidate"],REDUCED)
        self.assertFalse(result["authorized_dispatch"])
        self.assertEqual(self.p.call_args.kwargs["required"],("usage.py",))
        self.econ.assert_not_called()

    def test_mismatch_considered_before_optimization(self):
        for key in ("manifest_sha256","task_sha256","prompt_sha256","selection_sha256","settings_sha256"):
            with self.subTest(key=key):
                f=dict(self.feedback,optimized={**self.feedback["optimized"],key:"wrong"})
                self.assertEqual(self.call(feedback=f)["reason"],"EVIDENCE_SCOPE_MISMATCH")
        self.econ.assert_not_called()

    def test_exact_feedback_can_recommend_but_not_authorize(self):
        ok=self.call(feedback=self.feedback)
        self.assertEqual(ok["selection"],REDUCED)
        self.assertFalse(ok["authorized_dispatch"])
