from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock
from distillflow.state import FixtureAuthority, Session, State, StateError, digest, canonical
from distillflow.control import Operation
from distillflow.execution import SyntheticBroker
from distillflow.contracts import Command
from distillflow.recovery import restore_backup, import_project, takeover

class StateBoundary(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.a=FixtureAuthority(); self.s=Session('owner','p')
        self.grant(); self.db=State(self.root/'live',self.a,create=True)
        self.addCleanup(lambda: None if self.db._closed else self.db.close())
    def grant(self): self.a.set_grant(self.s,read=True,write=True,export=True,backup=True)
    def snapshot(self):
        return (tuple(self.db._db.iterdump()),self.a._high_water,self.db._water())
    def intercept(self, action):
        orig=self.db._transaction
        @contextmanager
        def wrapped(*args,**kwargs):
            action()
            with orig(*args,**kwargs): yield
        return mock.patch.object(self.db,'_transaction',wrapped)
    def test_pre01_revoke_before_transaction(self):
        before=self.snapshot()
        with self.intercept(lambda:self.a.set_grant(self.s,read=True)):
            with self.assertRaisesRegex(StateError,'denied'): self.db.create_project(self.s)
        self.assertEqual(before,self.snapshot()); self.assertFalse(self.db._db.in_transaction)
        self.assertEqual(self.a.fixture_audit()[-1]['outcome'],'denied')
        self.grant(); self.db.create_project(self.s); self.assertEqual(self.db.revision(self.s),0)
    def test_create_revoked_during_insert_rolls_back(self):
        before=self.snapshot()
        def trace(sql):
            if sql.startswith('INSERT INTO project'):
                self.a.set_grant(self.s,read=True)
        self.db._db.set_trace_callback(trace)
        try:
            with self.assertRaisesRegex(StateError,'denied'): self.db.create_project(self.s)
        finally: self.db._db.set_trace_callback(None)
        self.assertEqual(before,self.snapshot())

    def test_regrant_before_transaction_stale_epoch(self):
        before=self.snapshot()
        def revoke_regrant(): self.a.set_grant(self.s); self.grant()
        with self.intercept(revoke_regrant):
            with self.assertRaisesRegex(StateError,'denied'): self.db.create_project(self.s)
        self.assertEqual(before,self.snapshot())
    def test_all_submit_paths_revocation_at_commit(self):
        self.db.create_project(self.s)
        cases=[('put_artifact',dict(id='a',bytes_hex='ff',content_type='x',source='fixture',retention_class='synthetic_exportable')),
               ('put_record',dict(category='history',id='r',body={'a':1})),
               ('append_observation',dict(ledger='cost',correlation_id='z',event='synthetic_observation',body={}))]
        for i,(kind,payload) in enumerate(cases):
            for regrant in (False,True):
                self.grant(); before=self.snapshot()
                cmd=Command('1',f'cmd{i}',self.s.principal_id,self.s.project_id,'0',kind,payload)
                def fault(_):
                    self.a.set_grant(self.s,read=True)
                    if regrant: self.grant()
                with self.subTest(kind=kind,regrant=regrant):
                    with self.assertRaisesRegex(StateError,'denied'): self.db.submit(self.s,cmd,fault=fault)
                    self.assertEqual(before,self.snapshot())
    def test_replay_denied_before_transaction(self):
        self.db.create_project(self.s)
        cmd=Command('1','r','owner','p','0','put_record',dict(category='history',id='r',body=1))
        self.db.submit(self.s,cmd); before=self.snapshot()
        with self.intercept(lambda:self.a.set_grant(self.s,read=True)):
            with self.assertRaises(StateError): self.db.submit(self.s,cmd)
        self.assertEqual(before,self.snapshot())
    def test_materialization_revocation_regrant(self):
        self.db.create_project(self.s); b=self.db.backup_project(self.s); e=self.db.export_project(self.s)
        q=Session('owner','q'); self.a.set_grant(q,read=True,write=True)
        before=self.snapshot()
        def fault(_): self.a.set_grant(self.s); self.grant()
        for fn,pkg,s in ((restore_backup,b,self.s),(import_project,e,q)):
            with self.assertRaises(StateError): fn(pkg,self.a,s,self.root/'target',expected_digest=digest(canonical(pkg)),fault=fault)
            self.assertFalse((self.root/'target').exists()); self.assertFalse(list(self.root.glob('.w02-*')))
            self.assertEqual(before,self.snapshot())
    def test_takeover_revocation_denies_no_generation_change(self):
        self.db.create_project(self.s); b=self.db.backup_project(self.s); target=self.root/'target'
        restore_backup(b,self.a,self.s,target,expected_digest=digest(canonical(b)))
        self.a.fence(); self.db.close(); token,_=self.a.authorize_takeover(target,self.s,snapshot_ref=digest(canonical(b)),owner_scope_ref='fixture')
        before=target.read_bytes(); self.a.set_grant(self.s,read=True,backup=True)
        with self.assertRaises(StateError): takeover(target,self.a,self.s,token=token)
        self.assertEqual(before,target.read_bytes()); self.assertIsNone(self.a._active)

class BrokerBoundary(TestCase):
    def setUp(self):
        self.a=FixtureAuthority(); self.s=Session('owner','p'); self.b=SyntheticBroker(self.a); self.p=self.b.policy
        self.grant(); self.p.set_task(self.s,'t',1)
    def grant(self): self.a.set_grant(self.s,read=True,write=True,execute=True,egress=True,export=True)
    def op(self,action='write',**kw):
        data=dict(session=self.s,task='t',task_revision=1,action=action,resource='docs/a',expected_revision=0,classification='synthetic_exportable',payload=b'abc' if action=='write' else b'',expected_digest=digest(b''))
        data.update(kw); return Operation(**data)
    def approve(self,op): return self.p.approve(op,owner_scope_ref='trusted-fixture')
    def perform(self,op): return self.b.perform(op,self.approve(op))
    def reject(self,op,token,**kw):
        old=(dict(self.b._files),self.b.fixture_effects())
        with self.assertRaises(StateError): self.b.perform(op,token,**kw)
        self.assertEqual(old,(dict(self.b._files),self.b.fixture_effects()))
        self.assertEqual(self.a.fixture_audit()[-1]['outcome'],'denied')
    def test_default_denial_and_missing_approval(self):
        op=self.op(); self.reject(op,object()); self.a.set_grant(self.s)
        with self.assertRaises(StateError): self.approve(op)
    def test_controlled_write_read_rollback_and_replay(self):
        op=self.op(); t=self.approve(op); r=self.b.perform(op,t); self.assertEqual(r['receipt']['after_revision'],1)
        self.reject(op,t)
        read=self.op('read',expected_revision=1,expected_digest=digest(b'abc'))
        self.assertEqual(self.perform(read)['content'],b'abc')
        update=self.op(expected_revision=1,expected_digest=digest(b'abc'),payload=b'new')
        self.perform(update); rollback=self.op(expected_revision=2,expected_digest=digest(b'new'),payload=b'abc')
        self.perform(rollback); self.assertEqual(self.b._files[('p','docs/a')].revision,3)
        self.reject(update,self.approve(update))
    def test_actual_boundary_revoke_each_action(self):
        self.perform(self.op())
        ops=[self.op('read',expected_revision=1,expected_digest=digest(b'abc')),
             self.op(expected_revision=1,expected_digest=digest(b'abc'),payload=b'new'),
             self.op('execute',resource='tools/echo',classification='synthetic_local_only',payload=b'echo'),
             self.op('egress',expected_revision=1,expected_digest=digest(b'abc'),destination='fixture:sink')]
        for op in ops:
            for regrant in (False,True):
                self.grant(); t=self.approve(op)
                def fault(_):
                    self.a.set_grant(self.s)
                    if regrant: self.grant()
                with self.subTest(action=op.action,regrant=regrant): self.reject(op,t,fault=fault)
    def test_execute_egress_positive_only_synthetic(self):
        self.perform(self.op()); e=self.op('egress',destination='fixture:sink',expected_revision=1,expected_digest=digest(b'abc'))
        self.assertIsNone(self.perform(e)['content'])
        x=self.op('execute',resource='tools/echo',classification='synthetic_local_only',payload=b'echo')
        self.assertEqual(self.perform(x)['content'],b'echo')
        self.assertTrue(all(r['external_effect'] is False for r in self.b.fixture_effects()))
    def test_unsafe_paths_and_tool(self):
        for name in ('../x','a/../b','/x','C:/x','a\\b','a//b','con.txt','a.','A','a:b'):
            op=self.op(resource=name); self.reject(op,self.approve(op))
        op=self.op('execute',resource='tools/shell',classification='synthetic_local_only'); self.reject(op,self.approve(op))
    def test_egress_classification_destination_and_scope(self):
        self.perform(self.op(classification='synthetic_local_only'))
        for cls,dest in [('synthetic_local_only','fixture:sink'),('synthetic_exportable','fixture:sink'),('synthetic_local_only','https://example.com')]:
            op=self.op('egress',classification=cls,destination=dest,expected_revision=1,expected_digest=digest(b'abc')); self.reject(op,self.approve(op))
        self.perform(self.op(resource='docs/b')); op=self.op('egress',resource='docs/b',destination='other',expected_revision=1,expected_digest=digest(b'abc')); self.reject(op,self.approve(op))
    def test_ticket_scope_and_payload_tamper(self):
        op=self.op(); t=self.approve(op)
        for bad in (replace(op,payload=b'other'),replace(op,resource='docs/b'),replace(op,expected_revision=1),replace(op,classification='synthetic_local_only')): self.reject(bad,t)
        q=Session('owner','q'); self.a.set_grant(q,read=True,write=True); self.p.set_task(q,'t',1)
        self.reject(replace(op,session=q),t)
        with self.assertRaises(StateError): SyntheticBroker(self.a)
        a2=FixtureAuthority(); a2.set_grant(self.s,read=True,write=True); other=SyntheticBroker(a2); other.policy.set_task(self.s,'t',1)
        with self.assertRaises(StateError): other.perform(op,t)
    def test_stop_revision_expiry_and_fence(self):
        op=self.op(); t=self.approve(op); self.p.set_task(self.s,'t',2); self.reject(op,t)
        op=replace(op,task_revision=2); t=self.approve(op)
        with mock.patch('distillflow.control.monotonic',return_value=10**20): self.reject(op,t)
        t=self.approve(op); self.reject(op,t,fault=lambda _:self.p.stop(self.s,'t'))
        with self.assertRaises(StateError): self.p.set_task(self.s,'t',3)
        self.p.set_task(self.s,'u',1); op=replace(op,task='u',task_revision=1); t=self.approve(op); self.reject(op,t,fault=lambda _:self.a.fence())
    def test_audit_chronology_and_no_payload(self):
        op=self.op(payload=b'private-fixture-data'); self.perform(op); self.reject(op,object())
        rows=self.a.fixture_audit(); self.assertEqual([r['sequence'] for r in rows],list(range(1,len(rows)+1)))
        self.assertEqual([r['acl_epoch'] for r in rows],sorted(r['acl_epoch'] for r in rows))
        self.assertNotIn('private-fixture-data',str(rows)); self.assertEqual(rows[-1]['principal'],'owner')

    def test_project_task_stop_all_principals(self):
        q=Session('second','p'); self.a.set_grant(q,read=True,write=True)
        op=self.op(session=q); token=self.approve(op)
        self.p.stop(self.s,'t'); self.reject(op,token)
        with self.assertRaises(StateError): self.p.set_task(q,'t',2)
        with self.assertRaises(StateError): self.approve(op)
