from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from car_local import Store
from car_mock_plugin import MockPlugin, ServerContext
from car_tool_guide import GuidedChat, WRITE

C,R,S="claim_synthetic_task","run_fixed_test",WRITE

class GuideTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.core=Store(Path(temp.name)/"car.db","owner")
        self.task=self.core.put("owner")
        self.mock=MockPlugin(self.core,self.task)
        self.a=GuidedChat(self.mock,"a"*64)
        self.ctx=ServerContext("owner")
    def guide(self):
        return self.a.guide(context=self.ctx)
    def do(self,name,args,ctx=None):
        return self.a.dispatch(name,args,context=ctx or self.ctx)
    def test_real_order_and_explicit_write(self):
        guide=self.guide()
        self.assertEqual(guide["tool"],C)
        self.assertTrue(guide["state_mutating"])
        self.assertIsNone(self.guide())
        c=self.do(C,{})
        step=self.guide()
        self.assertEqual(step["tool"],R)
        self.assertIsNone(self.do(C,{}))
        r=self.do(R,{k:c[k] for k in step["fields"]})
        step=self.guide()
        self.assertTrue(step["receipt_write"])
        args={k:r[k] for k in step["fields"]}
        cap=ServerContext("owner",tuple(args[k] for k in step["fields"]))
        self.assertEqual(self.do(S,args,cap)["status"],"mock_receipt_readback_verified")
        self.assertIsNone(self.guide())
        self.assertIsNone(self.do(S,args,cap))
    def test_wrong_order_and_untrusted_args_block_before_dispatch(self):
        self.assertIsNone(self.do(S,{}))
        self.assertEqual(self.core.observe_phase("owner",self.task),"queued")
        c=self.do(C,{})
        with patch.object(self.mock,R) as runner:
            self.assertIsNone(self.do(R,dict(task_id=c["task_id"],challenge="1"*64,task_proof=c["task_proof"])))
            self.assertIsNone(self.do(R,dict(task_id=c["task_id"],challenge=c["challenge"],task_proof=c["task_proof"],approval=True)))
            runner.assert_not_called()
    def test_guide_not_for_unauthorized_caller(self):
        self.assertIsNone(self.a.guide(context=ServerContext("other")))
        self.assertEqual(self.a.used,0)
    def test_guide_byte_budget_stops_once(self):
        self.a=GuidedChat(self.mock,"a"*64,total_bytes=800)
        p=self.guide()
        self.assertEqual(p["status"],"budget_checkpoint")
        self.assertIsNone(self.guide())
        self.assertIsNone(self.do(C,{}))
        self.assertEqual(self.core.observe_phase("owner",self.task),"queued")
    def test_duplicate_guide_does_not_consume_by_repetition(self):
        self.guide()
        before=self.a.used
        for _ in range(30):
            self.assertIsNone(self.guide())
        self.assertEqual(self.a.used,before)
    def test_missing_confirmation_stops_route(self):
        c=self.do(C,{})
        r=self.do(R,{k:c[k] for k in ("task_id","challenge","task_proof")})
        a={k:r[k] for k in ("task_id","challenge","result_proof")}
        self.assertEqual(self.do(S,a)["status"],"confirmation_required")
        self.assertIsNone(self.guide())
        self.assertEqual(self.core.observe_phase("owner",self.task),"ran")
