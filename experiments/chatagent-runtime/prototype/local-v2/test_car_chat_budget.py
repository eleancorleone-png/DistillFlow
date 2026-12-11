from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from car_local import Store
from car_mock_plugin import MockPlugin, ServerContext
from car_chat_budget import OneChat, packed

C,R,S="claim_synthetic_task","run_fixed_test","submit_verifiable_receipt"
class BudgetTest(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.store=Store(Path(tmp.name)/"car.db","owner")
        self.task=self.store.put("owner")
        self.mock=MockPlugin(self.store,self.task)
        self.owner=ServerContext("owner")
    def wrap(self,**kw):
        return OneChat(self.mock,"1"*64,**kw)
    def claim(self,c):
        return c.dispatch(C,{},context=self.owner)
    def submit_args(self,c):
        a=self.claim(c)
        r=c.dispatch(R,{k:a[k] for k in ("task_id","challenge","task_proof")},context=self.owner)
        return {k:r[k] for k in ("task_id","challenge","result_proof")}
    def approval(self,a):
        return ServerContext("owner",tuple(a[k] for k in ("task_id","challenge","result_proof")))
    def test_one_start(self):
        c=self.wrap()
        a=self.submit_args(c)
        r=c.dispatch(S,a,context=self.approval(a))
        self.assertEqual(r["status"],"mock_receipt_readback_verified")
        p=c.checkpoint(context=self.owner)
        self.assertEqual((p["status"],p["receipt_sha256"],p["tool_calls_admitted"]),("completed",r["receipt_id"],3))
    def test_authority_checked_before_budget(self):
        c=self.wrap()
        self.assertIsNone(c.dispatch(C,{},context=ServerContext("other")))
        self.assertIsNone(c.checkpoint(context=ServerContext("other")))
        self.assertEqual(c.calls,0)
    def test_preflight_reserve_available_for_checkpoint(self):
        c=self.wrap(total_bytes=900)
        with patch.object(self.mock,C) as claim:
            p=self.claim(c)
            self.assertEqual(p["status"],"budget_checkpoint")
            self.assertLessEqual(len(packed(p)),c.reserve)
            claim.assert_not_called()
    def test_incremental_budget_blocks_next_tool(self):
        c=self.wrap(total_bytes=1350)
        a=self.claim(c)
        self.assertEqual(a["status"],"claimed")
        with patch.object(self.mock,R) as tool:
            p=c.dispatch(R,{k:a[k] for k in ("task_id","challenge","task_proof")},context=self.owner)
            self.assertEqual(p["status"],"budget_checkpoint")
            self.assertEqual(p["last_validated_step"],"claimed")
            tool.assert_not_called()
    def test_count_limit_preserves_authority(self):
        c=self.wrap(calls=1)
        a=self.claim(c)
        p=c.dispatch(R,{k:a[k] for k in ("task_id","challenge","task_proof")},context=self.owner)
        self.assertEqual(p["status"],"budget_checkpoint")
        self.assertEqual(p["next_action"],"operator_review_existing_attempt_do_not_restart")
        for k in ("challenge","task_proof","result_proof"):
            self.assertNotIn(k,p)
    def test_early_checkpoint_latches(self):
        c=self.wrap()
        p=c.checkpoint(context=self.owner)
        self.assertEqual(p["status"],"model_checkpoint")
        self.assertIsNone(self.claim(c))
        self.assertEqual(self.store.observe_phase("owner",self.task),"queued")
    def test_oversized_reply_quarantines_no_retry(self):
        c=self.wrap()
        with patch.object(self.mock,C,return_value={"status":"claimed","material":"X"*50000}) as claim:
            p=self.claim(c)
            self.assertEqual(p["status"],"hold_unknown")
            self.assertNotIn("material",p)
            self.assertIsNone(self.claim(c))
            self.assertEqual(claim.call_count,1)
    def test_unknown_after_commit_stays_held(self):
        c=self.wrap()
        a=self.submit_args(c)
        real=getattr(self.mock,S)
        def lost(*args,**kwargs):
            real(*args,**kwargs)
            raise RuntimeError("lost")
        with patch.object(self.mock,S,side_effect=lost) as call:
            p=c.dispatch(S,a,context=self.approval(a))
            self.assertEqual(p["status"],"hold_unknown")
            self.assertIsNone(c.dispatch(S,a,context=self.approval(a)))
            self.assertEqual(call.call_count,1)
        self.assertEqual(self.store.observe_phase("owner",self.task),"done")
    def test_approval_demand_stops(self):
        c=self.wrap()
        a=self.submit_args(c)
        p=c.dispatch(S,a,context=self.owner)
        self.assertEqual(p["status"],"confirmation_required")
        self.assertEqual(self.store.observe_phase("owner",self.task),"ran")
    def test_unbounded_inputs_are_rejected_without_dispatch(self):
        c=self.wrap()
        with patch.object(self.mock,R) as runner:
            p=c.dispatch(R,{"task_id":"a"*32,"challenge":"f"*70000,"task_proof":"a"*64},context=self.owner)
            self.assertIsNone(p)
            runner.assert_not_called()
    def test_mismatched_output_never_escapes(self):
        c=self.wrap()
        with patch.object(self.mock,C,return_value={"status":"claimed","task_id":"a"*32,"challenge":"b"*64,"task_proof":"c"*64}):
            p=self.claim(c)
            self.assertEqual(p["status"],"hold_unknown")
            self.assertEqual(p["task_id"],self.task)
            self.assertNotIn("task_proof",p)
    def test_new_session_does_not_reclaim_existing_attempt(self):
        previous=self.wrap()
        self.assertEqual(self.claim(previous)["status"],"claimed")
        previous.checkpoint(context=self.owner)
        restarted=OneChat(MockPlugin(self.store,self.task),"1"*64)
        p=self.claim(restarted)
        self.assertEqual(p["status"],"refused")
        self.assertEqual(self.store.observe_phase("owner",self.task),"claimed")

    def test_terminal_reserve_only_emits_once(self):
        c=self.wrap()
        self.assertEqual(c.checkpoint(context=self.owner)["status"],"model_checkpoint")
        for _ in range(20):
            self.assertIsNone(c.checkpoint(context=self.owner))
            self.assertIsNone(c.dispatch(C,{},context=self.owner))
