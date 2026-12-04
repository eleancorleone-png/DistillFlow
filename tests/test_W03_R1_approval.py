from dataclasses import replace
from unittest import TestCase, mock
from distillflow.state import FixtureAuthority, Session, StateError, digest
from distillflow.control import Operation
from distillflow.execution import SyntheticBroker

class ApprovalAttribution(TestCase):
    def setUp(self):
        self.a=FixtureAuthority(); self.s=Session('owner','p'); self.b=SyntheticBroker(self.a); self.p=self.b.policy
        self.a.set_grant(self.s,read=True,write=True); self.p.set_task(self.s,'t',1)
        self.op=Operation(self.s,'t',1,'write','docs/a',0,'synthetic_exportable',payload=b'abc',expected_digest=digest(b''))
    def issue(self,op,scope='private-scope-A'):
        t=self.p.approve(op,owner_scope_ref=scope); return t,self.a.fixture_audit()[-1]['sequence']
    def denied(self,op,t,status,ref=None):
        before=(dict(self.b._files),self.b.fixture_effects(),dict(self.p._tickets))
        with self.assertRaises(StateError): self.b.perform(op,t)
        self.assertEqual(before,(dict(self.b._files),self.b.fixture_effects(),dict(self.p._tickets)))
        row=self.a.fixture_audit()[-1]; self.assertEqual(row['outcome'],'denied'); self.assertEqual(row['ticket_status'],status); self.assertEqual(row.get('approval_ref'),ref)
    def test_second_then_cas_and_replay(self):
        t1,r1=self.issue(self.op); t2,r2=self.issue(self.op,'private-scope-B'); self.assertNotEqual(r1,r2)
        result=self.b.perform(self.op,t2)['receipt']; self.assertEqual(result['approval_ref'],r2); self.assertEqual(self.b.fixture_effects()[-1]['approval_ref'],r2)
        self.denied(self.op,t2,'unknown_or_consumed'); self.denied(self.op,t1,'recognized',r1)
        self.assertNotIn('private-scope',str(self.a.fixture_audit())); self.assertNotIn(repr(t2),str(self.a.fixture_audit()))
    def test_first_and_mismatch_preserves_both(self):
        t1,r1=self.issue(self.op); t2,r2=self.issue(self.op,'private-scope-B')
        self.denied(replace(self.op,payload=b'bad'),t1,'recognized',r1); self.denied(self.op,[],'unknown_or_consumed')
        self.assertEqual(self.b.perform(self.op,t1)['receipt']['approval_ref'],r1); self.denied(self.op,t2,'recognized',r2)
    def test_expiry_stale_stop_and_revocation(self):
        t,r=self.issue(self.op)
        with mock.patch('distillflow.control.monotonic',return_value=10**20): self.denied(self.op,t,'recognized',r)
        self.p.set_task(self.s,'t',2); self.denied(self.op,t,'recognized',r)
        op=replace(self.op,task_revision=2); t,r=self.issue(op); self.a.set_grant(self.s,read=True); self.denied(op,t,'recognized',r)
        self.a.set_grant(self.s,read=True,write=True); t,r=self.issue(op); self.p.stop(self.s,'t'); self.denied(op,t,'recognized',r)
    def test_distinct_read_approvals_each_once(self):
        t,r=self.issue(self.op); self.b.perform(self.op,t)
        op=replace(self.op,action='read',expected_revision=1,expected_digest=digest(b'abc'),payload=b'')
        t1,r1=self.issue(op); t2,r2=self.issue(op)
        for t,r in [(t2,r2),(t1,r1)]:
            self.assertEqual(self.b.perform(op,t)['receipt']['approval_ref'],r); self.denied(op,t,'unknown_or_consumed')
