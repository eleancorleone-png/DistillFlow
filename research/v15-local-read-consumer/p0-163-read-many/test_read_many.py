"""Same-task paired read benchmark; only deterministic synthetic texts."""
import base64, hashlib, json, os, pathlib, statistics, subprocess, sys, tempfile, time
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from storage import Store
import v16

def need(ok):
    if not ok: raise RuntimeError("DF163_ASSERTION")
def raw(o):return v16.canonical(o)
def sha(b):return hashlib.sha256(b).hexdigest()
def call(argv,stdin,expected=0):
    start=time.perf_counter_ns()
    p=subprocess.run([sys.executable,'-I','-S','-B',str(HERE/argv[0]),*argv[1:]],input=stdin,capture_output=True,timeout=30)
    elapsed=time.perf_counter_ns()-start
    need(p.returncode==expected and not p.stderr)
    if expected==2:need(v16.parse(p.stdout)=={'status':'DENIED'})
    return p.stdout,elapsed
def role(name,n,size):
    prefix=f"{name} version {n:02d} synthetic continuation record. ".encode()
    body=(prefix*((size+len(prefix)-1)//len(prefix)))[:size]
    return dict(v16.ref(body),body_base64=base64.b64encode(body).decode())
def main():
    need(os.geteuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    with tempfile.TemporaryDirectory(prefix='df163-') as tmp:
        store=Store.create(pathlib.Path(tmp)/'store'); project='a'*64; tip=None
        manifests={}
        for n in range(1,17):
            q=dict(checkpoint=store.checkpoint(),project=project,version=n,expected_tip=tip,
                   operation_id=sha(f"p163-{n}".encode())[:32],
                   roles={k:role(k,n,size) for k,size in [('decision',1800),('evidence',8192),('policy',600)]})
            response,_=call(['v16_cli.py','commit',str(store.root)],raw(q))
            tip=v16.parse(response)['manifest'];manifests[n]=tip
        pin=store.checkpoint(); db=store.file; before=sha(db.read_bytes())
        selections=[{'selection':{'type':'VERSION','version':1},'roles':['decision']},
                    {'selection':{'type':'VERSION','version':8},'roles':['evidence','policy']},
                    {'selection':{'type':'CURRENT'},'roles':['decision','policy']}]
        sizes={'decision':1800,'evidence':8192,'policy':600}
        expected=[dict(status='READ',project=project,version=n,manifest=manifests[n],roles={k:role(k,n,sizes[k]) for k in s['roles']}) for n,s in zip((1,8,16),selections)]
        query={'checkpoint':pin,'project':project,'selections':selections}
        separate=[raw({'checkpoint':pin,'project':project,**s}) for s in selections]
        merged=raw(query)
        pairs=[]; baseline_bytes=None; batch_bytes=None; selected_equal=None
        def baseline():
            results=[call(['v16_cli.py','read',str(store.root)],x) for x in separate]
            return [v16.parse(x[0]) for x in results], sum(len(x[0]) for x in results), sum(x[1] for x in results)
        def batch():
            body,t=call(['read_many.py',str(store.root)],merged)
            obj=v16.parse(body);need(obj['status']=='READ_MANY')
            return obj['results'],len(body),t
        # Alternating order controls first-run bias; same exact selection and pinned store.
        for i in range(9):
            if i%2: b=batch();a=baseline()
            else:a=baseline();b=batch()
            need(a[0]==b[0]==expected); selected_equal=True
            need([set(x['roles']) for x in a[0]]==[set(x['roles']) for x in selections])
            baseline_bytes=sum(map(len,separate))+a[1];batch_bytes=len(merged)+b[1]
            pairs.append([a[2],b[2]])
        bad=[dict(query,checkpoint=dict(pin,head='0'*64)),dict(query,project='b'*64),
             dict(query,selections=[selections[0],selections[0]]),
             dict(query,selections=[{'selection':{'type':'VERSION','version':17},'roles':['policy']}]),
             dict(query,selections=[{'selection':{'type':'VERSION','version':1},'roles':['policy','policy']}]),
             dict(query,selections=[{'selection':{'type':'CURRENT'},'roles':['unknown']}]),
             dict(query,selections=selections+[{'selection':{'type':'VERSION','version':16},'roles':['policy']}]),
             dict(query,selections=[{'selection':{'type':'VERSION','version':n},'roles':list(v16.ROLES)} for n in range(1,4)])]
        for x in bad:call(['read_many.py',str(store.root)],raw(x),2)
        call(['read_many.py',str(store.root)],b'{"project":"a","project":"b"}',2)
        need(sha(db.read_bytes())==before and store.checkpoint()==pin)
        # Separate capacity control: eight maximum-size UTF-8 selected role bodies.
        cap=Store.create(pathlib.Path(tmp)/'capacity');tip2=None
        for n in range(1,5):
            q=dict(checkpoint=cap.checkpoint(),project=project,version=n,expected_tip=tip2,operation_id=sha(f'capacity-{n}'.encode())[:32],roles={k:role(k,n,32768) for k in v16.ROLES})
            reply,_=call(['v16_cli.py','commit',str(cap.root)],raw(q));tip2=v16.parse(reply)['manifest']
        cap_pin=cap.checkpoint();cap_hash=sha(cap.file.read_bytes())
        cap_selections=[{'selection':{'type':'VERSION','version':n},'roles':['decision','evidence']} for n in range(1,5)]
        cap_query=dict(checkpoint=cap_pin,project=project,selections=cap_selections)
        cap_body,_=call(['read_many.py',str(cap.root)],raw(cap_query))
        cap_results=v16.parse(cap_body)['results']
        need(len(cap_results)==4 and len(cap_body)<=393216)
        for n,x in enumerate(cap_results,1):need(x['roles']=={k:role(k,n,32768) for k in ('decision','evidence')})
        need(sha(cap.file.read_bytes())==cap_hash and cap.checkpoint()==cap_pin)
        result={'capacity_positive_max_roles':8,'capacity_body_bytes_each':32768,'capacity_output_bytes':len(cap_body),'schema':'DF-P163/1','scope':'LOCAL_SYNTHETIC_CONTINUATION_ONLY','versions':16,'selections':3,
                'selected_roles':5,'same_exact_results':selected_equal,'paired_runs':len(pairs),'negative_controls':len(bad)+1,
                'baseline_calls':3,'batch_calls':1,'baseline_wire_bytes':baseline_bytes,'batch_wire_bytes':batch_bytes,
                'pair_wall_ns':pairs,'baseline_median_ns':int(statistics.median(x[0] for x in pairs)),
                'batch_median_ns':int(statistics.median(x[1] for x in pairs)),'database_unchanged':True}
        print("DF163_RESULT "+json.dumps(result,sort_keys=True,separators=(',',':')),flush=True)
    print("DF163_CLEANUP_PASS",flush=True)
if __name__=='__main__':
    try:main()
    except Exception as exc:
        print("DF163_STOP "+type(exc).__name__,file=sys.stderr);sys.exit(2)
