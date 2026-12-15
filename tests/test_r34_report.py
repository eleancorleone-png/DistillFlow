"""Quality eligibility and observed cache economics must stay independent."""
import unittest

from benchmarks.r34_report import evaluate
from distillflow.deepseek import _price

def arm(idx, name, total, count, quality=True):
    usage = {"input": total, "output": 100, "total": total+100,
             "cached_input": count, "uncached_input":total-count}
    return {"sequence":idx,"id":"test","arm":name,"quality_pass":quality,
            "started_utc":"2026-12-15T19:00:00+00:00","finished_utc":"2026-12-15T19:00:02+00:00",
            "receipt":{"status":"COMPLETE","finish":"stop","usage":usage,"priced_cny":{
                "off_peak":format(_price("deepseek-v4-pro",usage)/2_000_000_000,".9f")}}}

PLAN={"public_tasks":[{"id":"test","order":["original","optimized"]}]}

class Report(unittest.TestCase):
    def test_cache_reversal_from_independently_corrected_dogfood(self):
        # The raw DeepSeek proposal reversed arm names and mis-scaled amounts.
        # Long cached: 1900*150 + 100*4500 + 100*13500 = 2,085,000 nCNY.
        # Short cold: 1000*4500 + 100*13500 = 5,850,000 nCNY.
        long = arm(1,"original",2000,1900)
        short = arm(2,"optimized",1000,0)
        result=evaluate(PLAN,[long,short])["pairs"][0]
        self.assertTrue(result["equal_quality_gate"])
        self.assertEqual(result["saved_tokens"]["total"],1000)
        self.assertEqual(result["saved_by_offpeak_tariff_estimate_cny"],"-0.003765000")
        self.assertIsNone(result["verified_bill_savings_cny"])

    def test_no_quality_no_savings(self):
        result=evaluate(PLAN,[arm(1,"original",2000,1900),arm(2,"optimized",1000,0,False)])
        self.assertEqual(result["equal_quality_pairs"],0)
        self.assertIsNone(result["pairs"][0]["saved_tokens"])
        self.assertIsNone(result["pairs"][0]["saved_by_offpeak_tariff_estimate_cny"])

    def test_stop_required_even_if_quality_claimed_true(self):
        truncated=arm(2,"optimized",1000,0)
        truncated["receipt"]["finish"]="length"
        result=evaluate(PLAN,[arm(1,"original",2000,1900),truncated])
        self.assertFalse(result["pairs"][0]["equal_quality_gate"])
        self.assertIsNone(result["pairs"][0]["saved_tokens"])

    def test_keeps_missing_arm_and_rejects_wrong_order(self):
        result=evaluate(PLAN,[arm(1,"original",2000,1900)])
        self.assertEqual(result["declared_cases"],1)
        self.assertIsNone(result["pairs"][0]["optimized_pass"])
        with self.assertRaises(ValueError): evaluate(PLAN,[arm(1,"optimized",1000,0)])

if __name__=="__main__":
    unittest.main()
