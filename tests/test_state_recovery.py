import copy
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from distillflow.contracts import Command
from distillflow.state import State, StateError, Session, FixtureAuthority, canonical, digest, CATEGORIES, LEDGERS
from distillflow.recovery import preview_backup, preview_import

class TestW02(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'live.db'
        self.a=FixtureAuthority()
        self.s=Session('owner','p'); self.q=Session('owner','q'); self.other=Session('other','p')
        for session in (self.s,self.q):
            self.a.set_grant(session,read=True,write=True,export=True,backup=True)
        self.db=State(self.path,self.a,create=True)
        self.db.create_project(self.s); self.db.create_project(self.q)
        self.n=0
    def tearDown(self):
        if not self.db._closed: self.db.close()
        self.tmp.cleanup()
    def cmd(self, kind, payload, *, session=None, rev=None, cid=None):
        session=session or self.s
        self.n+=1
        return Command('1',cid or str(self.n),session.principal_id,session.project_id,str(self.db.revision(session) if rev is None else rev),kind,payload)
    def put(self, aid='a', data=b'original', session=None, retention='synthetic_exportable'):
        c=self.cmd('put_artifact',{'id':aid,'bytes_hex':data.hex(),'content_type':'text/plain','source':'fixture','retention_class':retention},session=session)
        self.db.submit(session or self.s,c); return c
    def obs(self, kind, event='synthetic_observation'):
        return self.db.submit(self.s,self.cmd('append_observation',{'ledger':kind,'correlation_id':'c','event':event,'body':{'fixture':'one'}}))
    def backup(self):
        return self.db.backup_project(self.s)
    def preview(self,p,**kw):
        return preview_backup(p,self.a,self.s,expected_digest=digest(canonical(p)),**kw)
    def test_cas_idempotence_conflict(self):
        c=self.put(); first=self.db.submit(self.s,c)
        self.assertEqual(first['revision'],1)
        with self.assertRaisesRegex(StateError,'command_conflict'):
            self.db.submit(self.s,self.cmd('put_record',{'category':'memory','id':'x','body':{}},cid=c.command_id))
        with self.assertRaisesRegex(StateError,'cas_conflict'):
            self.db.submit(self.s,self.cmd('put_record',{'category':'memory','id':'x','body':{}},rev=0))
        self.assertEqual(self.db.revision(self.s),1)
    def test_project_isolation_and_immutable(self):
        self.put(); self.put(data=b'other',session=self.q)
        self.assertEqual(self.db.read_artifact(self.s,'a'),b'original')
        self.assertEqual(self.db.read_artifact(self.q,'a'),b'other')
        with self.assertRaises(StateError): self.db.read_artifact(self.other,'a')
        with self.assertRaises(sqlite3.IntegrityError): self.put(data=b'changed')
        self.assertEqual(self.db.revision(self.s),1)
        self.assertEqual(self.db.read_artifact(self.s,'a'),b'original')
    def test_current_revocation_and_scope(self):
        self.put(); self.a.set_grant(self.s,read=False,write=False,export=False,backup=False)
        for op in (lambda:self.db.read_artifact(self.s,'a'),lambda:self.db.export_project(self.s),lambda:self.db.backup_project(self.s)):
            with self.assertRaises(StateError): op()
    def test_crash_before_commit(self):
        c=self.cmd('put_record',{'category':'memory','id':'m','body':{'value':'fixture'}})
        def fault(where):
            if where=='before_commit': raise RuntimeError('synthetic_interruption')
        with self.assertRaises(RuntimeError): self.db.submit(self.s,c,fault=fault)
        self.db.close(); self.db=State(self.path,self.a)
        self.assertEqual(self.db.revision(self.s),0)
        self.assertEqual(self.db.export_project(self.s)['categories']['memory'],[])
        self.assertEqual(self.db.submit(self.s,c)['revision'],1)
    def test_crash_after_commit_no_duplicate(self):
        c=self.cmd('append_observation',{'ledger':'operation','correlation_id':'x','event':'unknown_effect','body':{}})
        def fault(where):
            if where=='after_commit': raise RuntimeError('synthetic_interruption')
        with self.assertRaises(RuntimeError): self.db.submit(self.s,c,fault=fault)
        self.db.close(); self.db=State(self.path,self.a)
        self.assertEqual(self.db.submit(self.s,c)['revision'],1)
        self.assertEqual(len(self.backup()['categories']['history']),1)
    def test_three_ledgers_and_four_categories(self):
        self.put(); self.put('local',retention='synthetic_local_only')
        for category in ('configuration','memory','history'):
            self.db.submit(self.s,self.cmd('put_record',{'category':category,'id':'fixture','body':{'synthetic':True}}))
        for kind in LEDGERS: self.obs(kind)
        b=self.backup(); e=self.db.export_project(self.s)
        self.assertEqual(set(e['categories']),set(CATEGORIES))
        self.assertEqual([r['id'] for r in e['categories']['user_data']],['a'])
        self.assertEqual(len(b['categories']['user_data']),2)
        self.assertEqual({k:b['manifest']['high_watermarks_by_ledger_and_acl'][k] for k in LEDGERS},{k:1 for k in LEDGERS})
        self.assertEqual(len(self.preview(b).preview(self.s,'history')),4)
    def test_stale_backup_unknown_effect_never_replayed(self):
        self.put(); stale=self.backup(); self.obs('operation','unknown_effect'); self.obs('cost','unknown_cost')
        for mode in ('fault_recovery','planned_migration'):
            v=self.preview(stale,mode=mode)
            self.assertFalse(v.decision.productive_write); self.assertFalse(v.decision.dispatch); self.assertFalse(v.decision.unknown_replay); self.assertIsNone(v.decision.new_generation)
        fresh=self.preview(self.backup())
        self.assertTrue(all(not row['execution_eligible'] for row in fresh.preview(self.s,'history')))
    def test_tampered_backup_and_watermark(self):
        self.put(); b=self.backup(); expected=digest(canonical(b))
        b['categories']['user_data'][0]['bytes_hex']='00'
        with self.assertRaisesRegex(StateError,'package_binding_mismatch'): preview_backup(b,self.a,self.s,expected_digest=expected)
        with self.assertRaisesRegex(StateError,'hash_mismatch'): self.preview(b)
        b=self.backup(); b['manifest']['high_watermarks_by_ledger_and_acl']['operation']=99
        with self.assertRaisesRegex(StateError,'watermark_mismatch'): self.preview(b)
    def test_import_isolation_and_revocation(self):
        self.put(); self.obs('operation','unknown_effect'); e=self.db.export_project(self.s)
        v=preview_import(e,self.a,self.q,expected_digest=digest(canonical(e)))
        self.assertFalse(v.decision.dispatch); self.assertFalse(v.decision.productive_write)
        self.assertEqual(v.preview(self.q,'user_data')[0]['bytes_hex'],b'original'.hex())
        with self.assertRaises(StateError): v.preview(self.s,'user_data')
        with self.assertRaises(StateError): self.db.read_artifact(self.q,'a')
        self.a.set_grant(self.s,read=True,export=False)
        with self.assertRaises(StateError): v.preview(self.q,'user_data')
    def test_backup_current_permission_rechecked(self):
        self.put(); v=self.preview(self.backup()); self.a.set_grant(self.s,read=True,backup=False)
        with self.assertRaises(StateError): v.preview(self.s,'user_data')
    def test_fence_clone_and_stale_physical_copy(self):
        self.put(); clone=Path(self.tmp.name)/'clone.db'
        with closing(sqlite3.connect(clone)) as c, c:
            self.db._db.backup(c)
        with self.assertRaisesRegex(StateError,'writer_fenced_or_restricted'): State(clone,self.a)
        with self.assertRaisesRegex(StateError,'writer_already_open'): State(self.path,self.a)
        self.obs('operation','unknown_effect'); self.db.close()
        self.path.write_bytes(clone.read_bytes())
        with self.assertRaisesRegex(StateError,'continuity_unconfirmed'): State(self.path,self.a)
        self.a.fence()
        with self.assertRaises(StateError): State(self.path,self.a)
        with self.assertRaises(StateError): State(Path(self.tmp.name)/'new.db',self.a,create=True)
    def test_revocation_before_commit_rollback(self):
        c=self.cmd('put_record',{'category':'memory','id':'m','body':{}})
        def fault(where):
            if where=='before_commit': self.a.set_grant(self.s,read=True)
        with self.assertRaisesRegex(StateError,'denied'): self.db.submit(self.s,c,fault=fault)
        self.assertEqual(self.db.revision(self.s),0)
    def test_no_real_dispatch_or_acceptance(self):
        for kind in ('dispatch','takeover','accept','settle'):
            with self.assertRaisesRegex(StateError,'unsupported_command'): self.db.submit(self.s,self.cmd(kind,{}))
        self.assertEqual(self.db.revision(self.s),0)
