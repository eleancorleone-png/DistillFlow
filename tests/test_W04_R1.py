"""Targeted remediation vectors; no formal experiment or production evidence."""
import unittest
from dataclasses import replace
from test_W04 import W04 as Fixture
from distillflow.state import State, StateError, canonical
from distillflow.lifecycle import Lifecycle, key
from distillflow.meter import Meter, IndependentCollector

class R1(unittest.TestCase):
    # Reuse the existing fixture setup without inheriting its test cases.
    setUp=Fixture.setUp
    tearDown=Fixture.tearDown
    grant=Fixture.grant
    prepare=Fixture.prepare
    claim=Fixture.claim
    receipt=Fixture.receipt
    settlement=Fixture.settlement
    unchanged=Fixture.unchanged

    def row(self,line,rev,total,seg='in',parent=None,final=True):
        edges=[dict(project='p',attempt='one',segment=seg,amount=total)]
        finals=[['p','one',seg]] if final else []
        row=dict(account='a',statement='bill',line=line,revision=rev,period='2026-10',received_period='2026-12',total=total,edges=edges,unallocated=0,parent=parent,final_segments=finals)
        proof=dict(row,final_segments=[key(*f) for f in finals])
        return dict(row,source_ref=self.w.register('settlement',proof))

    def test_IR01_known_historical_conflict_persists_and_exact_replays_are_noop(self):
        self.claim(); a=self.row('L',1,10); b=self.row('L',2,12); conflict=self.row('L',1,11)
        self.assertEqual(self.m.settle(self.s,**a),'effective'); self.assertEqual(self.m.settle(self.s,**b),'effective')
        before=canonical(self.c._load()); self.assertEqual(self.m.settle(self.s,**a),'duplicate_historical'); self.assertEqual(before,canonical(self.c._load()))
        self.assertEqual(self.m.settle(self.s,**conflict),'conflict'); self.assertIsNone(self.m.interval(self.s,'2026-10')['upper']); self.assertEqual(self.m.interval(self.s,'2026-10')['lower'],12)
        before=canonical(self.c._load()); self.assertEqual(self.m.settle(self.s,**conflict),'conflict'); self.assertEqual(before,canonical(self.c._load()))
        self.db.close(); self.db=State(self.path,self.a); self.c=Lifecycle(self.db); self.m=Meter(self.c)
        self.assertIsNone(self.m.interval(self.s,'2026-10')['upper']); self.assertEqual(self.c._load()['settlements'][key('a','bill','L')]['revision'],2)
        self.assertEqual(self.m.settle(self.s,**a),'duplicate_historical')

    def test_IR01_sparse_history_stale_is_not_effective(self):
        # White-box sparse-history fixture only: the public contiguous-revision
        # API cannot naturally produce an unseen earlier revision.
        self.claim(); a=self.row('L',1,10); b=self.row('L',2,12)
        self.m.settle(self.s,**a); self.m.settle(self.s,**b)
        with self.c._mutate(self.s,'cost','test_sparse_history') as d:
            d['settlement_history']=[h for h in d['settlement_history'] if h['record']['revision']!=1]
        before=self.m.interval(self.s,'2026-10'); self.assertEqual(self.m.settle(self.s,**a),'stale'); self.assertEqual(before,self.m.interval(self.s,'2026-10'))
        d=canonical(self.c._load()); self.assertEqual(self.m.settle(self.s,**a),'duplicate_historical'); self.assertEqual(d,canonical(self.c._load()))
        self.assertEqual(self.m.settle(self.s,**self.row('L',1,11)),'conflict'); self.assertIsNone(self.m.interval(self.s,'2026-10')['upper'])

    def test_IR02_base_revision_orphan_freezes_without_replacing_prior_effect(self):
        self.claim(); a=self.row('L',1,20); c=self.row('C',1,-10,parent=['a','bill','L'],final=False)
        self.m.settle_batch(self.s,[a,c]); before=self.c._load(); new=self.row('L',2,20,'out')
        self.assertEqual(self.m.settle(self.s,**new),'conflict'); after=self.c._load(); self.assertEqual(before['settlements'],after['settlements']); self.assertEqual(before['attempts'],after['attempts']); self.assertEqual(self.m.interval(self.s,'2026-10')['lower'],10); self.assertIsNone(self.m.interval(self.s,'2026-10')['upper'])
        self.assertEqual(after['conflicts'][-1]['kind'],'dependency_conflict'); self.assertEqual(after['conflicts'][-1]['record']['revision'],2)
        snapshot=canonical(after); self.assertEqual(self.m.settle(self.s,**new),'conflict'); self.assertEqual(snapshot,canonical(self.c._load()))

    def test_IR02_atomic_simultaneous_requalification_order_independent(self):
        self.claim(); a=self.row('L',1,20); c=self.row('C',1,-10,parent=['a','bill','L'],final=False)
        self.assertEqual(self.m.settle_batch(self.s,[c,a]),['effective','effective']); initial=self.m.interval(self.s,'2026-10'); self.assertEqual((initial['lower'],initial['upper']),(10,30)); self.m.record_derived(self.s,'2026-10',initial['revision'])
        a2=self.row('L',2,30,'out'); c2=self.row('C',2,-5,'out',parent=['a','bill','L'],final=False)
        self.assertEqual(self.m.settle_batch(self.s,[c2,a2]),['effective','effective']); x=self.m.interval(self.s,'2026-10'); self.assertEqual((x['lower'],x['upper']),(25,45)); self.assertEqual(x['revision'],initial['revision']+1); self.assertEqual(self.m.interval(self.s,'2026-12')['upper'],0)
        self.assertFalse(self.c.snapshot(self.s)['derived'][key('p','2026-10')]['valid']); d=self.c._load(); self.assertEqual(d['attempts'][key('p','one')]['final_segments'],['out']); self.assertFalse(d['conflicts']); self.assertEqual(sum(st['total'] for st in d['settlements'].values()),25)
        before=canonical(d); self.assertEqual(self.m.settle_batch(self.s,[a2,c2]),['duplicate','duplicate']); self.assertEqual(self.m.settle_batch(self.s,[a,c]),['duplicate_historical','duplicate_historical']); self.assertEqual(before,canonical(self.c._load()))

    def test_IR02_correction_revision_invalid_scope_and_batch_rejects_partial_effect(self):
        self.claim(); a=self.row('L',1,20); c=self.row('C',1,-10,parent=['a','bill','L'],final=False); self.m.settle_batch(self.s,[a,c]); before=self.c._load()
        a2=self.row('L',2,25); c2=self.row('C',2,-5,'out',parent=['a','bill','L'],final=False)
        self.assertEqual(self.m.settle_batch(self.s,[a2,c2]),['conflict','conflict']); after=self.c._load(); self.assertEqual(before['settlements'],after['settlements']); self.assertEqual(before['attempts'],after['attempts']); self.assertIsNone(self.m.interval(self.s,'2026-10')['upper'])

    def test_IR02_batch_invalid_evidence_denies_without_any_mutation(self):
        self.claim(); a=self.row('L',1,20); c=self.row('C',1,-10,parent=['a','bill','L'],final=False); c['source_ref']='unqualified'; self.unchanged(lambda:self.m.settle_batch(self.s,[a,c]))

    def test_IR02_removed_project_allocation_requires_current_authority(self):
        self.claim(); self.claim('two',s=self.q,segments={'in':10})
        self.settlement(total=10,edges=[dict(project='q',attempt='two',segment='in',amount=10)],finals=[['q','two','in']])
        self.a.set_grant(self.q,read=True)
        self.unchanged(lambda:self.settlement(rev=2,total=10))

    def test_IR03_global_conflict_invalidates_all_periods_and_replay_noop(self):
        self.claim(); self.claim('two',s=self.q,segments={'in':10}); self.claim('other',req=replace(self.req,effect_key='other',period='2026-09'),segments={'in':1},s=self.q)
        self.receipt(outcome='effect',rid='r1'); scopes=[(self.s,'2026-10'),(self.q,'2026-10'),(self.q,'2026-09'),(self.s,'2026-08')]
        revisions={}
        for s,p in scopes:
            x=self.m.interval(s,p); revisions[key(s.project_id,p)]=x['revision']; self.m.record_derived(s,p,x['revision'])
        self.receipt(outcome='no_effect',rid='r2')
        for s,p in scopes:
            k=key(s.project_id,p); x=self.m.interval(s,p); self.assertIsNone(x['upper']); self.assertEqual(x['revision'],revisions[k]+1); self.assertFalse(self.c.snapshot(s)['derived'][k]['valid'])
            self.m.record_derived(s,p,x['revision'])
        before=canonical(self.c._load()); self.receipt(outcome='no_effect',rid='r2'); self.assertEqual(before,canonical(self.c._load()))

    def test_IR03_unaffected_scope_for_nonconflicting_settlement(self):
        self.claim(); self.claim('two',s=self.q,segments={'in':10}); scopes=[(self.q,'2026-10'),(self.s,'2026-09')]
        for s,p in scopes: self.m.record_derived(s,p,self.m.interval(s,p)['revision'])
        before=self.c._load()['derived']; self.settlement(); after=self.c._load()['derived']; self.assertEqual(before,after)
        self.assertEqual(self.m.interval(self.q,'2026-10')['upper'],10)

    def test_IR04_conflicting_observer_evidence_sealed_and_arm_isolated(self):
        a=IndependentCollector('t','pair','A','v1'); b=IndependentCollector('t','pair','B','v1'); kw=dict(event_id='e',step='s',action='send',source='x',revision='r',span=[0,5],acl_epoch=1)
        self.assertEqual(a.observe(**kw,tokens=5),a.observe(**kw,tokens=5)); b.observe(**kw,tokens=5)
        for _ in range(2):
            with self.assertRaisesRegex(StateError,'physical_observation_conflict'): a.observe(**kw,tokens=7)
        aa=a.seal(); bb=b.seal(); self.assertEqual(len(aa['directory']['conflicts']),1); self.assertEqual(a.seal(),aa); self.assertNotEqual(aa['directory_sha256'],bb['directory_sha256']); row=aa['directory']['events']['e']; r=a.reconcile([row,row]); self.assertEqual((r['physical_count'],r['known_tokens']),(1,5)); self.assertFalse(r['comparison_eligible']); self.assertIn('physical_observation_conflict:e',r['issues'])
        self.assertTrue(b.reconcile(list(bb['directory']['events'].values()))['comparison_eligible']); self.assertFalse(b.reconcile([row])['comparison_eligible']); self.assertFalse(a.reconcile([])['comparison_eligible']); self.assertFalse(a.reconcile([row,dict(row,event_id='extra')])['comparison_eligible'])
        aa['directory']['conflicts'].clear(); self.assertFalse(a.reconcile([row])['comparison_eligible'])
        with self.assertRaisesRegex(StateError,'sealed_directory'): a.observe(**kw,tokens=5)

    def test_IR04_unknown_independent_tokens_not_eligible(self):
        a=IndependentCollector('t','pair','A','v1'); a.observe(event_id='u',step='s',action='send',source='x',revision='r',span=[0,5],acl_epoch=1,tokens=None); r=a.reconcile(list(a.seal()['directory']['events'].values())); self.assertEqual(r['known_tokens'],0); self.assertFalse(r['comparison_eligible']); self.assertIn('unknown_tokens:u',r['issues'])
