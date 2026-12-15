"""Offline economic-routing controls. R34 failed arms are retained."""
from unittest import TestCase

from distillflow.deepseek import _VERSION, _money, _price
from distillflow.economic_routing import assess_pair, choose_context


def row(idx, inp, out, cached):
    usage = dict(input=inp, output=out, total=inp+out, cached_input=cached,
                 uncached_input=inp-cached, reasoning=None, safety=None)
    model = "deepseek-v4-pro"
    n = _price(model, usage)
    return dict(attempt_id="r33-"+idx*32, status="COMPLETE", generate_requests=1,
                semantics="deepseek.chat.completions/v1", tariff=_VERSION, model=model,
                max_tokens=1024, usage=usage, project_sha256="1"*64, task_sha256="2"*64,
                manifest_sha256="3"*64, settings_sha256="4"*64, prompt_sha256=idx*64,
                selection_sha256=idx*64, request_sha256=idx*64, provider_id_sha256=idx*64,
                result_sha256=idx*64, response_sha256=idx*64, finish="stop",
                priced_cny=dict(peak=_money(n), off_peak=_money(n//2), actual=None))


class Routing(TestCase):
    def test_r34_recovery_cache_reversal(self):
        result = assess_pair(row("a",2524,49,2304),row("b",1506,49,384),quality=(True,True))
        self.assertTrue(result["quality_gate"])
        self.assertEqual(result["observed"]["token_delta"]["total"],1018)
        self.assertEqual(result["observed"]["tariff_delta_cny"]["off_peak"],"-0.003771000")
        self.assertEqual(result["cache_scenarios"]["all_miss_delta_cny"]["off_peak"],"0.004581000")
        self.assertEqual(result["reason"],"NO_OBSERVED_TARIFF_GAIN")
        self.assertEqual(choose_context("orig","opt",result),"orig")
        self.assertIsNone(result["billing_actual_cny"])
        self.assertIsNone(result["net_benefit_cny"])

    def test_r34_unqualified_fourth_pair_retained(self):
        r = assess_pair(row("a",2527,49,2304),row("b",1243,49,0),quality=(True,False))
        self.assertFalse(r["quality_gate"])
        self.assertEqual(r["observed"]["quality"],[True,False])
        self.assertEqual(r["observed"]["token_delta"]["total"],1284)
        self.assertEqual(r["reason"],"QUALITY_OR_FINISH")
        self.assertEqual(r["route"],"original")

    def test_sensitive_pricing_and_no_future_cache_promise(self):
        r = assess_pair(row("a",2490,50,0),row("b",569,50,0),quality=(True,True))
        self.assertEqual(r["reason"],"CACHE_SENSITIVE")
        self.assertEqual(r["route"],"original")
        self.assertEqual(r["future_cache"],"UNKNOWN")

    def test_strictly_robust_conditional_route(self):
        a,b = row("a",12000,70,0),row("b",100,50,0)
        overhead = {"wall_ns":12,"process_cpu_ns":1}
        r = assess_pair(a,b,quality=(True,True),overhead=overhead)
        self.assertEqual(r["route"],"optimized")
        self.assertEqual(r["overhead"],overhead)
        self.assertFalse(r["authorized_dispatch"])
        self.assertEqual(choose_context("orig","opt",r),"opt")
        self.assertEqual(r["cache_scenarios"]["worst_delta_cny"]["off_peak"],"0.001620000")

    def test_mismatch_unknown_invalid_or_duplicate_cannot_promote(self):
        a,b = row("a",12000,70,0),row("b",100,50,0)
        for override in [dict(status="UNKNOWN"),dict(status="APPROVED"),
                         dict(generate_requests=True),dict(project_sha256="e"*64),
                         dict(task_sha256="d"*64),dict(manifest_sha256="f"*64),
                         dict(model="not-a-model"),dict(tariff="stale"),
                         dict(settings_sha256="0"*64),dict(attempt_id=a["attempt_id"]),
                         dict(provider_id_sha256=a["provider_id_sha256"]),
                         dict(priced_cny={}),dict(usage=None),dict(usage={**b["usage"],"cached_input":False}),
                         dict(usage={**b["usage"],"total":0}),dict(usage={**b["usage"],"uncached_input":0}),
                         dict(usage={**b["usage"],"reasoning":1000})]:
            with self.subTest(override=override):
                r=assess_pair(a,{**b,**override},quality=(True,True))
                self.assertFalse(r["comparable"])
                self.assertFalse(r["authorized_dispatch"])
                self.assertEqual(choose_context("orig","opt",r),"orig")
        self.assertEqual(choose_context("orig","opt",None),"orig")
        self.assertEqual(choose_context("orig","opt",{"route":"optimized"}),"orig")

    def test_quality_counter_and_finish_boundaries(self):
        a,b = row("a",12000,70,0),row("b",100,50,0)
        for q in [(None,True),(True,None),(True,1),(False,True)]:
            self.assertFalse(assess_pair(a,b,quality=q)["quality_gate"])
        for reason in ("length","content_filter",None):
            self.assertFalse(assess_pair(a,{**b,"finish":reason},quality=(True,True))["quality_gate"])
        self.assertEqual(assess_pair(a,{**b,"selection_sha256":a["selection_sha256"]},
                                     quality=(True,True))["reason"],"UNCHANGED_CONTEXT")
        self.assertEqual(assess_pair(a,b,quality=(True,True),overhead={"wall_ns":0})["route"],"original")
        self.assertEqual(assess_pair(a,row("b",12000,71,0),quality=(True,True))["reason"],"NO_TOTAL_REDUCTION")
