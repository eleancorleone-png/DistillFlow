"""Bounded public synthetic W04 test vectors, not formal experiments."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from pathlib import Path
from dataclasses import replace
from unittest.mock import patch
from distillflow.state import State, Session, FixtureAuthority, StateError, digest, canonical
from distillflow.lifecycle import Lifecycle, Dispatch, FixtureEvidence, key
from distillflow.meter import Meter, IndependentCollector

class W04(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.path=Path(self.temp.name)/'db'
        self.a=FixtureAuthority(); self.s=Session('owner','p'); self.q=Session('owner','q')
        self.grant(self.s); self.grant(self.q)
        self.db=State(self.path,self.a,create=True); self.db.create_project(self.s); self.db.create_project(self.q)
        self.c=Lifecycle(self.db); self.m=Meter(self.c); self.w=FixtureEvidence(self.a)
        self.c.configure(self.s,global_limit=120,account_limits={'a':100,'b':100},project_limits={'p':90,'q':90},task_limit=80,attempt_limit=70,verification_reserve=5,max_active=5,max_attempts=3,max_seconds=60)
        self.c.task(self.s,'t',1,60); self.c.task(self.q,'t',1,60)
        self.req=Dispatch('t','step','effect','a','candidate','2026-10',digest(b'fixture'))
    def tearDown(self):
        if not self.db._closed: self.db.close()
        self.temp.cleanup()
    def grant(self,s,execute=True): self.a.set_grant(s,read=True,write=True,backup=True,export=True,execute=execute)
    def prepare(self,id='one',req=None,segments=None,s=None):
        s=s or self.s; req=req or self.req; self.c.prepare(s,req,id,segments or {'in':20,'out':20}); return self.c.approve(s,id,req)
    def claim(self,id='one',req=None,segments=None,s=None):
        req=req or self.req; s=s or self.s; tok=self.prepare(id,req,segments,s); return self.c.claim(s,id,req,tok)
    def receipt(self,id='one',outcome='no_effect',terminal=True,rid='r1',s=None):
        s=s or self.s; a=self.c.snapshot(s)['attempts'][id]
        proof=dict(project=s.project_id,attempt=id,generation=a['generation'],request_digest=digest(canonical(a['request'])),sequence=1,receipt_id=rid,outcome=outcome,terminal=terminal)
        ref=self.w.register('terminal',proof); return self.c.terminal_receipt(s,id,sequence=1,receipt_id=rid,outcome=outcome,source_ref=ref,terminal=terminal)
    def settlement(self,*,line='l1',rev=1,total=27,edges=None,finals=None,unallocated=0,period='2026-10',received='2026-12',parent=None,s=None):
        s=s or self.s; edges=edges if edges is not None else [dict(project=s.project_id,attempt='one',segment='in',amount=total)]
        finals=finals if finals is not None else [[s.project_id,'one','in']]
        proof=dict(account='a',statement='bill',line=line,revision=rev,period=period,received_period=received,total=total,edges=sorted(edges,key=lambda e:key(e['project'],e['attempt'],e['segment'])),unallocated=unallocated,final_segments=sorted(key(*f) for f in finals),parent=list(parent) if parent else None)
        ref=self.w.register('settlement',proof)
        return self.m.settle(s,account='a',statement='bill',line=line,revision=rev,period=period,received_period=received,total=total,edges=edges,unallocated=unallocated,source_ref=ref,final_segments=finals,parent=parent)
    def unchanged(self,fn):
        before=(self.db._water(),canonical(self.c._load()),self.db._db.execute('SELECT COUNT(*) FROM w04_journal').fetchone())
        with self.assertRaises(StateError): fn()
        self.assertEqual(before,(self.db._water(),canonical(self.c._load()),self.db._db.execute('SELECT COUNT(*) FROM w04_journal').fetchone()))
    def test_same_effect_different_task_account_and_attempt_denied(self):
        self.prepare(); self.c.task(self.s,'other',1,60)
        self.unchanged(lambda:self.c.prepare(self.s,replace(self.req,task='other',account='b'),'two',{'in':1}))
        self.unchanged(lambda:self.c.prepare(self.s,self.req,'two',{'in':1}))
    def test_concurrent_physical_claim(self):
        t1=self.prepare(); t2=self.c.approve(self.s,'one',self.req); barrier=Barrier(2)
        def f(tok):
            barrier.wait()
            try: return self.c.claim(self.s,'one',self.req,tok)
            except StateError: return None
        with ThreadPoolExecutor(2) as e: r=list(e.map(f,[t1,t2]))
        self.assertEqual(sum(x is not None for x in r),1); self.assertEqual(self.c.snapshot(self.s)['conservative_cost'],40)
        self.assertEqual(self.db._db.execute("SELECT count(*) FROM w04_journal WHERE event='physical_claim'").fetchone()[0],1)
    def test_revoke_before_claim_and_regrant(self):
        tok=self.prepare(); self.grant(self.s,False)
        self.unchanged(lambda:self.c.claim(self.s,'one',self.req,tok)); self.grant(self.s)
        self.unchanged(lambda:self.c.claim(self.s,'one',self.req,tok)); tok=self.c.approve(self.s,'one',self.req); self.c.claim(self.s,'one',self.req,tok)
    def test_claim_then_cancel_late_receipt(self):
        self.claim(); self.c.cancel(self.s,'t'); self.assertEqual(self.c.snapshot(self.s)['attempts']['one']['status'],'unknown')
        self.receipt(outcome='effect'); a=self.c.snapshot(self.s)['attempts']['one']; self.assertEqual(a['status'],'effect_confirmed'); self.assertEqual(self.c.snapshot(self.s)['conservative_cost'],40)
        self.unchanged(lambda:self.c.task(self.s,'t',2,60))
    def test_nonterminal_and_fabricated_evidence_denied(self):
        self.claim(); self.c.mark_unknown(self.s,'one'); self.unchanged(lambda:self.c.terminal_receipt(self.s,'one',sequence=1,receipt_id='r',outcome='no_effect',source_ref='unregistered',terminal=True))
        self.receipt(terminal=False); self.unchanged(lambda:self.c.prepare(self.s,self.req,'two',{'in':1}))
        self.receipt(rid='r2'); tok=self.prepare('two',segments={'in':2}); self.c.claim(self.s,'two',self.req,tok)
    def test_restart_and_stale_ticket(self):
        self.claim(); req=replace(self.req,effect_key='other'); tok=self.prepare('two',req,{'in':1}); self.db.close(); self.db=State(self.path,self.a); self.c=Lifecycle(self.db); self.m=Meter(self.c)
        self.unchanged(lambda:self.c.claim(self.s,'two',req,tok)); self.c.reconcile_restart(self.s)
        self.assertEqual(self.c.snapshot(self.s)['attempts']['one']['status'],'unknown'); self.unchanged(lambda:self.c.prepare(self.s,self.req,'three',{'in':1}))
    def test_budget_denial_atomic(self):
        self.claim(segments={'in':65}); req=replace(self.req,effect_key='other'); tok=self.prepare('two',req,{'in':11})
        self.unchanged(lambda:self.c.claim(self.s,'two',req,tok)); self.assertIn(tok,self.c._approvals)
    def test_global_concurrent_budget(self):
        t1=self.prepare(segments={'in':60}); r2=replace(self.req,account='b'); t2=self.prepare('two',r2,{'in':60},self.q); barrier=Barrier(2)
        def f(args):
            s,id,r,tok=args; barrier.wait()
            try: self.c.claim(s,id,r,tok); return True
            except StateError: return False
        with ThreadPoolExecutor(2) as e: r=list(e.map(f,[(self.s,'one',self.req,t1),(self.q,'two',r2,t2)]))
        self.assertEqual(sum(r),1)
    def test_attempt_binding_and_retry_ticket(self):
        t=self.prepare(); self.unchanged(lambda:self.c.claim(self.s,'one',replace(self.req,payload_digest=digest(b'other')),t)); spare=self.c.approve(self.s,'one',self.req); self.c.claim(self.s,'one',self.req,t); self.receipt(); self.prepare('two',segments={'in':1}); self.unchanged(lambda:self.c.claim(self.s,'two',self.req,spare))
    def test_timeout_and_task_revision(self):
        t=self.prepare(); with_patch=patch('distillflow.lifecycle.monotonic',return_value=10**15)
        with with_patch: self.unchanged(lambda:self.c.claim(self.s,'one',self.req,t))
        self.c.task(self.s,'t',2,60); self.unchanged(lambda:self.c.claim(self.s,'one',self.req,t)); t2=self.prepare('two'); self.c.claim(self.s,'two',self.req,t2)
    def test_partial_final_late_correction_original_period(self):
        self.claim(); self.assertEqual(self.m.interval(self.s,'2026-10')['upper'],40)
        self.assertEqual(self.settlement(),'effective'); x=self.m.interval(self.s,'2026-10'); self.assertEqual((x['lower'],x['upper']),(27,47)); self.assertEqual(self.m.interval(self.s,'2026-12')['upper'],0)
        self.m.record_derived(self.s,'2026-10',x['revision']); self.assertEqual(self.settlement(),'duplicate')
        self.assertEqual(self.settlement(line='refund',total=-7,finals=[],parent=['a','bill','l1']),'effective'); x=self.m.interval(self.s,'2026-10'); self.assertEqual((x['lower'],x['upper']),(20,40)); self.assertFalse(self.c.snapshot(self.s)['derived'][key('p','2026-10')]['valid'])
        self.settlement(line='output',total=10,edges=[dict(project='p',attempt='one',segment='out',amount=10)],finals=[['p','one','out']]); x=self.m.interval(self.s,'2026-10'); self.assertEqual((x['lower'],x['upper']),(30,30))
    def test_revision_replacement_stale_and_conflict(self):
        self.claim(); self.settlement(); self.settlement(rev=2,total=35); self.assertEqual(self.settlement(),'duplicate_historical'); self.assertEqual(self.m.interval(self.s,'2026-10')['lower'],35)
        self.assertEqual(self.settlement(rev=2,total=36),'conflict'); self.assertIsNone(self.m.interval(self.s,'2026-10')['upper']); self.assertTrue(self.c.snapshot(self.s)['budget_blocked'])
    def test_conservation_and_overlap(self):
        self.claim(); self.unchanged(lambda:self.settlement(unallocated=1)); self.settlement(); self.assertEqual(self.settlement(line='overlap'),'conflict')
    def test_unallocated_and_unknown_exposure(self):
        self.claim(); self.settlement(total=15,edges=[],finals=[],unallocated=15); x=self.m.interval(self.s,'2026-10'); self.assertEqual((x['lower'],x['upper']),(0,55))
        self.m.unknown(self.s,account='a',period='2026-10',exposure_id='u'); self.assertIsNone(self.m.interval(self.s,'2026-10')['upper']); self.unchanged(lambda:self.m.resolve_unknown(self.s,account='a',period='2026-10',exposure_id='u',source_ref='fake'))
        k=key('a','2026-10','u'); r=self.c._load()['unknown'][k]; ref=self.w.register('exposure_resolution',dict(identity=k,exposure=r,outcome='no_additional_charge')); self.m.resolve_unknown(self.s,account='a',period='2026-10',exposure_id='u',source_ref=ref); self.assertEqual(self.m.interval(self.s,'2026-10')['upper'],55)
    def test_observation_not_bill_and_conflict(self):
        kw=dict(source='meter',account='a',statement='s',event_id='e',kind='tokens'); self.assertEqual(self.m.observe(self.s,**kw,body={'units':5}),'recorded_not_settlement'); self.assertEqual(self.m.observe(self.s,**kw,body={'units':5}),'duplicate'); self.assertEqual(self.m.interval(self.s,'2026-10')['upper'],0); self.assertEqual(self.m.observe(self.s,**kw,body={'units':6}),'conflict')
    def test_cross_project_allocation_and_projection(self):
        self.claim(); self.claim('two',s=self.q,segments={'in':10}); self.assertNotIn('two',self.c.snapshot(self.s)['attempts']); self.a.set_grant(self.q,read=True)
        edges=[dict(project='q',attempt='two',segment='in',amount=10)]; self.unchanged(lambda:self.settlement(total=10,edges=edges,finals=[['q','two','in']]))
    def test_w02_lossy_backup_and_export_blocked(self):
        self.unchanged(lambda:self.db.backup_project(self.s)); self.unchanged(lambda:self.db.export_project(self.s))
    def test_durability_configuration_failure(self):
        t=self.prepare(); self.db._db.execute('PRAGMA synchronous=NORMAL'); self.unchanged(lambda:self.c.claim(self.s,'one',self.req,t)); self.db._db.execute('PRAGMA synchronous=FULL'); self.c.claim(self.s,'one',self.req,t)
    def test_sealed_measurement_missing_conflict_and_arm_isolation(self):
        a=IndependentCollector('t','pair','A','v1'); b=IndependentCollector('t','pair','B','v1'); kw=dict(event_id='1',step='s',action='read',source='x',revision='r',span=[0,5],tokens=9,acl_epoch=2); a.observe(**kw); b.observe(**kw); aa=a.seal(); bb=b.seal(); self.assertNotEqual(aa['directory_sha256'],bb['directory_sha256']); row=aa['directory']['events']['1']; self.assertEqual(a.reconcile([])['known_tokens'],9); self.assertFalse(a.reconcile([])['comparison_eligible']); self.assertTrue(a.reconcile([row,row])['comparison_eligible']); self.assertFalse(a.reconcile([bb['directory']['events']['1']])['comparison_eligible']); self.assertFalse(a.reconcile([row,dict(row,tokens=1)])['comparison_eligible']); self.assertRaises(StateError,a.observe,**kw)
    def test_collector_unknown_and_distinct_physical_ids(self):
        a=IndependentCollector('t','pair','A','v1'); kw=dict(step='s',action='send',source='x',revision='r',span=[0,5],acl_epoch=2); a.observe(event_id='1',tokens=9,**kw); a.observe(event_id='2',tokens=9,**kw); a.observe(event_id='3',tokens=None,**kw); rows=list(a.seal()['directory']['events'].values()); r=a.reconcile(rows); self.assertEqual((r['physical_count'],r['known_tokens']),(3,18)); self.assertFalse(r['comparison_eligible'])
