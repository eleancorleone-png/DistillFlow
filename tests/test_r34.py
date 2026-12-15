"""Verify the R34 oracles against actual R33 code, without model or network."""
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks.r34 import CASES, DEPS, EXCERPTS, PLAN, benchmark_case, grade
from distillflow import FeeEvidence, InferenceError, LocalInference, UsdRate
from distillflow import _ollama
from distillflow._inference_cost import account, compare_arms
from distillflow.context_selection import select_context
from distillflow.local_inference import _prepare


def _report(**kw):
    return dict(model="script:1b", response="ok", done=True, done_reason="stop",
                prompt_eval_count=13, eval_count=4) | kw


def _usage(**kw):
    with patch.object(_ollama, "_http", return_value=(_report(**kw), "b"*64)):
        return _ollama.generate({"port": 1, "model": "script:1b"}, 1, b"")[1]["usage"]


class Oracles(unittest.TestCase):
    def test_parser(self):
        reports = []
        cache = "prompt_eval_cached_count"
        for args in ({cache: 9}, {}, {cache: 14}, {cache: True}, {cache: -1},
                     {cache: 9, "other_count": 1}):
            try:
                usage = _usage(**args)
                reports.append([usage[k] for k in ("input", "output", "total",
                                                   "cached_input", "reasoning")])
            except InferenceError:
                reports.append(None)
        self.assertTrue(grade("parser", json.dumps(dict(cases=reports))))
        self.assertFalse(grade("parser", '{"cases": [], "cases":' + json.dumps(reports) + '}'))
        reports[0][3] = True
        self.assertFalse(grade("parser", json.dumps(dict(cases=reports))))

    def test_charges(self):
        usage = _usage(prompt_eval_count=200, prompt_eval_cached_count=120, eval_count=20)
        row = dict(model="script:1b", usage=usage, synthetic=False, estimate=None,
                   artifact_sha256="a"*64, project_sha256="b"*64, attempt_id="a",
                   request_sha256="c"*64, result_sha256="d"*64)
        fee = FeeEvidence("b"*64, "a", "c"*64, "d"*64, "f"*64, "provider_statement",
                          "USD", Decimal("0.000070"))
        rate = UsdRate("sample", "script:1b", "a"*64, Decimal(2), Decimal(5))
        observation = account(row, rate, fee)
        with self.assertRaises(InferenceError) as err:
            account(row, rate, replace(fee, project_sha256="f"*64))
        result = dict(total=usage["total"], mismatch=str(err.exception),
                      billing_verified=observation["billing_verified"],
                      computed_micro=int(observation["computed"]["amount"] * 10**6),
                      supplied_micro=int(observation["actual_fee"]["amount"] * 10**6))
        self.assertTrue(grade("charges", json.dumps(result)))
        result["billing_verified"] = 0
        self.assertFalse(grade("charges", json.dumps(result)))

    def test_quality(self):
        cases = []
        for i in range(4):
            row = dict(model="script:1b", status="COMPLETE", finish="stop", estimate=None,
                       synthetic=i == 2, project_sha256="b"*64, task_sha256="a"*64,
                       manifest_sha256="c"*64, settings_sha256="d"*64,
                       artifact_sha256="e"*64, port=1, semantics="script")
            a = row | dict(attempt_id="a", usage=_usage(prompt_eval_count=80, eval_count=20))
            b = row | dict(attempt_id="b", usage=_usage(prompt_eval_count=50, eval_count=35),
                           finish="length" if i == 1 else "stop")
            result = compare_arms(a, b, "check", (True, i != 3), None, (None, None))
            cases.append([result["token_delta"]["total"], result["quality_passed"],
                          result["token_reduction_observed"], result["benefit_claim"]])
        self.assertTrue(grade("quality", json.dumps(dict(cases=cases))))
        cases[0][-1] = True
        self.assertFalse(grade("quality", json.dumps(dict(cases=cases))))

    @unittest.skipUnless(os.name == "nt", "Windows FILE")
    def test_recovery(self):
        with TemporaryDirectory(dir=Path.cwd()) as tmp, benchmark_case("recovery") as (v, pin, p):
            sdk = LocalInference.initialize(Path(tmp) / "test.sqlite3", installation=pin)
            cases = []
            tag = dict(name="script:1b", digest="a"*64, details={"format": "gguf"})
            for i in range(3):
                approval = sdk.approve_new(v, task=p["task"], model=tag["name"], port=1,
                                           artifact_sha256=tag["digest"], fixture=True,
                                           selection=p["arms"]["optimized"]["selection"])
                show = dict(model_info={"foo": 1}, details=tag["details"],
                            capabilities="completion" if i == 0 else ["completion"])
                answer = (_report(prompt_eval_cached_count=99, prompt_eval_count=1)
                          if i == 1 else _report(done_reason="length"))
                with patch.object(_ollama, "_http", side_effect=[
                        ({"models": [tag]}, ""), (show, ""), (answer, "e"*64)]) as stub:
                    receipt = sdk.generate(approval)["receipt"]
                    cases.append([receipt[k] for k in ("status", "generate_requests", "finish")])
                    with self.assertRaises(InferenceError):
                        sdk.generate(approval)
                    self.assertEqual(stub.call_count, 2 if i == 0 else 3)
            self.assertTrue(grade("recovery", json.dumps(dict(cases=cases, can_resend=False))))

    @unittest.skipUnless(os.name == "nt", "Windows FILE")
    def test_selection_and_scope(self):
        for case in CASES:
            with benchmark_case(case) as (view, _, pair):
                self.assertIsNone(pair["fallback_reason"])
                for arm in pair["arms"].values():
                    _, facts = _prepare(view, pair["task"], arm["selection"], {})
                    self.assertEqual(facts["prompt_sha256"], arm["prompt_sha256"])
                self.assertLess(pair["arms"]["optimized"]["prompt_bytes"],
                                pair["arms"]["original"]["prompt_bytes"])
                opts = dict(allowed=tuple(EXCERPTS), roots=PLAN[case][0])
                missing = select_context(view, dependencies={}, **opts)
                self.assertEqual(missing["optimized"], missing["original"])
                with self.assertRaises(ValueError):
                    select_context(view, dependencies=DEPS | {"meter.py": ("unknown.py",)}, **opts)
