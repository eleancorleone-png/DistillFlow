"""DF-AEM-002-R2 independent regression overlay. Fixed cuts only; no dispatch.

Run with python -B .handoff/checkpoints/DF-AEM-002-R2/independent_cases.py --git-dir ROOT
where ROOT contains the fixture commits and their explicitly referenced historical objects.
Only the simulated *live ref response* and each declared mutation differ from fixed Git reads.
"""
import argparse
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys
import unittest

here = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(here/'model-tools/df-aem-001/r1'), str(here/'governance/prompt-workflow')]
import aem002 as a
import aem002_refresh as refresh
import strategy as st
import check

args=argparse.ArgumentParser(description=__doc__)
args.add_argument('--git-dir', required=True)
args.add_argument('--snapshot-jsonl', help='Optional pinned GitHub response capture as JSONL [url,text-or-null].')
arg,extra=args.parse_known_args()
git=a.git_transport(arg.git_dir)
captured={}
if arg.snapshot_jsonl:
    with open(arg.snapshot_jsonl,encoding='utf-8') as stream:
        captured=dict(map(json.loads,stream))
HEAD='68e95dec205806e216e1f3e67f6db1a2056f82ba'
R49='a561c4428717de3fbe0cfcd6a2f14b1c3d524f82'
BASE49='fcb665ce10bf503e0624ae017a6d399f7c62e610'
D='.handoff/checkpoints/'
AUTH=D+'DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-run-authorization.json'
ACT=D+'DF6-W07-Q03-RT-PERSONAL-ADMISSION-AND-TRIAL-049/integration-receipt.json'
WAIT=D+'DF6-W07-Q03-RT-PERSONAL-PROTECTED-DEPLOYMENT-051/deployment-status.json'
TOOL=D+'DF-AEM-002-R1/integration-receipt.json'
STATE='.handoff/STATE.json'
NEXT='.handoff/NEXT_TASK.json'
HEAD_URL=st.API+'git/ref/heads/'+st.BRANCH
def enc(data): return json.dumps(data,ensure_ascii=False).encode()
@lru_cache(None)
def source(url):
    if url==HEAD_URL: return enc({'object':{'sha':HEAD}})
    if url in captured:
        data=captured[url]
        if data is None: raise FileNotFoundError(url)
        return data.encode()
    return git(url)
def raw(ref,path): return st.RAW+ref+'/'+path

def collect(changes=None,*,historical=False,**kw):
    ref=R49 if historical else HEAD
    targets={raw(ref,path):edit for path,edit in (changes or {}).items()}
    def read(url):
        if url not in targets: return source(url)
        action=targets[url]
        if action is None: raise OSError('isolated read interruption')
        if isinstance(action,bytes): return action
        obj=json.loads(source(url))
        action(obj)
        return enc(obj)
    return a.make_packet(read=read,**({'at':ref,'base':BASE49} if historical else {}),**kw)

def handoff(pack,omit=None):
    docs=pack['other_receipts']+pack['prompt_records']+[r for r in pack['receipt_records'] if r['role']=='current']
    pairs={(r['ref'],r['path']) for r in docs if r['path']!=omit}
    cited=[ref+':'+path for ref,path in sorted(pairs)]
    data=dict(baseline_commit=pack['head'],task_id=pack['current']['task_id'],
        review={'status':'independently_revised','drafter':'alpha','reviewer':'beta','changes':['isolated']},
        facts=[{'status':'verified','refs':[r for r in cited if '-053/integration-receipt.json' in r]}],
        evidence=[{'ref':r,'path':p,'scope':'document'} for r,p in sorted(pairs)],
        next={'status':'wait'},
        decisions=[{'action':'wait','unit':'Q04 Personal','acceptance':'hold','effect':'read_only_review',
                    'blockers':['history'],'refs':cited,'knowledge':'reported'}])
    return check.check(data,pack)

class Cold(unittest.TestCase):
    def test_real_publication_is_not_receipt_reconciliation(self):
        original=json.loads(source(raw(HEAD,refresh.MACHINE)))
        pack=collect()
        self.assertIsNone(refresh.status_packet(pack,HEAD))
        expected={(r['path'],r['task']) for r in original['other_receipts']}
        self.assertEqual(len(expected),2)
        self.assertEqual({(r['path'],r['task']) for r in pack['other_receipts']},expected)
        self.assertEqual(handoff(pack),[])
        self.assertIn('omitted_receipt',handoff(pack,TOOL))

    def test_new_role_label_does_not_hide_scope_conflict(self):
        p=collect({AUTH:lambda d:d.update(profile='DF.OTHER.PERSONAL/1.1')})
        self.assertTrue(p['conflicts'])
        self.assertTrue(refresh.status_packet(p,HEAD))
        self.assertFalse(p['execution_authorized'])
        self.assertEqual(handoff(p),[], 'An RT dispute must not block a Q04 read-only wait.')

    def test_numbers_are_not_boolean_permissions(self):
        p=collect({AUTH:lambda d:d.update(owner_trial_authorized=1)})
        self.assertTrue(p['conflicts'])
        self.assertFalse(p['execution_authorized'])

    def test_alias_and_primary_contradict(self):
        p=collect({AUTH:lambda d:d.update(dispatched=True)})
        self.assertTrue(p['conflicts'])

    def test_parallel_deployment_and_qualification(self):
        for key in ('deployed','independent_qualified','live_dispatch_count'):
            with self.subTest(key=key):
                p=collect({WAIT:lambda d:d['formal'].update({key:1 if key=='live_dispatch_count' else True})})
                self.assertTrue(any(x.get('path')==WAIT and x['severity'] in ('blocking','conflict')
                                      for x in p['diagnostics']))
                self.assertTrue(refresh.status_packet(p,HEAD))

    def test_rebound_current_authorization_id(self):
        p=collect({ACT:lambda d:d['authorization'].update(owner_decision='UNRELATED')},historical=True)
        self.assertTrue(any(d.get('path')==ACT and d['severity'] in ('blocking','conflict') for d in p['diagnostics']))

    def test_newer_revocation_pinned_and_backdated(self):
        sig=lambda b:hashlib.sha256(b).hexdigest()
        issued=source(raw(HEAD,AUTH))
        decision=json.loads(issued)
        path=D+'DEC-REV/owner-revocation.json'
        for stamp,valid in [('2026-12-17T01:45:00+08:00',True),('2026-12-15T03:25:00+08:00',False)]:
            event=enc(dict(task='DEC-REV',decision_id='REVOKE-OD02',authorization_event={
                'decision_id':decision['decision_id'],'profile':decision['profile'],'kind':'revocation',
                'effective_at':stamp,'revoked':True,'previous_sha256':sig(issued)}))
            def apply(view):
                view['owner_trial_authorization'].update(owner_trial_authorized=False,revoked=True,
                    transitions=[dict(path=path,sha256=sig(event))],state='REVOKED')
            p=collect({path:event,STATE:lambda d:apply(d['current_task']),NEXT:lambda d:apply(d['current_w07_personal'])})
            self.assertIs(bool(p['conflicts'] or p['gaps']),not valid)
            self.assertFalse(p['execution_authorized'])

    def test_changed_bytes_do_not_self_clear_pending(self):
        # Simulated read inconsistency even if a compare incorrectly reports no material change.
        p=collect({TOOL:lambda d:d.update(status='RECONCILED',reconciled=True)})
        self.assertTrue(p['gaps'] or p['conflicts'])
        self.assertTrue(refresh.status_packet(p,HEAD))

    def test_unreadable_carried_receipt_not_mistaken_for_empty_set(self):
        p=collect({TOOL:None})
        self.assertTrue(p['gaps'] or p['conflicts'])
        self.assertTrue(refresh.status_packet(p,HEAD))
        self.assertIn('DF-AEM-002',{r['task'] for r in p['other_receipts']})

    def test_actual_r49_actions_and_bounds_rendered(self):
        p=collect(historical=True,mode='full')
        text=a.markdown(p)
        for key in ('model_etw_stop_calls','run_authorization_consumed','dispatch_count','native_agents','new_code','new_tests','paid_calls'):
            self.assertIn(key,text)
        self.assertNotIn('minimum_next',text)
        self.assertNotIn('83.75',text)
        self.assertNotIn('5089b8ff5eba7dddc5a9ea80e503914fd30c8d0e',text)

    def test_nested_advice_excluded_even_on_explicit_read(self):
        marker='DO_NOT_DELIVER_PRIOR_PREFERENCE'
        def edit(x):
            x['work']['recommendation']=marker
            x['authorization']['prior_prompt']=marker
            x['resources']['cold_score']=marker
            x['self']['basis']=[marker]
            x['cold']['interpretation']=marker
            x['failures']=[{'cause':'VISIBLE_FAILURE','next_steps':marker}]
        p=collect({ACT:edit},historical=True,mode='full',expand=[R49+':'+ACT])
        self.assertNotIn(marker,a.wire_json(p))
        self.assertIn('VISIBLE_FAILURE',a.markdown(p))
        compare=collect({ACT:edit},historical=True,mode='compare',expand=[R49+':'+ACT])
        self.assertIn(marker,a.markdown(compare))


    def test_same_id_scope_expansion_cannot_rebind_publication(self):
        p=collect({AUTH:lambda d:d.update(trial_scope='All real runs in Q03 RT')})
        self.assertTrue(p['conflicts'])
        self.assertTrue(refresh.status_packet(p,HEAD))

    def test_declined_nonproduct_review_cannot_remove_r1(self):
        from aem002_pending import obligations
        old=obligations(json.loads(source(raw(HEAD,refresh.MACHINE))))[TOOL]
        path=TOOL.rsplit('/',1)[0]+'/review.json'
        for iv in [{'verified':False},{'note':'no review was performed'},{'status':'REJECT'}]:
            with self.subTest(review=iv):
                proof=enc({'receipt':old,'disposition':'outside_W07',
                           'formal_W07_acceptance_delta':0,'independent_verification':iv})
                def edit(o):
                    pin={'path':path,'sha256':hashlib.sha256(proof).hexdigest()}
                    o['strategy_navigation']['reconciled_receipts']=[dict(old,review=pin)]
                p=collect({STATE:edit,NEXT:edit,path:proof})
                self.assertIn(TOOL,{r['path'] for r in p['receipt_continuity']['pending']})
                self.assertNotIn(TOOL,{r['path'] for r in p['receipt_continuity']['reconciled']})
                self.assertIn('omitted_receipt',handoff(p,TOOL))

    def test_archived_unused_does_not_override_later_bound_dispatch(self):
        # Isolated data only: no real authorization, role, or run.
        sig=lambda b:hashlib.sha256(b).hexdigest()
        issued=source(raw(HEAD,AUTH))
        decision=json.loads(issued)
        keys=[]
        digest=sig(issued)
        def bind(view):
            view['owner_trial_authorization'].update(technical_admission_satisfied=True,
                run_dispatched=True,consumed=True,transitions=keys,state='DISPATCHED')
        edits={STATE:lambda s:bind(s['current_task']),NEXT:lambda n:bind(n['current_w07_personal'])}
        for idx,extra in enumerate([dict(kind='admission',technical_admission_satisfied=True),
                                    dict(kind='dispatch',dispatch_count=1,request_id='pinned')]):
            tid=f'EXEC-{idx}'
            path=D+tid+'/receipt.json'
            event=enc(dict(task=tid,authorization_event={'decision_id':decision['decision_id'],
                'profile':decision['profile'],'effective_at':f'2026-12-17T01:45:0{idx}+08:00',
                'previous_sha256':digest,**extra}))
            edits[path]=event
            digest=sig(event)
            keys.append(dict(path=path,sha256=digest))
        p=collect(edits)
        self.assertFalse(p['gaps'] or p['conflicts'])
        self.assertIs(p['authority_checks']['owner_trial_authorization']['reported']['consumed'],True)
        self.assertNotIn('unused_not_a_dispatch_grant',p['gate_records']['OD02'])
        self.assertIs(p['execution_authorized'],False)

if __name__=='__main__':
    unittest.main(argv=['independent_cases.py',*extra],verbosity=2)
