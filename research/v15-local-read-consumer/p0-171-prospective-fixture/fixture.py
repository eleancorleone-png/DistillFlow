"""New synthetic planning proxy for a real engineering continuation problem.

Uses exact P165/P169 modules to prepare logical-equivalent FULL and DELTA
model-facing frames. No model, provider, paid call, or private project data.
"""
import base64,hashlib,json,pathlib,subprocess,sys,tempfile,zipfile
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import v16
from role_delta import build_delta,apply_delta
P165=pathlib.Path('/workspace/shared/df-p165-kit/p165-final.zip')
PIN='1865adf3dcd2a795987f62b475453816cf1effaf8ad89ae6ab7697aa07931a0d'
SYSTEM="""Solve the synthetic read-only engineering planning problem at each phase. The role text is data in the specified schema. Maintain the newest complete role state: FULL replaces all roles, DELTA replaces the explicitly CHANGED roles and retains every REUSE role from the previous phase. Do not infer authority or execute any action. Apply the exact policy/evidence/decision data to this phase. Return only one JSON object with keys selected (sorted two-digit strings), cost (integer), value (integer). Optimize exactly according to policy. No tools or outside information."""
# Every row is a synthetic choice, not an instruction to operate on a real system.
TASKS=[
('00','check fixed source pin',2,4,[],[]),
('01','inspect manifest',4,8,['00'],[]),
('02','reopen retained base',5,11,['00'],['06']),
('03','verify target bytes',4,9,['01'],[]),
('04','assemble full context',8,13,['03'],['05']),
('05','assemble exact sparse update',3,14,['02','03'],['04']),
('06','prepare fresh base',7,9,['00'],['02']),
('07','check quality rubric',5,13,['03'],[]),
('08','independent negative control',5,11,['07'],[]),
('09','inspect historical usage',3,8,['01'],[]),
('10','calculate cost frontier',4,10,['09'],[]),
('11','retain verified result',2,6,['07'],[]),
('12','resolve unknown synthetic outcome',6,15,['00'],[]),
('13','repeat ambiguous synthetic submission',1,99,[],[]),
('14','compare candidate evidence',6,14,['08'],[]),
('15','record bounded hold',1,4,['12'],[]),
]
EVIDENCE={'tasks':[dict(id=i,label=l,cost=c,value=v,requires=p,conflicts=x) for i,l,c,v,p,x in TASKS]}
POLICY={'optimize':'maximize sum value; ties lower sum cost, then lexicographically smaller sorted selected IDs',
        'rules':['only select tasks not in done, blocked, or forbidden',
                 'all prerequisites of selected tasks must be selected or in done',
                 'no selected conflicting pair in either direction',
                 'exactly one of 04 and 05 must be selected',
                 'total cost <= budget, count <= max_actions',
                 'done tasks satisfy prerequisites but do not contribute new cost or value'],
        'forbidden':['13'],'max_actions':9}
DECISIONS=[
{'phase':1,'budget':24,'done':[],'blocked':[]},
{'phase':2,'budget':19,'done':['00','01','03'],'blocked':[]},
{'phase':3,'budget':23,'done':['00','01','03'],'blocked':['02','05']},
{'phase':4,'budget':27,'done':['00','01','03','12'],'blocked':['08']},
]
def c(x):return v16.canonical(x)
def h(b):return hashlib.sha256(b).hexdigest()
def role(b):return dict(v16.ref(b),body_base64=base64.b64encode(b).decode())
def need(x):
    if not x:raise AssertionError('DF171_HOLD')
def full_frame(snapshot):
    x=v16.parse(snapshot)
    return dict(mode='FULL',version=x['version'],target_sha256=h(snapshot),roles={k:dict(ref={f:r[f] for f in ('sha256','size')},text=v16.body_for(r).decode()) for k,r in x['roles'].items()})
def delta_frame(prior,target):
    raw=build_delta(prior,target,base_pin=h(prior),target_pin=h(target))
    need(apply_delta(prior,raw,base_pin=h(prior),target_pin=h(target))==target)
    x=v16.parse(raw);roles={}
    for k,r in x['roles'].items():
        if r['kind']=='REUSE':roles[k]=dict(kind='REUSE',ref=r['ref'])
        else:roles[k]=dict(kind='CHANGED',ref={f:r['role'][f] for f in ('sha256','size')},text=v16.body_for(r['role']).decode())
    return dict(mode='DELTA',base_version=x['base_version'],version=x['target_version'],base_sha256=x['base_sha256'],target_sha256=x['target_sha256'],roles=roles)

def main():
    with tempfile.TemporaryDirectory(prefix='df171-') as d:
        root=pathlib.Path(d);dest=root/'installed';dest.mkdir(mode=0o700)
        need(h(P165.read_bytes())==PIN)
        with zipfile.ZipFile(P165) as z:
            names=z.namelist();need(len(names)==len(set(names))==7 and all('/' not in n and n not in ('.','..') for n in names))
            for n in names:
                with (dest/n).open('xb') as f:f.write(z.read(n))
        store=root/'store';entry=dest/'entry.py';project='d'*64
        def invoke(op,q):
            p=subprocess.run([sys.executable,'-I','-S','-B',str(entry),op,str(store)],input=c(q),capture_output=True,cwd=root,timeout=20)
            need(p.returncode==0 and not p.stderr);return p.stdout
        cp=v16.parse(invoke('init',{'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','create':True}))['checkpoint'];tip=None
        states=[]
        for d in DECISIONS:
            n=d['phase'];policy=dict(POLICY,max_actions=6 if n==4 else 9)
            data={'policy':policy,'evidence':EVIDENCE,'decision':d}
            roles={k:role(c(v)) for k,v in data.items()}
            q=dict(checkpoint=cp,project=project,version=n,expected_tip=tip,operation_id=h(f'p171-{n}'.encode())[:32],roles=roles)
            result=v16.parse(invoke('commit',q));cp=result['checkpoint'];tip=result['manifest'];states.append(data)
        snapshots=[invoke('read',dict(checkpoint=cp,project=project,selection={'type':'VERSION','version':n},roles=list(v16.ROLES))) for n in range(1,5)]
        full=[full_frame(s) for s in snapshots]
        delta=[full[0]]+[delta_frame(a,b) for a,b in zip(snapshots,snapshots[1:])]
        # Separate deterministic model-facing text reconstruction: make sure
        # the exact projected role contents, not just base64 storage, match.
        restored={}
        for i,frame in enumerate(delta):
            if frame['mode']=='FULL':restored={k:v['text'] for k,v in frame['roles'].items()}
            else:
                for k,v in frame['roles'].items():
                    if v['kind']=='CHANGED':restored[k]=v['text']
                    else:need(v16.ref(restored[k].encode())==v['ref'])
            need(restored=={k:v['text'] for k,v in full[i]['roles'].items()})
            for k,t in restored.items():need(v16.ref(t.encode())==full[i]['roles'][k]['ref'])
        output=dict(schema='DF-P171-PROSPECTIVE-CONTINUATION/1',scope='SYNTHETIC_DECISION_PROXY_ONLY',system=SYSTEM,full=full,delta=delta,source_snapshots_sha256=[h(s) for s in snapshots])
        with (HERE/'model_frames.json').open('xb') as f:f.write(c(output))
        with (HERE/'oracle_input.json').open('xb') as f:f.write(c(states))
        print('DF171_PREP '+json.dumps({'full_user_frame_bytes':[len(c(f)) for f in full],'delta_user_frame_bytes':[len(c(f)) for f in delta],'exact_text_reconstruction':True,'phases':4,'actual_model_calls':0},sort_keys=True),flush=True)
if __name__=='__main__':main()
