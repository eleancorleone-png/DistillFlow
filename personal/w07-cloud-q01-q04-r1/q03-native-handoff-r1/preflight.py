"""Q03 return-to-Windows drift audit. Stdlib only. Never starts ETW, launches,
authorizes, reads private objects, or turns cloud results into original proof.
python -I -B preflight.py FILE|RT [--template|--compare|--platform] or --test.
--compare takes one bounded plan from stdin. Never provide keys, ETLs or paths.
"""
import json,sys,re,hashlib,copy,struct
from pathlib import Path
PINS={
 'FILE':(49155635471,151212396475,'1d5c3f00c8b4417b8e27308567cd013f46dad555df1c7b014932c2e1008f8b06','1f72b86b16c20f840f95fe2a936a7bac5a620061','36E49D9FF841B350799D85090EB5CC4D0F578AD1D9E04ABD13C651FFD40AE11E','DF_Q03_FILE_ACROSS_STOP_R2_RESULT'),
 'RT':(49156248948,151214373028,'c7fe8103b14cf9892e198077da56ef9ced0c6e9a965192e0f50d78eb6157ec3e','bfe009c5f1fe7e3df2522c9f48b77fa1329e2360','A78D744AE10D8A46D360CA0730F4576C2E5E88694F66B824C808C8AA586519D2','DF_Q03_RT_TERMINAL_OBSERVER_RESULT')}
MONITOR='2FC9E6C7EA3DE77B492EB70574255B026B3D9D2FE668581CF53378D81C29D66B'
def sha(x):return hashlib.sha256(x.encode('ascii')).hexdigest()
def need(b,r):
    if not b: raise ValueError(r)
def pairs(xs):
    d=dict(xs); need(len(d)==len(xs),'duplicate');return d
def loads(s):return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda _:need(False,'constant'))
def exact(x,y):return type(x) is type(y) and x==y
def expect(d,**kw):
    for k,v in kw.items():need(exact(d.get(k),v),'field:'+k)
def u(x):return type(x) is int and 0<=x<2**32
def order(*xs):
    need(all(type(x) is int and 0<x<2**63 for x in xs) and all(a<=b for a,b in zip(xs,xs[1:])),'order')
def across(a,b):order(a,b);need(b-a>1,'ambiguous_cross_thread')
def fields(s):
    it=[x.split('=',1) for x in s.split() if '=' in x]
    return pairs([(k,int(v) if re.fullmatch('0|[1-9][0-9]*',v) else v) for k,v in it])
def pinned(lane,x):
    run,job,h,commit,source,tag=PINS[lane]
    expect(x,run=run,job=job)
    need(sha(x['marker'])==h and x['marker'].startswith(tag+' '),'pin')
    d=loads(x['marker'][len(tag)+1:])
    expect(d,sha=commit,run=str(run),source_sha256=source,original_host='not_run',
           cleanup='workdir_absent',qualified=False,code=0,build='passed',original_join='HOLD')
    return d
def assess(lane,d):
    lines=d['diagnostics']
    def one(prefix):
        found=[s for s in lines if s.startswith(prefix)]
        need(len(found)==1,'rows:'+prefix);return found[0]
    def r(prefix):return fields(one(prefix))
    file=lane=='FILE'
    a,b=(r('baseline '),r('terminal ')) if file else (r('query '),r('stop_props '))
    z=r('stop_mode=')
    expect(r('register='),register=0);expect(r('start='),start=0);expect(r('write='),write=0)
    expect(r('stop='),stop=0,unregister=0)
    for k in ['events_lost','file_lost','rt_lost']:
        need(u(a[k]) and u(b[k]) and a[k]==b[k]==z[k]==0,'changed_counters')
    if file:
        expect(d,observer='same_controller',independent_escrow=False,file_positive_loss='not_observed',rt='not_run')
        f=r('flushed ');h=r('pre_stop_gate_');m=r('reopen_ok=');n=r('across_stop_pin=')
        expect(r('flush_filename_slot='),flush_filename_slot=1,nonempty=1,configured_match=1)
        for w in (a,f,b):expect(w,status=0,mode=0x20801,offset=2170,guid_agrees=1,events_lost=0,file_lost=0,rt_lost=0)
        expect(h,pre_stop_gate_or_upstream_failure=0,configured_base_only=1,bytes=32768)
        expect(z,stop_mode=0x20801,buffers=2);expect(m,reopen_ok=1)
        expect(r('process='),process=0,close=0,seen=1,exact=1,header_buffers=2,header_mode=0x20801,header_buffers_lost=0,header_events_lost=0)
        expect(n,across_stop_pin=1,same_file_id=1,sha256_stable=1,checks_eof=2,handles_closed=1,bytes=32768)
        need((a['buffers'],f['buffers'],b['buffers'])==(1,2,2) and re.fullmatch('[0-9a-f]{64}',n['etl_sha256']),'file_bind')
        order(a['qpc_begin'],a['qpc_end'],r('write=')['qpc_end'],f['qpc_begin'],f['qpc_end'],h['qpc_begin'],h['qpc_end'],b['qpc_begin'],b['qpc_end'],m['qpc_begin'],m['qpc_end'],n['qpc_verified'])
        expect(r('file_loss_positive='),consumer_path_only=1,independent_observer=0,independent_escrow=0,file_loss_positive=0)
        return dict(mode=0x20801,pre_stop_attribute_handle=True,post_stop_reopen=True,post_stop_reads=2,bytes=32768,
                    proof_limit='Held identity across STOP, not pre-STOP byte seal, independent escrow, or path consumer handle proof')
    expect(d,observer='same_account_separate_process_waited_thread_and_controller',trusted=False,monitor_sha256=MONITOR,
           callback_exit_proven=False,file='not_run',rt_positive_loss='not_observed',drain='controller_reported_natural_return')
    expect(r('request_mode='),request_mode=256,request_offset=0)
    for w in (a,b):expect(w,code=0,in_mode=0,in_offset=2170,out_mode=0x400100,out_offset=2170,target='empty_slot',strict_fields=0,abi_slot='empty_slot')
    expect(z,stop_mode=0x400100);expect(r('stop='),wait=0,close=0,joined=1,absence_query=4201,absent=1)
    expect(r('callback_wait='),callback_wait=0,process=0,seen=1,exact=1,buffer_callbacks=1)
    expect(r('rt_delta='),rt_delta=0,strict_pair=0,qualified=0)
    expect(r('observed_terminal='),live_before_stop=1,observed_terminal=1,qualified=0,callback_exit_proven=0)
    rows=[fields(l) for l in lines if l.startswith('ordinal=')]
    labels='PROCESS_ENTER EVENT_IN EVENT_OUT BUFFER_IN BUFFER_OUT STOP_ENTER PROCESS_RETURN STOP_RETURN CLOSE_RETURN'.split()
    need(len(rows)==len(labels),'length')
    for i,row in enumerate(rows):expect(row,ordinal=i+1,phase=labels[i],local_status=0)
    x=[w['qpc'] for w in rows]
    q=r('qpc_callback=');s=r('bound_wait=');v=loads(one('observer_raw=').split('=',1)[1])
    expect(s,bound_wait=0,seen_wait=0,stop_signal=1)
    expect(v,controller_exit=0,worker_exit=0,callback_exit_proven=False,trusted=False,consumer_thread=r('bind_tid=')['bind_tid'])
    need(all(u(v[k]) and v[k] for k in ['observer','controller','consumer_thread','frequency']) and v['observer']!=v['controller'],'roles')
    order(*x);order(x[1],q['qpc_callback'],x[2]);order(x[5],q['qpc_stop_begin']);order(q['qpc_return'],x[6])
    order(q['qpc_stop_end'],x[7]);order(s['qpc_ack_seen'],x[5])
    order(v['qpc_bound'],v['qpc_received'],v['qpc_ack'])
    for i,j in [(x[4],s['qpc_signal']),(s['qpc_signal'],v['qpc_received']),(v['qpc_ack'],s['qpc_ack_seen']),
                (q['qpc_stop_begin'],q['qpc_return']),(x[6],q['qpc_stop_end']),
                (q['qpc_stop_end'],v['qpc_observed_stop_notice']),(q['qpc_return'],v['qpc_observed_consumer_thread']),
                (x[8],v['qpc_observed_controller'])]:across(i,j)
    return dict(request_mode=256,output_mode=b['out_mode'],output_offset=b['out_offset'],target=b['target'],
                legacy_strict_fields=False,same_account_observer_waited_thread_and_process=True,process_trace_return='during_STOP',
                proof_limit='Observer signal and wait timestamps are not callback exit, authenticated dual stream, or independent custody')

BASE='host boot attempt generation session lease registered_root controller observer custodian provider challenge exact_input_manifest active_exclusive_etw_slot readback_scope'.split()
EXTRA={'FILE':'etl_object sealed_source_binding private_directory'.split(),
       'RT':'collector process context callback_stream independent_stream'.split()}
REQ={'FILE':dict(mode=0x20801,profile='PRIVATE_E3',max_etl_bytes=2097152,
                 counter='LogBuffersLost',pre_stop_object_pin_required=True),
     'RT':dict(mode=256,requested_offset=0,requested_target=None,strict_readback_mode=256,
               strict_readback_offset=0,strict_readback_target=None,profile='REAL_TIME_EVENT_RECORD',
               counter='RealTimeBuffersLost',natural_drain_required=True)}
MISSING={
'FILE':['Same-run authenticated observer and held ETL with protected path/consumer binding before STOP through seal/readback',
        'Successful single STOP: unsigned LogBuffersLost greater than baseline, header and independent raw reader agree, RealTimeBuffersLost=0'],
'RT':['Unmodified strict readback 0x100, offset 0 and null target; observed 0x400100, offset 2170 and empty slot cannot substitute',
      'Authenticated collector and observer held streams: armed/readback/recheck, exact challenge, callbacks, STOP, natural drain, final close and seal',
      'Successful single STOP: unsigned RealTimeBuffersLost greater than baseline with same-generation corroboration']}
def template(k):
    return dict(schema='q03.original.plan.v1',lane=k,route=REQ[k].copy(),os_build=None,
                native_x64=None,source_sha256=None,monitor_sha256=None,
                bindings={a:None for a in BASE+EXTRA[k]})
def digest(v):
    return type(v) is str and re.fullmatch('[0-9a-f]{64}',v) and v!='0'*64
def compare(k,p):
    t=template(k)
    need(type(p) is dict and set(t)==set(p),'schema')
    expect(p,lane=k,schema=t['schema'])
    need(type(p['route']) is dict and set(p['route'])==set(REQ[k]),'route')
    need(type(p['bindings']) is dict and set(p['bindings'])==set(t['bindings']),'bindings')
    gaps=['route.'+a for a,v in REQ[k].items() if not exact(v,p['route'][a])]
    if not exact(p['os_build'],26100):gaps.append('build_drift_or_unknown')
    if p['native_x64'] is not True:gaps.append('abi_drift_or_unknown')
    if p['source_sha256']!=PINS[k][4].lower():gaps.append('cloud_source_different_or_unknown')
    if p['monitor_sha256']!=(MONITOR.lower() if k=='RT' else None):gaps.append('monitor_source_or_lane')
    ids=[]
    for a,v in p['bindings'].items():
        if not digest(v):gaps.append('missing_or_invalid.'+a)
        else:ids.append(v)
    if len(set(ids))!=len(ids):gaps.append('unscoped_or_repeated_binding')
    return gaps
def get(k):
    # Only the bundled bounded excerpt, never traverse any caller-provided path.
    x=loads(Path(__file__).with_name(k+'.json').read_text('ascii'))
    return x,pinned(k,x)
def verdict(k,plan=None):
    x,d=get(k)
    return dict(lane=k,cloud_run=x['run'],job=x['job'],commit=d['sha'],excerpt_sha256=PINS[k][2],
         evidence='Windows hosted marker excerpt only',cloud=assess(k,d),counter=REQ[k]['counter'],baseline_stop=[0,0],
         plan_differences=compare(k,plan) if plan is not None else 'not_supplied',
         missing_native_evidence=MISSING[k]+['Same attempt, boot, identity and generation; exclusive Q02/FILE/RT resource admission; independent terminal seal and verified raw readback'],
         supplied_claims_verified=False,positive_loss=False,cross_run_join=False,acquire=False,dispatch=False,
         retry=False,decision='HOLD',qualified=False,original_host='not_run')
def tests():
    controls=[]
    def reject(name,f):
        try:f()
        except (ValueError,KeyError):controls.append(name);return
        raise AssertionError(name)
    reject('duplicate JSON',lambda:loads('{"x":1,"x":2}'))
    for k,other in [('FILE','RT'),('RT','FILE')]:
        x,d=get(k)
        assess(k,d)
        reject(k+' cross lane',lambda:pinned(other,x))
        reject(k+' altered excerpt',lambda:pinned(k,dict(x,marker=x['marker']+' ')))
        p=template(k)
        p.update(os_build=26100,native_x64=True,source_sha256=PINS[k][4].lower(),
                 monitor_sha256=MONITOR.lower() if k=='RT' else None)
        p['bindings']={a:sha('synthetic:'+k+':'+a) for a in p['bindings']}
        need(not compare(k,p) and verdict(k,p)['decision']=='HOLD','never promote')
        controls.append(k+' complete synthetic plan still HOLD')
        reject(k+' plan swap',lambda:compare(other,p))
        for section in ('route','bindings'):
            for a in p[section]:
                y=copy.deepcopy(p)
                y[section][a]=False if y[section][a] is None else None
                need(compare(k,y),'unchecked '+a)
                controls.append(k+' '+section+'.'+a)
        y=copy.deepcopy(p);y['bindings']['observer']=p['bindings']['controller']
        need(compare(k,y),'duplicate role');controls.append(k+' role reuse')
        for a,b in ([
          ('configured_match=1','configured_match=0'),('same_file_id=1','same_file_id=0'),('qpc_end=1279381611','qpc_end=1282399633'),
          ('checks_eof=2','checks_eof=1'),('header_buffers_lost=0','header_buffers_lost=1'),('independent_escrow=0','independent_escrow=1')
        ] if k=='FILE' else [
          ('"consumer_thread": 7520','"consumer_thread": 7500'),('2991755797','2991755199'),
          ('"worker_exit": 0','"worker_exit": 1'),('out_mode=4194560','out_mode=256'),('target=empty_slot','target=null'),
          ('phase=PROCESS_RETURN','phase=CLOSE_RETURN'),('live_before_stop=1','live_before_stop=0')
        ]):
            m=copy.deepcopy(d);m['diagnostics']=[v.replace(a,b) for v in d['diagnostics']]
            need(m!=d,'fixture mutation')
            reject(k+' '+a,lambda:assess(k,m))
    return dict(negative_or_no_promotion_controls=len(controls),controls=controls,synthetic=True,qualified=False)
def main(args):
    if args==['--test']:return tests()
    need(1<=len(args)<=2 and args[0] in PINS,'arguments')
    k=args[0]
    if len(args)==1:return verdict(k)
    if args[1]=='--template':return template(k)
    if args[1]=='--platform':
        win=sys.platform=='win32'
        build=sys.getwindowsversion().build if win else None
        return dict(lane=k,local_build=build,process_bits=struct.calcsize('P')*8,
                    build_matches_cloud=win and build==26100,identity_verified=False,decision='HOLD',acquire=False)
    need(args[1]=='--compare','operation')
    raw=sys.stdin.buffer.read(16385);need(len(raw)<=16384,'size')
    p=loads(raw);need(type(p) is dict,'object')
    return verdict(k,p)
if __name__=='__main__':
    try:
        print(json.dumps(main(sys.argv[1:]),sort_keys=True,indent=2))
    except (ValueError,TypeError,KeyError,AttributeError,RecursionError,OSError):
        print('{"decision":"HOLD","acquire":false,"reason":"invalid_or_drifted_input"}')
        raise SystemExit(2)
