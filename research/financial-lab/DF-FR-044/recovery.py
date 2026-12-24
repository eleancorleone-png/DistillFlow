from pathlib import Path
import base64, gzip, hashlib, json, os, runpy, sqlite3, sys
import numpy as np

ROOT=Path(__file__).resolve().parent
SRC=ROOT/'restored-fr040'
PINS={'fast.py':'9fc4fa6323b68107b3f6843309183bfb8e4657f1395808e8bd2da8923e08b9d3','first/receipt.json':'f25a4d072a5cf2c7c5adb8da682512236fe41fca267550292194dec3c2dadd41','first/result.json':'39cd5e10d738763df4e1f8d1e6cd1da421c4b479c8dcaabed487cd9c22872761','manifest.json':'1fedd3cb359dce398c2fd5d18ec2ca520668c87731ff50d697ed9ce6876b3e07','parity.json':'b2af246762eb183feb6b4aeebd594f2988d49b7f612c65f2a26a422e16ab62be','parity.py':'9d3542d61a43e1e4bacc9ada8f1329c6024e02a257d317047144a9ed7549994c','scale.py':'8e6b29f881c692cd8dbd148764b319de896b1738a71594518da34f7be2d33a20'}
BARS=517; B=128; WARMUP=5
def enc(x): return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(x): return hashlib.sha256(x).hexdigest()
def need(b,m):
    if not b: raise ValueError(m)
def check_source():
    for name,h in PINS.items():
        need(not (SRC/name).is_symlink() and sha((SRC/name).read_bytes())==h,'SOURCE_PIN')
def restore():
    blob=b''.join((ROOT/f'part{i}').read_bytes() for i in range(1,9))
    need(sha(blob)=='48a4096da798d7a68c88c55e18aaa6849d228ea10d85dce75e0d30b5a7bb1710','ARCHIVE_SHA')
    a=json.loads(blob);raw=gzip.decompress(base64.b64decode(a['data'],validate=True))
    need(sha(raw)=='fd5cccd91a6ef8ee9ceff6f908e721e9cff1e399603b42c55ef0e4c18db20f6f','RAW_SHA')
    j=json.loads(raw);need(set(j['files'])==set(PINS) and j['sha256']==PINS,'FILE_SET')
    data={k:base64.b64decode(j['files'][k],validate=True) for k in PINS}
    need(all(sha(data[k])==PINS[k] for k in data),'FILE_SHA')
    SRC.mkdir(mode=0o700)
    (SRC/'first').mkdir(mode=0o700)
    for k,v in data.items():
        with (SRC/k).open('xb') as f:f.write(v)
    check_source()
def spec():
    check_source(); need(np.__version__=='2.3.5','NUMPY')
    F=runpy.run_path(str(SRC/'fast.py')); m=json.loads((SRC/'manifest.json').read_bytes())
    cases=[]; arrays=[]
    for cand in m['candidates'][:2]:
        need(F['astid'](cand['ast'])==cand['id'],'AST_PIN')
        for seed in range(40000,40004):
            orig=[x for x in m['cases'] if x['candidate']==cand['id'] and x['seed']==seed]
            need(len(orig)==1,'ORIGINAL_CASE')
            rows=F['rows'](seed,BARS); need(rows.shape==(BARS,8),'ROWS')
            q={'original_case_id':orig[0]['case_id'],'candidate':cand['id'],'ast':cand['ast'],'seed':seed,'family':orig[0]['family'],'rows_sha':sha(rows.tobytes(order='C'))}
            q['case_id']=sha(enc(q));cases.append(q);arrays.append(rows)
    need(len(cases)==len({x['case_id'] for x in cases})==8 and len({x['family'] for x in cases})==4,'CASE_PLAN')
    config={'schema':'FR040_CASE_RECOVERY_PROBE_V1','source_pins':PINS,'implementation_sha':sha(Path(__file__).read_bytes()),'numpy':np.__version__,'bars':BARS,'warmup':WARMUP,'block_bars':B,'fields':list(F['FIELDS']),'codec':'little-endian int64, cases then bars then fields in C order','policy':m['policy'],'ordered_cases':cases}
    need(len(config['fields'])==14,'FIELDS')
    return F,config,arrays
def run_batch(F,cs,rows):
    n=len(cs);st=F['state'](n);cl=np.stack([a[:,6] for a in rows]);op=np.stack([a[:,3] for a in rows])
    sig=np.concatenate([F['signals'](q['ast'],cl[k:k+1],op[k:k+1]) for k,q in enumerate(cs)],axis=0)
    out=np.empty((n,BARS,14),dtype='<i8')
    for j in range(BARS):out[:,j,:]=F['step'](st,cl[:,j],sig[:,j])
    need(np.array_equal(st[0],out[:,-1,12]) and np.array_equal(st[1],out[:,-1,13]),'FINAL_STATE')
    return out
def summary(a):
    need(a.shape==(BARS,14) and a.dtype==np.dtype('<i8'),'LEDGER_SHAPE')
    ordered=a[:,2]!=0;filled=a[:,6]>0;partial=filled&(a[:,9]>0);zero=ordered&~filled
    need(np.all(a[:WARMUP,2]==0) and np.all(a[:WARMUP,0]==-1),'WARMUP')
    q={'ledger_sha':sha(a.tobytes(order='C')),'bars':BARS,'valid':BARS-WARMUP,'cash8':int(a[-1,12]),'base_lot':int(a[-1,13]),'orders':int(ordered.sum()),'positive_fills':int(filled.sum()),'partial_cancels':int(partial.sum()),'zero_fill_cancels':int(zero.sum()),'all_cancels':int((ordered&(a[:,9]>0)).sum()),'fee8':int(a[:,8].sum())}
    need(q['orders']==q['positive_fills']+q['zero_fill_cancels'] and q['all_cancels']==q['partial_cancels']+q['zero_fill_cancels'],'COUNTERS')
    return q
def decode(b):
    need(type(b) is bytes and len(b)==BARS*14*8,'LEDGER_LENGTH')
    return np.frombuffer(b,dtype='<i8').reshape(BARS,14)
def connect(path,create=False):
    if create:
        need(not os.path.lexists(path),'DB_EXISTS')
        with Path(path).open('xb'): pass
    else:
        need(path.is_file() and not path.is_symlink(),'DB_MISSING')
    con=sqlite3.connect(path,timeout=10)
    need(con.execute('PRAGMA journal_mode=DELETE').fetchone()[0]=='delete','JOURNAL')
    con.execute('PRAGMA synchronous=FULL')
    if create:
        with con:
            con.execute('CREATE TABLE run (singleton INTEGER PRIMARY KEY CHECK(singleton=1), task TEXT NOT NULL, config BLOB NOT NULL)')
            con.execute('CREATE TABLE cases (id TEXT PRIMARY KEY, task TEXT NOT NULL, ledger BLOB NOT NULL, summary BLOB NOT NULL) WITHOUT ROWID')
    return con
def check_db(con,conf,complete=False):
    need(con.execute('PRAGMA quick_check').fetchall()==[('ok',)],'DB_INTEGRITY')
    task=sha(enc(conf));need(con.execute('SELECT singleton,task,config FROM run').fetchall()==[(1,task,enc(conf))],'TASK_BIND')
    ids={x['case_id'] for x in conf['ordered_cases']};seen={}
    for cid,t,b,s in con.execute('SELECT id, task, ledger, summary FROM cases'):
        need(cid in ids and cid not in seen,'CASE_BIND')
        need(t==task,'CASE_TASK_BIND')
        a=decode(b);need(s==enc(summary(a)),'LEDGER_CHECK')
        seen[cid]=a
    if complete: need(set(seen)==ids,'MISSING_CASE')
    return seen
def result(conf,seen):
    ids=[x['case_id'] for x in conf['ordered_cases']]
    need(set(seen)==set(ids),'MISSING_CASE')
    q=np.stack([seen[cid] for cid in ids],axis=0)
    case=[{'case_id':cid,**summary(a)} for cid,a in zip(ids,q)]
    count_keys=('orders','positive_fills','partial_cancels','zero_fill_cancels','all_cancels','fee8')
    blocks=[{'first_bar':j,'bars':min(B,BARS-j),'sha':sha(q[:,j:j+B,:].tobytes(order='C'))} for j in range(0,BARS,B)]
    return {'task_id':sha(enc(conf)),'cases':case,'blocks':blocks,'total':{k:sum(x[k] for x in case) for k in count_keys},'valid_events':len(case)*(BARS-WARMUP),'warmup_events':len(case)*WARMUP,'ledger_bytes':q.nbytes,'ledger_sha':sha(q.tobytes(order='C'))}
def put(con,task,cid,a):
    con.execute('INSERT INTO cases VALUES(?,?,?,?)',(cid,task,a.tobytes(order='C'),enc(summary(a))))
def dbpath(name):
    need(name and all(p in 'abcdefghijklmnopqrstuvwxyz0123456789-.' for p in name) and name.endswith('.sqlite'),'DB_NAME')
    return ROOT/name
def main():
    mode=sys.argv[1]
    if mode=='restore':restore(); print('RESTORED_SEVEN_FILES');return
    F,conf,rows=spec();task=sha(enc(conf));cases=conf['ordered_cases']
    if mode=='baseline':
        a=run_batch(F,cases,rows);q=result(conf,{c['case_id']:z for c,z in zip(cases,a)})
        print(enc(q).decode());return
    p=dbpath(sys.argv[2])
    if mode=='start':
        con=connect(p,create=True)
        with con: con.execute('INSERT INTO run VALUES(?,?,?)',(1,task,enc(conf)))
    else:con=connect(p)
    seen=check_db(con,conf,complete=mode=='verify')
    if mode=='verify': print(enc(result(conf,seen)).decode());return
    if mode=='abort-uncommitted':
        q=next(q for q in cases if q['case_id'] not in seen);i=cases.index(q)
        con.execute('BEGIN IMMEDIATE');put(con,task,q['case_id'],run_batch(F,[q],[rows[i]])[0])
        print('UNCOMMITTED_CASE '+q['case_id'],flush=True);os._exit(76)
    need(mode in ('start','resume'),'MODE')
    limit=int(sys.argv[3]) if mode=='start' else len(cases)
    need(0<=limit<=len(cases),'LIMIT'); computed=[]
    for i,q in enumerate(cases):
        if q['case_id'] in seen:continue
        if len(computed)>=limit: break
        a=run_batch(F,[q],[rows[i]])[0]
        with con: put(con,task,q['case_id'],a)
        computed.append(q['case_id'])
    after=check_db(con,conf); print(enc({'task_id':task,'previous_count':len(seen),'computed_count':len(computed),'computed_ids':computed,'after_count':len(after)}).decode(),flush=True)
    if mode=='start':con.close();sys.exit(75)
    con.close()
if __name__=='__main__':
    try:main()
    except Exception as e: print(type(e).__name__+':'+str(e),file=sys.stderr);sys.exit(2)
