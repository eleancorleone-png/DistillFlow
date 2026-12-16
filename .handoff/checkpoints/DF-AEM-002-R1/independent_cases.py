"""Independent R1 adversarial tests; pass authorized fixed snapshot transport. No writes."""
import argparse
from functools import lru_cache
import json
import unittest
from aem002 import make_packet,git_transport,Reads
import aem002_evidence as ev
import strategy as st

AT='5dce7a13efa6ce7840764b1238dce6e188ec64de'
BASE='ceb34512d520c2aa677f9ec45544f9c6c8f59a8c'
R49='a561c4428717de3fbe0cfcd6a2f14b1c3d524f82'
R49B='fcb665ce10bf503e0624ae017a6d399f7c62e610'
OD02='.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-048/owner-run-authorization.json'
APATH='.handoff/governance/prompt-generation-policy.md'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--snapshot-jsonl',help='Optional capture of exact immutable GET responses; lines are [url,text-or-null]')
parser.add_argument('--git-dir',help='Optional trusted local git mirror; if both, capture takes precedence')
args,test_args=parser.parse_known_args()
if not (args.snapshot_jsonl or args.git_dir):
    parser.error('provide --snapshot-jsonl or --git-dir')
authorised_fixed_fixtures={}
if args.snapshot_jsonl:
    with open(args.snapshot_jsonl,encoding='utf-8') as fp:
        authorised_fixed_fixtures=dict(json.loads(line) for line in fp)
local=git_transport(args.git_dir) if args.git_dir else None
def old(url):
    if url in authorised_fixed_fixtures:
        value=authorised_fixed_fixtures[url]
        if value is None:
            raise FileNotFoundError(url)
        return value.encode('utf-8')
    if local is None:
        raise FileNotFoundError(url)
    return local(url)

@lru_cache(maxsize=2000)
def get(url):
    try:
        return True,old(url)
    except (OSError,ValueError) as exc:
        return False,exc

def read(url):
    ok,x=get(url)
    if ok:
        return x
    raise x

def mutate(**targets):
    def recv(url):
        if url not in targets:
            return read(url)
        f=targets[url]
        if f is None:
            raise OSError('planned independent unavailable')
        return f(read(url))
    return recv

def js_update(fn):
    def update(raw):
        obj=json.loads(raw)
        fn(obj)
        return json.dumps(obj,ensure_ascii=False).encode('utf-8')
    return update

def fetch(head, base=None, **kw):
    return make_packet(at=head,base=base or (R49B if head==R49 else BASE),read=kw.pop('read',read),**kw)

class IndependentCases(unittest.TestCase):
    def test_adversarial_role_names_no_governance_suppression(self):
        self.assertEqual(ev.role_for(APATH, 'governance'),'governance')
        self.assertEqual(ev.role_for('.handoff/checkpoints/unrelated/strategy.py','product_source'),'product_source')
        self.assertEqual(ev.role_for('.handoff/checkpoints/unrelated/execution-prompt.md','contract'),'execution_prompt')
        self.assertEqual(ev.role_for('.handoff/checkpoints/unrelated/draft-runbook.md','product_source'),'draft')

    def test_authority_policy_explicit_and_dedup_at_real_snapshot(self):
        snap=fetch(AT,mode='full')
        keys=[s['key'] for a in snap['original_aliases'] for s in a['sources']]
        self.assertTrue(any(x.endswith(APATH) for x in keys))
        self.assertTrue(any(x.endswith('DF-AGENT-LIFECYCLE-PROMPTS-001.md') for x in keys))
        self.assertFalse(any(s['role'] in ev.STAGED for a in snap['original_aliases'] for s in a['sources']))
        want=next(x for x in keys if x.endswith(APATH))
        full=fetch(AT,mode='brief',expand=(want,))
        self.assertIn(want,full['originals'])
        self.assertLessEqual(len(full['originals']),1)

    def test_same_named_decision_wrong_id_only_affected_claim(self):
        output=fetch(AT,mode='brief',read=mutate(**{
            st.RAW+AT+'/'+OD02:js_update(lambda d:d.update(decision_id='NOT_THE_ACTIVE_OWNER_DECISION'))}))
        self.assertTrue(any(x.get('path')==OD02 and x.get('severity') in ('conflict','blocking')
                            for x in output['diagnostics']),output['diagnostics'])
        self.assertEqual(output['current']['task_id'],'DF6-W07-Q04-PERSONAL-PROTECTED-RECEIPT-INTEGRATION-053')
        self.assertFalse(output['execution_authorized'])
        self.assertTrue(any(r.get('assessment')=='source_bound_report' and '053' in (r.get('task') or '') for r in output['receipts']))

    def test_diff_state_mirrors_without_touching_historical_f_auth(self):
        def revise(o):
            o['global_state']['baseline']['governance']['current_clause_F']['version']='F.1–F.8'
        state='.handoff/STATE.json'
        p=fetch(AT,mode='brief',read=mutate(**{st.RAW+AT+'/'+state:js_update(revise)}))
        self.assertIn('governance_needs_sync:F',p['conflicts'])
        changes=[x for x in p['diagnostics'] if x['code']=='DERIVED_GOVERNANCE_DRIFT']
        self.assertTrue(changes)
        self.assertTrue(all(x['severity']=='needs_sync' for x in changes))
        self.assertEqual(p['governance']['authorities']['F']['version'],'F.1–F.9')

    def test_private_shape_does_not_transport_source(self):
        reads=Reads(lambda url: self.fail('private path went to transport'))
        self.assertIsNone(reads.public(AT, '.handoff/private/receipt.json','fake',required='required',role='receipt'))
        self.assertEqual(next(iter(reads.manifest.values()))['status'],'withheld')

    def test_linked_r49_facts_do_not_admit_later_product(self):
        p=fetch(R49,mode='full')
        self.assertIn('049',p['current']['task_id'])
        self.assertNotIn('249129c1b57a0bec1e69387924476e08b9c880bb',{x['ref'] for x in p['candidates']})
        self.assertFalse(any('/DF6-W07-Q03-RT-PERSONAL-' in r['path'] and '-050' in r['path'] for r in p['read_manifest']))
        historic=next((r for r in p['receipts'] if (r.get('task') or '').endswith('-043')),None)
        self.assertIsNotNone(historic)
        self.assertTrue(any(r['role']=='contract' and (r.get('status')=='fetched') and r['path'].endswith('personal-rt-coverage-v1.1-proposal.md') for r in p['read_manifest']))
        verified={c['ref'] for c in p['candidates'] if c['commit_status']=='object_verified'}
        self.assertTrue({'2266fe74bccc1ffd87244b91204dafeea5ad5846','b67df3bb75ac4259c9f422bbf28b8ca5d1b59175'}<=verified)
        refs=set((r['ref'],r['path']) for r in p['read_manifest'] if r.get('role')=='product_source' and r['status']=='fetched')
        self.assertIn(('2266fe74bccc1ffd87244b91204dafeea5ad5846','distillflow/personal_rt_coverage.py'),refs)
        self.assertIn(('b67df3bb75ac4259c9f422bbf28b8ca5d1b59175','distillflow/personal_rt_coverage_cli.py'),refs)
        self.assertIn('d845526267ada605163c5dc35695dd691576e949:'+next(r['path'] for r in p['read_manifest'] if r['role']=='contract' and r['path'].endswith('personal-rt-coverage-v1.1-proposal.md')), {x['key'] for a in p['original_aliases'] for x in a['sources']})

    def test_valid_blob_bad_bytes_never_enters_full_originals(self):
        ref='249129c1b57a0bec1e69387924476e08b9c880bb'
        path='distillflow/verify.py'
        url=st.RAW+ref+'/'+path
        p=fetch(AT,mode='full',read=mutate(**{url:lambda x:x+b'\n# checksum breaks\n'}))
        self.assertTrue(any(d.get('path')==path and d['severity']=='conflict' for d in p['diagnostics']))
        self.assertNotIn(ref+':'+path,{x['key'] for a in p['original_aliases'] for x in a['sources']})
        self.assertEqual(p['current']['task_id'],'DF6-W07-Q04-PERSONAL-PROTECTED-RECEIPT-INTEGRATION-053')

    def test_supplemental_stage_failure_preserves_unrelated_receipt(self):
        stpath='.handoff/STATE.json'
        p=fetch(AT,mode='brief',read=mutate(**{st.RAW+AT+'/'+stpath:None}))
        self.assertTrue(any(d.get('path')==stpath and d['severity']=='blocking' for d in p['diagnostics']))
        self.assertTrue(any(r.get('task','') and r['task'].endswith('-053') for r in p['receipts']))
        self.assertFalse(p['execution_authorized'])


    def test_modified_cutoff_contract_cannot_be_passed_to_model_as_adopted_text(self):
        path='.handoff/checkpoints/DF6-W07-PERSONAL-ACCEPTANCE-CONVERGENCE-047/personal-rt-coverage-v1.1-proposal.md'
        p=fetch(R49,mode='full',read=mutate(**{st.RAW+R49+'/'+path:lambda b:b+b'\nNOT_AN_ADOPTED_CLAUSE\n'}))
        self.assertTrue(any('cutoff' in d and path in d for d in p['conflicts']),p['conflicts'])
        self.assertFalse(any('NOT_AN_ADOPTED_CLAUSE' in text for text in p['originals'].values()))

if __name__=='__main__':unittest.main(argv=['independent_aem002_r1.py',*test_args],verbosity=2)
