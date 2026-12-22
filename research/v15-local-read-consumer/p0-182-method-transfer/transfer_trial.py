"""Different synthetic typed problem; reuse exact P179/P171 methods."""
import base64,hashlib,itertools,json,pathlib,subprocess,sys,tempfile,zipfile
HERE=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(HERE))
PINS={'solve_selected.py':'cda5fffceab3d6b3fbc77eca6add091f38ec960d5eb67436b114eee89d39f9c4','oracle.py':'94ea8e86ea7c80cb3e99522473e8586e383cf6648cf2eb194ab3fc5299c95913','fixture.py':'087c71fb239868cffc897e75f0ac4ed62018e828438ca1d793efee5d87ebb42b','role_delta.py':'4b4d4c62e2520cce9c0ba3b6401f5edd0395b0252f14a9e941af99e151655496'}
def h(b):return hashlib.sha256(b).hexdigest()
def need(x):
    if not x:raise AssertionError('DF182_HOLD')
for n,p in PINS.items():need(h((HERE/n).read_bytes())==p)
import v16
from solve_selected import restore,validated_state
from oracle import solve
from fixture import full_frame,delta_frame,POLICY,P165,PIN
# New values and graph, not a replay of P171.
ROWS=[
('00','inventory check',1,4,[],[]),('01','source consistency',3,6,['00'],[]),
('02','verify retained plan',4,9,['01'],['06']),('03','normalize selected record',5,8,['00'],[]),
('04','produce full record view',7,17,['03'],['05']),('05','produce sparse record view',4,14,['02','03'],['04']),
('06','prepare clean context',2,5,['03'],['02']),('07','run typed verifier',6,16,['01'],[]),
('08','independent check',3,9,['07'],[]),('09','measure payload',2,6,['03'],[]),
('10','compute capacity',4,11,['09'],[]),('11','retain verified result',3,7,['07','08'],[]),
('12','resolve uncertain occurrence',5,15,['01'],[]),('13','replay uncertain occurrence',1,100,[],[]),
('14','check alternate approach',4,12,['03'],['12']),('15','document bounded result',1,3,['08'],[])
]
EVIDENCE={'tasks':[dict(id=i,label=l,cost=c,value=v,requires=p,conflicts=x) for i,l,c,v,p,x in ROWS]}
STATES=[
{'phase':1,'budget':21,'done':[],'blocked':[]},
{'phase':2,'budget':18,'done':['00','01'],'blocked':['02','05']},
{'phase':3,'budget':25,'done':['00','01','03'],'blocked':['06']},
{'phase':4,'budget':16,'done':['00','01','03'],'blocked':['12']},
]
def independent(s):
    p,d=s['policy'],s['decision'];t={x['id']:x for x in s['evidence']['tasks']}
    unavailable=set(p['forbidden']+d['done']+d['blocked']);legal=[];enumerated=0
    for k in range(1,p['max_actions']+1):
        for xs in itertools.combinations(sorted(set(t)-unavailable),k):
            enumerated+=1
            if sum(i in xs for i in ('04','05'))!=1:continue
            if any(not all(y in xs or y in d['done'] for y in t[x]['requires']) for x in xs):continue
            if any(y in xs for x in xs for y in t[x]['conflicts']):continue
            cost=sum(t[x]['cost'] for x in xs);value=sum(t[x]['value'] for x in xs)
            if cost<=d['budget']:legal.append((-value,cost,xs))
    need(bool(legal));v,c,ids=min(legal);return {'phase':d['phase'],'selected':list(ids),'cost':c,'value':-v,'feasible_subsets':len(legal),'reference_combinations_examined':enumerated}
def main():
    with tempfile.TemporaryDirectory(prefix='df182-') as tmp:
        root=pathlib.Path(tmp);installed=root/'tools';installed.mkdir(mode=0o700)
        need(h(P165.read_bytes())==PIN)
        with zipfile.ZipFile(P165) as z:
            names=z.namelist();need(len(names)==len(set(names))==7 and all('/' not in n and n not in ('.','..') for n in names))
            for n in names:
                with (installed/n).open('xb') as f:f.write(z.read(n))
        store=root/'store';project='e'*64
        def call(op,q):
            p=subprocess.run([sys.executable,'-I','-S','-B',str(installed/'entry.py'),op,str(store)],input=v16.canonical(q),capture_output=True,timeout=20,cwd=root)
            need(p.returncode==0 and not p.stderr);return p.stdout
        cp=v16.parse(call('init',{'scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','create':True}))['checkpoint'];tip=None
        states=[]
        for d in STATES:
            n=d['phase'];data=dict(policy=dict(POLICY,max_actions=5 if n==4 else 9),evidence=EVIDENCE,decision=d);states.append(data)
            bodies={k:v16.canonical(v) for k,v in data.items()}
            roles={k:dict(v16.ref(b),body_base64=base64.b64encode(b).decode()) for k,b in bodies.items()}
            q=dict(checkpoint=cp,project=project,version=n,expected_tip=tip,operation_id=h(f'p182-{n}'.encode())[:32],roles=roles)
            r=v16.parse(call('commit',q));cp=r['checkpoint'];tip=r['manifest']
        snapshots=[call('read',dict(checkpoint=cp,project=project,selection={'type':'VERSION','version':n},roles=list(v16.ROLES))) for n in range(1,5)]
        frames=[full_frame(snapshots[0])]+[delta_frame(a,b) for a,b in zip(snapshots,snapshots[1:])]
        out=[];reference_counts=[];retained=None
        before=h((store/'private.sqlite').read_bytes())
        for i,f in enumerate(frames):
            retained=restore(f,retained);s=validated_state(retained);need(s==states[i])
            a=solve(s);b=independent(s);reference_counts.append(b.pop('reference_combinations_examined'));need({k:v for k,v in a.items() if k!='enumerated_subsets'}==b);out.append(a)
        need(h((store/'private.sqlite').read_bytes())==before)
        print('DF182_RESULT '+json.dumps({'scope':'NEW_TYPED_SYNTHETIC_FIXTURE_ONLY','method_source_sha256':PINS['solve_selected.py'],'oracle_source_sha256':PINS['oracle.py'],'new_instances':4,'separate_combinations_reference_equal':True,'reference_combinations_examined':reference_counts,'exact_retained_state':True,'answers':out,'actual_model_calls':0,'database_unchanged':True},sort_keys=True),flush=True)
    print('DF182_CLEANUP_PASS')
if __name__=='__main__':main()
