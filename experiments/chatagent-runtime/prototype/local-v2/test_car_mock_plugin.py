from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from car_local import Store, verify_readback
from car_mock_plugin import MockPlugin, ServerContext

class MockTest(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.clock=100
        self.core=Store(Path(temp.name)/"car.db","owner",lambda:self.clock)
        self.task=self.core.put("owner")
        self.a=MockPlugin(self.core,self.task)
        self.ctx=ServerContext("owner")
    def claim(self):
        return self.a.claim_synthetic_task({},context=self.ctx)
    def run_args(self, claim=None):
        c=claim or self.claim()
        return {k:c[k] for k in ("task_id","challenge","task_proof")}
    def submit_args(self, claim=None):
        r=self.a.run_fixed_test(self.run_args(claim),context=self.ctx)
        self.assertEqual(r["test_result"],10)
        self.assertNotIn(self.a._proof, str(r))
        return {k:r[k] for k in ("task_id","challenge","result_proof")}
    def submit(self,x):
        grant=tuple(x[k] for k in ("task_id","challenge","result_proof"))
        return self.a.submit_verifiable_receipt(x,context=ServerContext("owner",grant))
    def count(self):
        with self.core.tx() as db:
            return db.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]
    def test_schema_and_identity(self):
        for ctx in (None,ServerContext("other")):
            self.assertEqual(self.a.claim_synthetic_task({},context=ctx)["status"],"not_authorized")
        self.assertEqual(self.a.claim_synthetic_task({"caller":"owner"},context=self.ctx)["status"],"invalid_arguments")
        c=self.claim()
        self.assertNotIn(self.a._lease,str(c))
    def test_pinned_action_and_proof(self):
        x=self.run_args()
        for kw,code in [({"action":"arbitrary"},"invalid_arguments"),({"challenge":"0"*64},"refused"),({"task_id":"0"*32},"refused")]:
            self.assertEqual(self.a.run_fixed_test(dict(x,**kw),context=self.ctx)["status"],code)
        self.assertEqual(self.a.run_fixed_test(x,context=self.ctx)["status"],"tested")
        self.assertEqual(self.a.run_fixed_test(x,context=self.ctx)["status"],"refused")
    def test_approval_and_readback(self):
        x=self.submit_args()
        self.assertEqual(self.a.submit_verifiable_receipt(x,context=self.ctx)["status"],"confirmation_required")
        self.assertEqual(self.count(),0)
        r=self.submit(x)
        self.assertEqual(r["status"],"mock_receipt_readback_verified")
        self.assertEqual(verify_readback(self.core.path,self.task,r["receipt_id"])["result"],10)
        self.assertEqual(self.submit(x),r)
        self.assertEqual(self.count(),1)
    def test_lost_ack(self):
        x=self.submit_args()
        real=self.core.submit
        def lost(*args):
            real(*args)
            raise sqlite3.OperationalError("lost acknowledgement")
        with patch.object(self.core,"submit",side_effect=lost) as call:
            self.assertEqual(self.submit(x)["status"],"unknown_outcome")
            self.assertEqual(self.submit(x)["status"],"unknown_outcome")
            self.assertEqual(call.call_count,1)
        self.assertEqual(self.count(),1)
    def test_failed_readback(self):
        x=self.submit_args()
        with patch("car_mock_plugin.verify_readback",side_effect=RuntimeError):
            self.assertEqual(self.submit(x)["status"],"unknown_outcome")
        self.assertEqual(self.submit(x)["status"],"unknown_outcome")
        self.assertEqual(self.count(),1)
    def test_concurrent_claims_submits(self):
        with ThreadPoolExecutor(max_workers=8) as pool:
            c,=[x for x in pool.map(lambda _:self.claim(),range(8)) if x["status"]=="claimed"]
            arg=self.submit_args(c)
            replies=list(pool.map(lambda _:self.submit(arg),range(8)))
        self.assertEqual(replies[0]["status"],"mock_receipt_readback_verified")
        self.assertTrue(all(r==replies[0] for r in replies))
        self.assertEqual(self.count(),1)
    def test_expired_lease(self):
        x=self.submit_args()
        self.clock+=60
        self.assertEqual(self.submit(x)["status"],"refused")
        self.assertEqual(self.count(),0)
