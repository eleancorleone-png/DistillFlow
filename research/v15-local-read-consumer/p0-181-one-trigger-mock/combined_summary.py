"""One already-authorized audit, both grade and first-failure labels.

Local mock-only witness here. No provider, credential, variable modification,
authorization expansion, or fallback re-dispatch.
"""
import hashlib,pathlib,sys
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
PINS={'grade.py':'2a6c41520993c5154dc404212572a45d60d3b1bfca0b1f48cec5fe6b231d06f8',
      'diagnose.py':'f8e762bfd0d928d69fdea3c063b49a8ed7920d67d1a470271b5e256e8064d79b'}
def need(x):
    if not x:raise ValueError('HOLD_COMBINED_AUDIT')
def h(b):return hashlib.sha256(b).hexdigest()
def combine(root,occurrence,cap):
    for n,pin in PINS.items():need(h((HERE/n).read_bytes())==pin)
    from grade import grade
    from diagnose import diagnose
    g=grade(root,occurrence,cap)
    d=diagnose(root,occurrence,cap)
    need(d['original_quality_unchanged'] is True and d['raw_answers_disclosed'] is False)
    a={(lane,p['phase']):p['status'] for lane,row in g['lanes'].items() for p in row['phases']}
    b={(p['lane'],p['phase']):p['quality'] for p in d['phases']}
    need(len(a)==len(d['phases']) and a==b)
    return {'schema':'DF-P180-COMBINED-AUDIT/1','scope':'INTERNAL_SYNTHETIC_AUDIT_CONSISTENCY_ONLY','grade':g,'diagnostics':d,
            'authority_changed':False,'raw_answers_disclosed':False}
