import copy
import unittest
from benchmarks.r35_report import validate_projection
from benchmarks.r34_live import digest
from distillflow._ollama import wire


class Projection(unittest.TestCase):
    def setUp(self):
        self.settings={"model":"deepseek-flash","max_tokens":128,"stream":False,"thinking":True,"json_output":True}
        self.req=wire({"model":"deepseek-flash","max_tokens":128,"stream":False,
            "thinking":{"type":"enabled"},"response_format":{"type":"json_object"},
            "messages":[{"role":"user","content":"fixed"}]})
        self.arm={"prompt_sha256":digest(b"fixed"),"task_sha256":digest(b"task")}
        self.resp={"model":"deepseek-flash","finish_reason":"stop","content":"{}","raw_sha256":digest(b"raw"),
                  "usage":{"prompt_tokens":10,"completion_tokens":7,"total_tokens":17,
                           "prompt_cache_hit_tokens":4,"prompt_cache_miss_tokens":6,
                           "completion_tokens_details":{"reasoning_tokens":2}}}
        self.row={"wire_sha256":digest(self.req),"read_only_reconciled":True,"receipt":{
            **self.arm,"request_sha256":digest(self.req),"response_sha256":digest(b"{}"),
            "result_sha256":digest(b"raw"),"model":"deepseek-flash","finish":"stop","status":"COMPLETE",
            "usage":{"input":10,"output":7,"total":17,"cached_input":4,"uncached_input":6,
                     "reasoning":2,"safety":None}}}

    def test_projection_validates_usage(self):
        validate_projection(self.req,self.resp,self.row,self.arm,self.settings)
        for key,value in (("completion_tokens",8),("total_tokens",18),("prompt_cache_hit_tokens",5)):
            bad=copy.deepcopy(self.resp); bad["usage"][key]=value
            with self.assertRaises(ValueError):
                validate_projection(self.req,bad,self.row,self.arm,self.settings)

    def test_mismatch_model_finish_or_plan_not_reclassifiable(self):
        for key,value in (("model","deepseek-v4-pro"),("finish_reason","length")):
            bad=copy.deepcopy(self.resp); bad[key]=value
            with self.assertRaises(ValueError):
                validate_projection(self.req,bad,self.row,self.arm,self.settings)
        with self.assertRaises(ValueError):
            validate_projection(self.req,self.resp,self.row,{**self.arm,"prompt_sha256":"bad"},self.settings)
