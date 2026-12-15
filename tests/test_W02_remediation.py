import copy
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from distillflow.contracts import Command
from distillflow.state import State, StateError, Session, FixtureAuthority, canonical, digest, LEDGERS
from distillflow.recovery import preview_backup, preview_import, restore_backup, import_project, takeover


class RecoveryR1(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name)
        self.a=FixtureAuthority(); self.s=Session('owner','p'); self.q=Session('owner','q')
        for s in (self.s,self.q): self.a.set_grant(s,read=True,write=True,backup=True,export=True)
        self.db=State(self.root/'live',self.a,create=True); self.db.create_project(self.s)
        self.c=self.cmd('put_artifact',{'id':'a','bytes_hex':'00ff','content_type':'application/octet-stream','source':'fixture','retention_class':'synthetic_exportable'})
        self.result=self.db.submit(self.s,self.c)
        for k in LEDGERS: self.obs(k)
        self.path=self.root/'recovered'
    def tearDown(self):
        if not self.db._closed: self.db.close()
        self.tmp.cleanup()
    def cmd(self,kind,payload):
        rev=self.db.revision(self.s)
        return Command('1',f'c{rev}',self.s.principal_id,self.s.project_id,str(rev),kind,payload)
    def obs(self,kind,event='synthetic_observation'):
        return self.db.submit(self.s,self.cmd('append_observation',{'ledger':kind,'event':event,'correlation_id':kind,'body':{'fixture':1}}))
    def restore(self,b,path=None,**kw):
        return restore_backup(b,self.a,self.s,path or self.path,expected_digest=digest(canonical(b)),**kw)
    def grant(self,b,path=None):
        return self.a.authorize_takeover(path or self.path,self.s,snapshot_ref=digest(canonical(b)),owner_scope_ref='fixture-owner-scope')
    def fence(self):
        self.a.fence(); self.db.close()
    def test_materialized_restore_reopen_exact(self):
        b=self.db.backup_project(self.s); self.restore(b)
        for _ in range(2):
            db=State(self.path,self.a,restricted=True)
            try:
                self.assertEqual(db.read_artifact(self.s,'a'),b'\x00\xff')
                self.assertEqual(db.revision(self.s),b['manifest']['project_revision'])
                for k,rows in b['categories'].items(): self.assertEqual(db.read_category(self.s,k),rows)
                self.assertEqual([{k:v for k,v in c.items() if k!='execution_eligible'} for c in db.read_command_history(self.s)],b['commands'])
                with self.assertRaises(StateError): db.submit(self.s,self.c)
            finally: db.close()
        with self.assertRaises(StateError): State(self.path,self.a)
    def test_import_separate_persistent_inert(self):
        self.db.submit(self.s,self.cmd('put_record',{'category':'configuration','id':'policy','body':{'approval':'historical'}}))
        e=self.db.export_project(self.s)
        import_project(e,self.a,self.q,self.path,expected_digest=digest(canonical(e)))
        for _ in range(2):
            db=State(self.path,self.a,restricted=True)
            try:
                self.assertEqual(db.read_artifact(self.q,'a'),b'\x00\xff')
                self.assertEqual(db.read_category(self.q,'history'),e['categories']['history'])
                self.assertEqual(db.read_category(self.q,'configuration'),[])
                self.assertEqual(db.read_command_history(self.q),[])
                with self.assertRaises(StateError): db.read_category(self.s,'history')
                with self.assertRaises(StateError): db.create_project(self.q)
            finally: db.close()
        self.a.set_grant(self.s,read=True)
        db=State(self.path,self.a,restricted=True)
        try:
            with self.assertRaises(StateError): db.read_artifact(self.q,'a')
        finally: db.close()
        self.assertEqual(self.db.read_artifact(self.s,'a'),b'\x00\xff')
    def test_restore_atomic_fault_revocation(self):
        b=self.db.backup_project(self.s)
        def fail(_): raise RuntimeError('interrupted')
        with self.assertRaises(RuntimeError): self.restore(b,fault=fail)
        self.assertFalse(self.path.exists()); self.assertEqual(list(self.root.glob('.w02-*')),[])
        def revoke(_): self.a.set_grant(self.s,read=True)
        with self.assertRaises(StateError): self.restore(b,fault=revoke)
        self.assertFalse(self.path.exists()); self.assertEqual(self.db.read_artifact(self.s,'a'),b'\x00\xff')
    def test_import_atomic_fault_and_target_collision(self):
        e=self.db.export_project(self.s)
        def revoke(_): self.a.set_grant(self.q,read=True)
        with self.assertRaises(StateError): import_project(e,self.a,self.q,self.path,expected_digest=digest(canonical(e)),fault=revoke)
        self.assertFalse(self.path.exists())
        self.path.write_bytes(b'untouched')
        with self.assertRaises(StateError): self.restore(self.db.backup_project(self.s))
        self.assertEqual(self.path.read_bytes(),b'untouched')
    def test_takeover_once_exact_history_and_replay(self):
        b=self.db.backup_project(self.s); self.restore(b)
        clone=self.root/'clone'; clone.write_bytes(self.path.read_bytes())
        with self.assertRaises(StateError): self.grant(b)
        self.a.fence()
        with self.assertRaises(StateError): self.db.submit(self.s,self.c)
        with self.assertRaises(StateError): self.grant(b) # old lease not drained
        self.db.close()
        token,proposal=self.grant(b)
        r=takeover(self.path,self.a,self.s,token=token)
        self.assertEqual(r,proposal); self.assertEqual(r['new_generation'],2)
        with self.assertRaises(StateError): takeover(self.path,self.a,self.s,token=token)
        for p in (self.root/'live',clone):
            with self.assertRaises(StateError): State(p,self.a)
        self.db=State(self.path,self.a)
        self.assertEqual(self.db.submit(self.s,self.c),self.result)
        self.assertEqual(self.db.revision(self.s),b['manifest']['project_revision'])
        self.assertEqual(self.db.read_category(self.s,'history'),b['categories']['history'])
        self.obs('operation'); self.assertEqual(self.db.generation,2)
    def test_stale_unknown_and_missing_evidence(self):
        stale=self.db.backup_project(self.s); self.restore(stale)
        self.obs('operation','unknown_effect'); self.obs('cost','unknown_cost')
        fresh=self.db.backup_project(self.s); new=self.root/'fresh'; self.restore(fresh,new)
        self.fence()
        for b,p in ((stale,self.path),(fresh,new)):
            with self.assertRaises(StateError): self.grant(b,p)
            db=State(p,self.a,restricted=True)
            try:
                with self.assertRaises(StateError): db.submit(self.s,self.c)
            finally: db.close()
        with self.assertRaises(StateError): takeover(self.path,self.a,self.s,token=object())
    def test_incomplete_project_coverage_denied(self):
        self.db.create_project(self.q)
        b=self.db.backup_project(self.s); self.restore(b); self.fence()
        with self.assertRaises(StateError): self.grant(b)
    def test_acl_change_and_conflicting_grant(self):
        b=self.db.backup_project(self.s); self.restore(b); second=self.root/'second'; self.restore(b,second); self.fence()
        t,_=self.grant(b); t2,_=self.grant(b,second)
        with self.assertRaises(StateError): takeover(self.path,self.a,self.s,token=t)
        self.a.set_grant(self.s,read=True,write=True,backup=True,export=True)
        with self.assertRaises(StateError): takeover(second,self.a,self.s,token=t2)
    def test_structure_five_probes_and_more(self):
        original=self.db.backup_project(self.s)
        def mutate_acl(b): b['manifest']['high_watermarks_by_ledger_and_acl']['acl']=-1
        def mutate_rev(b): b['manifest']['project_revision']=-1
        def duplicate(b): b['categories']['user_data'].append(copy.deepcopy(b['categories']['user_data'][0]))
        def command(b): b['commands'][0]['result']['revision']=-5
        def ledger(b): b['categories']['history'][0]['event']='dispatch_claimed'
        def command_auth(b): b['commands'][0]['result']['authorization']='production'
        def duplicate_command(b): b['commands'].append(copy.deepcopy(b['commands'][0]))
        def seq_bool(b): b['categories']['history'][0]['seq']=True
        def bad_ref(b): b['commands'][0]['result']['evidence_ref']='not-the-command'
        for mutate in (mutate_acl,mutate_rev,duplicate,command,ledger,command_auth,duplicate_command,seq_bool,bad_ref):
            with self.subTest(mutate=mutate.__name__):
                b=copy.deepcopy(original); mutate(b)
                b['manifest']['data_and_ledger_hashes']={**{k:digest(canonical(v)) for k,v in b['categories'].items()},'commands':digest(canonical(b['commands']))}
                with self.assertRaises(StateError): preview_backup(b,self.a,self.s,expected_digest=digest(canonical(b)))
                with self.assertRaises(StateError): self.restore(b)
                self.assertFalse(self.path.exists())
        e=self.db.export_project(self.s); e['categories']['history'][0]['event']='dispatch_claimed'; e['manifest']['category_hashes']['history']=digest(canonical(e['categories']['history']))
        with self.assertRaises(StateError): preview_import(e,self.a,self.q,expected_digest=digest(canonical(e)))
    def test_tampered_materialized_and_unregistered_clone(self):
        b=self.db.backup_project(self.s); self.restore(b)
        clone=self.root/'clone'; clone.write_bytes(self.path.read_bytes())
        with self.assertRaises(StateError): State(clone,self.a,restricted=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('UPDATE project SET revision=999')
        with self.assertRaises(StateError): State(self.path,self.a,restricted=True)

if __name__=='__main__': unittest.main()
