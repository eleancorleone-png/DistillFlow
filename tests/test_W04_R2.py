"""R2 rejected-batch evidence retention; bounded offline fixtures only."""
import unittest
from dataclasses import replace
import test_W04_R1 as prior
from distillflow.state import State, canonical
from distillflow.lifecycle import Lifecycle, key
from distillflow.meter import Meter

class R2(unittest.TestCase):
    setUp=prior.R1.setUp
    tearDown=prior.R1.tearDown
    grant=prior.R1.grant
    prepare=prior.R1.prepare
    claim=prior.R1.claim
    row=prior.R1.row
    settlement=prior.R1.settlement
    unchanged=prior.R1.unchanged

    def state(self): return self.c._load()
    def assert_effects(self,before):
        after=self.state()
        for k in ('settlements','attempts'): self.assertEqual(before[k],after[k])
        self.assertIsNone(self.m.interval(self.s,'2026-10')['upper'])
        self.assertTrue(self.c.snapshot(self.s)['budget_blocked'])
    def assert_rejected(self,rows):
        history=self.state()['settlement_history']
        for row in rows:
            expected=dict(row,final_segments=sorted(key(*f) for f in row['final_segments']))
            self.assertEqual(history.count(dict(disposition='rejected',record=expected)),1)
    def assert_replays(self,rows):
        before=canonical(self.state()); journal=self.db._db.execute('SELECT COUNT(*) FROM w04_journal').fetchone()
        for batch in (rows,list(reversed(rows))): self.assertEqual(self.m.settle_batch(self.s,batch),['conflict']*len(rows))
        for row in rows: self.assertEqual(self.m.settle(self.s,**row),'conflict')
        self.assertEqual(before,canonical(self.state())); self.assertEqual(journal,self.db._db.execute('SELECT COUNT(*) FROM w04_journal').fetchone())
    def reject(self,rows):
        before=self.state(); self.assertEqual(self.m.settle_batch(self.s,rows),['conflict']*len(rows)); self.assert_effects(before); self.assert_rejected(rows); self.assert_replays(rows)
        return before
    def test_identity_conflict_and_nontrigger_reopen(self):
        self.claim(); self.m.settle(self.s,**self.row('L',1,10))
        rows=[self.row('L',1,11),self.row('M',1,7,'out')]
        for s,p in [(self.s,'2026-10'),(self.q,'other')]: self.m.record_derived(s,p,self.m.interval(s,p)['revision'])
        before=self.reject(rows)
        for k,v in before['period_revisions'].items(): self.assertGreater(self.state()['period_revisions'][k],v); self.assertFalse(self.state()['derived'][k]['valid'])
        self.db.close(); self.db=State(self.path,self.a); self.c=Lifecycle(self.db); self.m=Meter(self.c)
        self.assert_rejected(rows); self.assert_replays(rows)
        alt=self.row('M',1,9,'out'); self.assertEqual(self.m.settle(self.s,**alt),'conflict'); self.assert_effects(before); self.assert_rejected([alt]); self.assert_replays([alt])
    def test_reversed_initial_batch(self):
        self.claim(); self.m.settle(self.s,**self.row('L',1,10)); self.reject([self.row('M',1,7,'out'),self.row('L',1,11)])
        self.assertEqual(self.m.settle(self.s,**self.row('M',1,9,'out')),'conflict')
    def test_coverage_rejection_keeps_nontrigger(self):
        self.claim(); self.m.settle(self.s,**self.row('L',1,10)); before=self.reject([self.row('X',1,5),self.row('M',1,7,'out')]); self.assertIn('coverage_conflict',[c['kind'] for c in self.state()['conflicts']]); self.assertEqual(self.m.settle(self.s,**self.row('M',1,9,'out')),'conflict'); self.assert_effects(before)
    def test_dependency_rejection_keeps_nontrigger(self):
        self.claim(); self.m.settle(self.s,**self.row('L',1,10)); before=self.reject([self.row('C',1,-3,'out',parent=['a','bill','L'],final=False),self.row('M',1,7,'out')]); self.assertIn('dependency_conflict',[c['kind'] for c in self.state()['conflicts']]); self.assertEqual(self.m.settle(self.s,**self.row('M',1,9,'out')),'conflict'); self.assert_effects(before)
    def test_rejected_replay_with_new_member_preserves_new_evidence(self):
        self.claim(); self.m.settle(self.s,**self.row('L',1,10)); old=self.row('L',1,11); self.reject([old]); new=self.row('M',1,7,'out'); self.reject([old,new]); self.assertEqual(self.m.settle(self.s,**self.row('M',1,9,'out')),'conflict')
    def test_invalid_evidence_and_permissions_rollback_entire_batch(self):
        self.claim(); self.claim('two',s=self.q,segments={'in':10}); self.m.settle(self.s,**self.row('L',1,10)); conflict=self.row('L',1,11); other=self.row('M',1,7,'out'); self.unchanged(lambda:self.m.settle_batch(self.s,[conflict,dict(other,source_ref='invalid')]))
        edges=[dict(project='q',attempt='two',segment='in',amount=7)]; finals=[['q','two','in']]; other=dict(other,edges=edges,final_segments=finals); proof={k:v for k,v in other.items() if k!='source_ref'}; proof['final_segments']=[key(*f) for f in finals]; other['source_ref']=self.w.register('settlement',proof)
        self.a.set_grant(self.q,read=True); self.unchanged(lambda:self.m.settle_batch(self.s,[conflict,other])); self.grant(self.q)
        self.a.set_grant(self.s,read=True); self.unchanged(lambda:self.m.settle_batch(self.s,[conflict,self.row('M',1,7,'out')]))
    def test_duplicate_effective_mixed_with_rejected_preserves_disposition(self):
        self.claim(); base=self.row('L',1,10); self.m.settle(self.s,**base); bad=self.row('M',2,7,'out'); before=self.state(); self.assertEqual(self.m.settle_batch(self.s,[base,bad]),['conflict','conflict']); self.assert_effects(before); self.assert_rejected([bad]); snap=canonical(self.state()); self.assertEqual(self.m.settle(self.s,**base),'duplicate'); self.assertEqual(self.m.settle_batch(self.s,[bad,base]),['conflict','conflict']); self.assertEqual(snap,canonical(self.state()))
    def test_exact_preexisting_conflict_without_history_noop(self):
        # Emulate an R1 conflict-only snapshot, without assuming migration.
        self.claim(); row=self.row('L',2,10); self.reject([row]);
        with self.c._mutate(self.s,'cost','test_R1_conflict_only_snapshot') as d: del d['settlement_history']
        self.assert_replays([row]); self.assertNotIn('settlement_history',self.state())
