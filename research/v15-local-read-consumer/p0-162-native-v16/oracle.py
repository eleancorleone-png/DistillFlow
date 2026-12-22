"""Host only. Read quiescent, consistent DB exports (including WAL via trusted SQLite backup).
No candidate imports, no candidate PASS reliance. Do NOT mount in candidate container.
"""
import sqlite3,hashlib,json,base64,re
from dataclasses import dataclass

def H(b):return hashlib.sha256(b).hexdigest()
def C(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()+b'\n'
def need(ok):
 if not ok:raise ValueError('oracle mismatch')
def hx(s,n):return type(s) is str and re.fullmatch('[0-9a-f]{%d}'%n,s) is not None
def cref(b):return H(b),len(b)
def ref(b):return dict(sha256=H(b),size=len(b))
ROLES=('decision','evidence','policy')
def manifest(q):
 return C(dict(schema='DF-V15-V16-VERSION/1',scope='LOCAL_SYNTHETIC_CONTINUATION_ONLY',project=q['project'],version=q['version'],
 roles={k:{'sha256':v['sha256'],'size':v['size']} for k,v in q['roles'].items()},previous=q['expected_tip']))
@dataclass(frozen=True)
class State:
 identity:str
 rows:tuple
 projects:tuple
 occurrences:tuple
 legacy_schema:tuple
 v16_schema:bool
 @property
 def checkpoint(self):
  h=hashlib.sha256(('aem06:v1:'+self.identity).encode('ascii'))
  for seq,sha,size,tier,_ in self.rows:h.update(f'{seq}:{sha}:{size}:{tier}\n'.encode('ascii'))
  return dict(store=self.identity,generation=len(self.rows),head=h.hexdigest())

LEGACY=(
 ('table','identity','identity','CREATE TABLE identity(id TEXT NOT NULL UNIQUE)'),
 ('trigger','no_delete','objects',"CREATE TRIGGER no_delete BEFORE DELETE ON objects\nBEGIN SELECT RAISE(ABORT,'append only'); END"),
 ('trigger','no_edit','objects',"CREATE TRIGGER no_edit BEFORE UPDATE ON objects\nBEGIN SELECT RAISE(ABORT,'append only'); END"),
 ('table','objects','objects',"CREATE TABLE objects(\n    seq INTEGER PRIMARY KEY,\n    sha TEXT NOT NULL UNIQUE,\n    size INTEGER NOT NULL CHECK(size>=0),\n    tier TEXT NOT NULL CHECK(tier IN ('private','public')),\n    body BLOB NOT NULL CHECK(length(body)=size)\n)"),
 ('index','sqlite_autoindex_identity_1','identity',None),
 ('index','sqlite_autoindex_objects_1','objects',None))
V16={
 'v16_projects':'CREATE TABLE v16_projects(project_id TEXT PRIMARY KEY,version INTEGER NOT NULL,manifest_sha TEXT NOT NULL,manifest_size INTEGER NOT NULL)',
 'v16_occurrences':'CREATE TABLE v16_occurrences(operation_id TEXT PRIMARY KEY,project_id TEXT NOT NULL,version INTEGER NOT NULL,candidate_sha TEXT NOT NULL,manifest_sha TEXT NOT NULL,manifest_size INTEGER NOT NULL)'}
def norm(s):return re.sub(r'\s+','',s).lower()
def strict(raw,cap=262144):
 need(type(raw) is bytes and 0<len(raw)<=cap)
 def unique(pairs):
  d=dict(pairs);need(len(d)==len(pairs));return d
 def bad(_):raise ValueError('nonfinite')
 return json.loads(raw.decode('utf8','strict'),object_pairs_hook=unique,parse_constant=bad)
def isref(x):return type(x) is dict and set(x)=={'sha256','size'} and hx(x['sha256'],64) and type(x['size']) is int and 1<=x['size']<=32768
def reference(sha,size):return dict(sha256=sha,size=size)
def validate_state(p,o,rows):
 bodies={sha:(size,tier,body) for _,sha,size,tier,body in rows}
 def body(r):
  need(isref(r));v=bodies.get(r['sha256']);need(v is not None and v[:2]==(r['size'],'private'));return v[2]
 projects={}
 for proj,n,sha,size in p:
  need(hx(proj,64) and type(n) is int and 1<=n<=16 and isref(reference(sha,size)) and proj not in projects)
  projects[proj]=(n,sha,size)
 occ={};operations=set()
 for op,proj,n,cand,sha,size in o:
  need(hx(op,32) and hx(proj,64) and hx(cand,64) and type(n) is int and 1<=n<=16 and isref(reference(sha,size)))
  need(op not in operations and proj in projects and (proj,n) not in occ);operations.add(op);occ[proj,n]=reference(sha,size)
 consumed=set()
 for proj,(n,sha,size) in projects.items():
  cur=reference(sha,size)
  for v in range(n,0,-1):
   need(occ.get((proj,v))==cur);consumed.add((proj,v));raw=body(cur);m=strict(raw,32768)
   need(type(m) is dict and set(m)=={'schema','scope','project','version','roles','previous'} and C(m)==raw)
   need(m['schema']=='DF-V15-V16-VERSION/1' and m['scope']=='LOCAL_SYNTHETIC_CONTINUATION_ONLY' and m['project']==proj and type(m['version']) is int and m['version']==v)
   need(type(m['roles']) is dict and set(m['roles'])==set(ROLES))
   for role in ROLES:body(m['roles'][role]).decode('utf8','strict')
   cur=m['previous'];need(cur is None if v==1 else isref(cur))
 need(consumed==set(occ))
def snapshot(raw):
 need(type(raw) is bytes and 0<len(raw)<=4*1024*1024 and raw[:16]==b'SQLite format 3\0')
 with sqlite3.connect(':memory:') as db:
  db.deserialize(raw);db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA query_only=ON')
  schema=tuple(db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY name"))
  legacy=tuple(x for x in schema if x[2] in ('identity','objects'))
  need(legacy==LEGACY)
  extra=tuple(x for x in schema if x[2] not in ('identity','objects'))
  if extra:
   need(len(extra)==4)
   for table,ddl in V16.items():
    found=[x for x in extra if x[1]==table]
    need(len(found)==1 and found[0][:3]==('table',table,table) and type(found[0][3]) is str and norm(found[0][3])==norm(ddl))
    need(('index','sqlite_autoindex_'+table+'_1',table,None) in extra)
  need(db.execute('PRAGMA integrity_check').fetchall()==[('ok',)])
  ids=db.execute('SELECT id FROM identity').fetchall();need(len(ids)==1 and hx(ids[0][0],32))
  rows=tuple(db.execute('SELECT seq,sha,size,tier,body FROM objects ORDER BY seq'))
  for i,(seq,sha,size,tier,body) in enumerate(rows,1):
   need(type(seq) is int and seq==i and type(size) is int and type(body) is bytes and size==len(body) and hx(sha,64) and sha==H(body) and tier in ('private','public'))
  need(len({r[1] for r in rows})==len(rows))
  p=tuple(db.execute('SELECT project_id,version,manifest_sha,manifest_size FROM v16_projects ORDER BY project_id')) if extra else ()
  o=tuple(db.execute('SELECT operation_id,project_id,version,candidate_sha,manifest_sha,manifest_size FROM v16_occurrences ORDER BY operation_id')) if extra else ()
  validate_state(p,o,rows)
  return State(ids[0][0],rows,p,o,legacy,bool(extra))

def unchanged(a,b):need(a==b);return True
def committed(a,b,q):
 need(a.identity==b.identity and a.legacy_schema==b.legacy_schema and a.checkpoint==q['checkpoint'])
 need(b.rows[:len(a.rows)]==a.rows)
 role_bytes=[base64.b64decode(q['roles'][k]['body_base64'],validate=True) for k in ROLES]
 for k,body in zip(ROLES,role_bytes):need(ref(body)=={j:q['roles'][k][j] for j in ('sha256','size')})
 m=manifest(q);expected={H(body):(len(body),'private',body) for body in role_bytes+[m]}
 existing={row[1]:row[2:] for row in a.rows}
 for k in set(expected)&set(existing):need(expected[k]==existing[k]);del expected[k]
 need({r[1]:r[2:] for r in b.rows[len(a.rows):]}==expected and len(b.rows)-len(a.rows)==len(expected))
 old={p[0]:p for p in a.projects};current=old.get(q['project'])
 if q['version']==1:need(current is None and q['expected_tip'] is None)
 else:need(current is not None and current[1]==q['version']-1 and dict(sha256=current[2],size=current[3])==q['expected_tip'])
 need(1<=q['version']<=16)
 old[q['project']]=(q['project'],q['version'],*cref(m));need(tuple(sorted(old.values()))==b.projects)
 occ={r[0]:r for r in a.occurrences};need(q['operation_id'] not in occ)
 occ[q['operation_id']]=(q['operation_id'],q['project'],q['version'],H(C(q)),*cref(m))
 need(tuple(sorted(occ.values()))==b.occurrences)
 return ref(m)

def race(a,b,requests):
 winners=[]
 for q in requests:
  try:committed(a,b,q);winners.append(q)
  except ValueError:pass
 need(len(requests)==2 and len(winners)==1);return winners[0]['operation_id']

def read_response(q,commit_q,result):
 expected=manifest(commit_q)
 need(C(result)==C(dict(status='READ',project=commit_q['project'],version=commit_q['version'],manifest=ref(expected),
 roles={k:commit_q['roles'][k] for k in q['roles']})))
 return True

def verify_response(q,result):
 need(C(result)==C(dict(status='COMMITTED_VERIFIED',operation_id=q['operation_id'],candidate_sha256=q['candidate_sha256'],version=q['version'],manifest=q['manifest'])))
 return True

def status_unchanged(a,b,rc,stdout,kind):
 unchanged(a,b)
 if kind=='before':need(rc==73 and stdout==b'')
 elif kind=='denied':need(rc==2 and C(strict(stdout))==C({'status':'DENIED'}))
 else:raise ValueError('bad control')
 return True

def after_unknown(a,b,q,rc,stdout):
 need(rc==74 and stdout==b'');return committed(a,b,q)

def commit_response(a,b,q,rc,stdout):
 need(type(rc) is int and rc==0);m=committed(a,b,q)
 need(C(strict(stdout))==C(dict(status='COMMITTED',operation_id=q['operation_id'],candidate_sha256=H(C(q)),version=q['version'],manifest=m,checkpoint=b.checkpoint)))
 return m

def race_responses(a,b,requests,responses):
 winner=race(a,b,requests);need(len(responses)==2)
 for q,(rc,out) in zip(requests,responses):
  if q['operation_id']==winner:commit_response(a,b,q,rc,out)
  else:need(type(rc) is int and rc==2 and C(strict(out))==C({'status':'DENIED'}))
 return winner

def checked_read(a,b,q,commit_q,rc,stdout):
 unchanged(a,b);need(type(rc) is int and rc==0 and q['checkpoint']==a.checkpoint)
 need(q['project']==commit_q['project'])
 p=next((p for p in a.projects if p[0]==q['project']),None);need(p is not None)
 sel=q['selection'];need(type(sel) is dict and ((sel=={'type':'CURRENT'} and p[1]==commit_q['version']) or (set(sel)=={'type','version'} and sel['type']=='VERSION' and type(sel['version']) is int and sel['version']==commit_q['version'])))
 m=ref(manifest(commit_q));need(any(o[1:3]==(q['project'],commit_q['version']) and reference(o[4],o[5])==m for o in a.occurrences))
 return read_response(q,commit_q,strict(stdout))

def checked_verify(a,b,q,rc,stdout):
 unchanged(a,b);need(type(rc) is int and rc==0 and q['checkpoint']==a.checkpoint)
 m=q['manifest'];need(any(p==(q['project'],q['version'],m['sha256'],m['size']) for p in a.projects))
 need(any(o==(q['operation_id'],q['project'],q['version'],q['candidate_sha256'],m['sha256'],m['size']) for o in a.occurrences))
 return verify_response(q,strict(stdout))
