import hashlib,json,sqlite3,subprocess,tempfile,sys,os
from pathlib import Path
for f,h in [('durable.py','8b79a281d8b05a353fbf41361e5e428c4349162197b9e12b2cdb54ed97ac5915'),('test_durable_r3.py','8df24e48e625a3a8227afbb56eec1dd51e81e4e99ad33e4ac72c544f3d7b3158'),('interlock.cjs','fcb3bd83e9b0030fba57da5902565acf2953a6bb5db4455f727607235845fbd2')]:
    if hashlib.sha256(Path(f).read_bytes()).hexdigest()!=h: raise RuntimeError(f)
import durable as d
from test_durable_r3 import b,prep,terminal
a=b('Q03_RT','pilot')
events=[prep(a),dict(kind='uncertain',binding=a),terminal(a)]
phases=['EMPTY','RESERVED','UNKNOWN','EMPTY']
reasons=['RESERVATION_FIXTURE_ONLY','READ_BACK_NO_RETRY','RELEASE_FIXTURE_ONLY']
def state(n):
    return dict(phase=phases[n],lease=a if n in (1,2) else None)
def check(p,n):
    con=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)
    try:
        want=[(str(i),d.encoded(events[i]),d.encoded(dict(reason=reasons[i],state=state(i+1),gate=79,retry=False,etw_start=False))) for i in range(n)]
        bindings=[(d.encoded([a[k] for k in ('host','boot','lease','generation')]),)] if n else []
        if con.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:raise ValueError('integrity')
        for q,expected in [('slot',[(1,d.encoded(state(n)))]),('events order by event_id',want),('reservations',bindings)]:
            if con.execute('select * from '+q).fetchall()!=expected:raise ValueError((q,n))
    finally:con.close()
if len(sys.argv)>1:
    _,path,s,cut=sys.argv
    original=d.open_slot
    class Wrapped:
        def __init__(self,p):self.con=original(p)
        def __getattr__(self,n):return getattr(self.con,n)
        def commit(self):
            if not self.con.in_transaction:raise RuntimeError('no tx')
            if cut=='before':os._exit(71)
            self.con.commit()
            os._exit(72)
    d.open_slot=Wrapped
    d.submit(Path(path),s,events[int(s)])
    raise RuntimeError('cut not reached')
rows=[]
for i,event in enumerate(events):
    for after,cut in enumerate(('before','after')):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'slot.db'
            d.initialize(p)
            for j in range(i):d.submit(p,str(j),events[j])
            check(p,i)
            c=subprocess.run([sys.executable,'-B',__file__,str(p),str(i),cut],capture_output=True,timeout=12)
            if c.returncode!=71+after or c.stdout or c.stderr:raise RuntimeError((c.returncode,c.stdout,c.stderr))
            check(p,i+after)
            rows.append([event['kind'],cut,c.returncode,phases[i+after],i+after,int(i+after>0)])
print(json.dumps(dict(checks=rows,scope='offline_sqlite_process_exit',native=False,etw=False,authority=False,rollback_continuity=False)))