import hashlib,json,os,resource,shutil,sqlite3,subprocess,sys
from pathlib import Path
root=Path.cwd()
assert os.getuid()==1000 and len(os.sched_getaffinity(0))<=2
assert resource.getrlimit(resource.RLIMIT_AS)[0] <= 1572864*1024
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def run(args,code,err=None):
    x=subprocess.run([sys.executable,'-I','-B','recovery.py']+args,text=True,capture_output=True,timeout=35)
    print(json.dumps({'args':args,'exit':x.returncode,'stderr':x.stderr.strip(),'stdout':x.stdout.strip() if args[0] not in ('baseline','verify') or x.returncode!=0 else '<full JSON retained>'}),flush=True)
    assert x.returncode==code,(args,x.returncode,x.stderr)
    if err is not None:assert x.stderr.strip()==err,(args,x.stderr)
    return json.loads(x.stdout) if code==0 or code==75 else x.stdout.strip()
def save(name,obj):
    with Path(name).open('x') as f:json.dump(obj,f,sort_keys=True,separators=(',',':'))
def mutate(name,sql,arg=()):
    p=Path(name);assert not p.exists();shutil.copyfile('recovery.sqlite',p)
    with sqlite3.connect(p) as con:con.execute(sql,arg)
    return name
base=run(['baseline'],0);save('baseline.json',base)
start=run(['start','recovery.sqlite','3'],75);assert start['previous_count']==0 and start['computed_count']==3 and start['after_count']==3
run(['verify','recovery.sqlite'],2,'ValueError:MISSING_CASE')
abort=run(['abort-uncommitted','recovery.sqlite'],76);assert abort.startswith('UNCOMMITTED_CASE ')
r=run(['resume','recovery.sqlite'],0);assert r['previous_count']==3 and r['computed_count']==5 and r['after_count']==8
assert abort.split()[1] in r['computed_ids']
assert set(start['computed_ids']).isdisjoint(r['computed_ids'])
complete=run(['verify','recovery.sqlite'],0);assert complete==base
save('verified.json',complete)
again=run(['resume','recovery.sqlite'],0);assert again['previous_count']==8 and again['computed_count']==0 and again['after_count']==8
run(['verify',mutate('missing.sqlite','DELETE FROM cases WHERE id=(SELECT id FROM cases LIMIT 1)')],2,'ValueError:MISSING_CASE')
run(['verify',mutate('unknown.sqlite','UPDATE cases SET id=? WHERE id=(SELECT id FROM cases LIMIT 1)',('0'*64,))],2,'ValueError:CASE_BIND')
run(['verify',mutate('wrong-task.sqlite','UPDATE run SET task=?',('0'*64,))],2,'ValueError:TASK_BIND')
run(['verify',mutate('wrong-case-task.sqlite','UPDATE cases SET task=? WHERE id=(SELECT id FROM cases LIMIT 1)',('0'*64,))],2,'ValueError:CASE_TASK_BIND')
p=Path('tampered.sqlite');assert not p.exists();shutil.copyfile('recovery.sqlite',p)
with sqlite3.connect(p) as con:
    cid,b=con.execute('SELECT id,ledger FROM cases LIMIT 1').fetchone(); b=bytearray(b);b[10*14*8+3*8]^=1
    con.execute('UPDATE cases SET ledger=? WHERE id=?',(bytes(b),cid))
run(['verify','tampered.sqlite'],2,'ValueError:LEDGER_CHECK')
p=Path('duplicate.sqlite');assert not p.exists();shutil.copyfile('recovery.sqlite',p)
with sqlite3.connect(p) as con:
    try: con.execute('INSERT INTO cases SELECT * FROM cases LIMIT 1')
    except sqlite3.IntegrityError: print('DUPLICATE_REJECTED_PRIMARY_KEY')
    else:raise AssertionError('duplicate accepted')
assert run(['verify','duplicate.sqlite'],0)==base
save('test-receipt.json',{'environment':'DOT_CLOUD_NOT_ORIGINAL_MACHINE','task_id':base['task_id'],'baseline_equal':True,'start':start,'interrupted_uncommitted_case':abort,'resumed':r,'second_resume':again,'reject':['MISSING_CASE','CASE_BIND','TASK_BIND','CASE_TASK_BIND','LEDGER_CHECK','DUPLICATE_PRIMARY_KEY'],'valid_events':base['valid_events'],'warmup_events':base['warmup_events'],'ledger_bytes':base['ledger_bytes'],'ledger_sha':base['ledger_sha'],'blocks':base['blocks'],'total':base['total'],'recovery_sha':sha(Path('recovery.py')),'baseline_sha':sha(Path('baseline.json')),'verified_sha':sha(Path('verified.json')),'db_sha':sha(Path('recovery.sqlite')),'network_namespace':os.readlink('/proc/self/ns/net'),'uid':os.getuid(),'cpus':sorted(os.sched_getaffinity(0)),'rlimit_as':resource.getrlimit(resource.RLIMIT_AS),'sqlite':sqlite3.sqlite_version})
print('RECEIPT',Path('test-receipt.json').read_text())
