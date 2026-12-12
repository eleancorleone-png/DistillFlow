"""W07 J2: B2 public KAT -> C3 SQLite primitives. Offline-only HOLD (79).
Stage pinned public_verify.cjs, df6_c3_restart.py and Q04-LocalWitness-Readback-D2.zip
beside this script. Run python3 -I -B j2.py in a private disposable workspace.
This does NOT convert or bless old C3 rows, nor authenticate the test witness.
"""
import hashlib, json, os, sqlite3, subprocess, sys, tempfile, types
from pathlib import Path
from contextlib import closing

HERE = Path(__file__).resolve().parent
sha = lambda raw: hashlib.sha256(raw).hexdigest()
def pinned(name, digest):
    data = (HERE / name).read_bytes()
    if sha(data) != digest:
        raise ValueError(name)
    return data

b2 = pinned('public_verify.cjs','540e3620a1e41f54a1b951427fd404215a1b336995f81b1322248e1f1935ed2c')
pinned('Q04-LocalWitness-Readback-D2.zip','0ccb0455baf80cc0fb055efd714514d2599302122e3499d3b3ff038eabdc08e9')
raw = pinned('df6_c3_restart.py','2d295cd4865a5826a7b513cb8e7fa5e611bd278475110ba487df49b2ba3f7bb6')
c = types.ModuleType('c3')
c.__file__ = str(HERE / 'df6_c3_restart.py')
exec(compile(raw, c.__file__, 'exec'), vars(c))
pack, need = c.d.pack, c.d.need
fixtures = json.JSONDecoder().raw_decode(b2.decode().split('const fixtures = ', 1)[1])[0]
DOMAIN = 'DF6/W07/J2/SYNTHETIC/v1'
SAFE = dict(c.SAFE, authorized=False, consume=False, qualified=False, prior_effect='UNKNOWN')

def kat(lane):
    # Re-encode fixture independently. No signing; use only archived public bytes.
    f = fixtures[lane]
    label = lambda v: sha((lane+' '+v).encode('ascii'))
    chain = []
    for i, slot in enumerate((0,1,2,2)):
        row = ['DF6/W07/B2/TEST_ONLY/v1',lane,i,sha(bytes.fromhex(f['keys'][slot])),
               *map(label, ('host','boot','manifest','object','generation','nonce','attempt')),
               label('challenge '+str(i)),10,30,1,5,label('head'),10+i,'current',False,
               sha(pack(chain[-1])) if i else label('enrollment')]
        chain.append([pack(row).decode(),f['signatures'][i]])
    return pack(chain).decode()

NODE = """const [lane,wire]=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const out=require('./public_verify.cjs').check(lane,wire,13);
console.log(JSON.stringify([out,process.version,process.versions.openssl]));"""

def verified(lane, wire):
    p = subprocess.run(['node','-e',NODE], cwd=HERE, input=pack([lane,wire]),
                       capture_output=True, timeout=6, env={'PATH':os.environ['PATH']})
    need(p.returncode == 0 and not p.stderr)
    out, node, ssl = json.loads(p.stdout)
    if out['reason'] != 'FOUR_TEST_SIGNATURES_VERIFIED_HOLD':
        return out['reason'], None, None
    need(out['checked']==4 and all(out[k] is False for k in
         ('authenticated','authorized','consume','effect','retry','qualified')))
    need(wire == kat(lane))
    rows = [json.loads(body) for body,_ in json.loads(wire)]
    need(all(r[1]==lane and r[4:11]==rows[0][4:11] for r in rows))
    # Lane, boot, object, generation, attempt, intent (= wire digest), domain.
    # Generation stays a full digest. Never map to C3's old fixed integer 7.
    r = rows[0]
    return 'TEST_ONLY', [lane,r[5],r[7],r[8],r[10],sha(wire.encode('ascii')),DOMAIN], [node,ssl]

def inspect(root, req):
    why, binding, _ = verified(req['lane'], req['wire'])
    if binding is None:
        return 'B2_'+why
    if pack(binding) != pack(req['expected']):
        return 'BINDING_MISMATCH'
    current = lambda: [c.d.snapshot_id(p) for p in c.paths(root)]
    if set(root.iterdir()) != set(c.paths(root)) or current()!=req['ids'] or req['ids'][0]==req['ids'][1]:
        return 'IDENTITY_MISMATCH'
    h,w = c.snapshot(root)
    if not 1 <= len(h) <= 3 or len(h)!=len(w):
        return 'PARTIAL'
    observations = [json.loads(row[2])[1] for row in h[1:]]
    if (h,w) != c.chains(binding,observations):
        return 'CHAIN_MISMATCH'
    if pack(w[-1])!=pack(req['head']):
        return 'HEAD_MISMATCH'
    need((h,w)==c.snapshot(root) and current()==req['ids'])
    return ['PENDING','HISTORICAL_ONLY','QUARANTINE'][len(observations)]

def run():
    cases, digests = {}, {}
    for i,lane in enumerate(c.LANES):
        wire = kat(lane)
        why, b, versions = verified(lane,wire)
        need(why=='TEST_ONLY' and b[1:5]!=c.pin(lane)[1:5])
        digests[lane] = b[5]
        cases[lane] = {}
        with tempfile.TemporaryDirectory(prefix='w07-j2-') as temp:
            root = Path(temp)
            p,q = c.paths(root)
            h,w = c.chains(b,['RECORDED','FAILED'])
            c.write(p,0,h[0])
            c.write(q,1,w[0])
            ids = [c.d.snapshot_id(path) for path in (p,q)]

            def check(name,label,head,**changes):
                req = dict(lane=lane,wire=wire,expected=b,ids=ids,head=head)
                req.update(changes)
                child = subprocess.run([sys.executable,'-I','-B',str(HERE/'j2.py'),'read'],
                    input=pack(req),cwd=root,capture_output=True,timeout=12)
                if child.returncode!=79 or child.stderr or json.loads(child.stdout)!=dict(SAFE,label=label):
                    raise RuntimeError(lane,name,child.returncode,child.stdout,child.stderr)
                cases[lane][name]=label

            check('intent','PENDING',w[0])
            c.write(p,0,h[1])
            check('before_witness','PARTIAL',w[0])
            c.write(q,1,w[1])
            need(c.inspect(root,dict(ids=ids,lane=lane,head=w[1]))['label']=='UNAVAILABLE')
            check('sealed','HISTORICAL_ONLY',w[1])
            check('old_head','HEAD_MISMATCH',w[0])
            check('foreign_wire','B2_DOMAIN',w[1],wire=kat(c.LANES[(i+1)%3]))
            for k, name in ((2,'different_object'),(3,'stale_generation'),(4,'different_attempt')):
                wrong = b.copy()
                wrong[k] = '0'*64
                check(name,'BINDING_MISMATCH',w[1],expected=wrong)
            chain = json.loads(wire)
            chain[-1][1]='0'*128
            check('tampered_signature','B2_BAD_SIGNATURE',w[1],wire=pack(chain).decode())
            c.write(p,0,h[2])
            c.write(q,1,w[2])
            check('conflicting_terminal','QUARANTINE',w[2])
            # Synthetic negative only: mutate last witness AND supplied head.
            # Original W07 files are never opened; only disposable fixture DBs.
            forged = (*w[2][:3],'0'*64)
            with closing(sqlite3.connect(q,timeout=0)) as conn:
                conn.execute('UPDATE events SET head=? WHERE n=3',(forged[3],))
                conn.commit()
            check('altered_witness_and_pin','CHAIN_MISMATCH',forged)
    return dict(SAFE,cases=cases,child_readbacks=sum(map(len,cases.values())),
                legacy_c3_inspect_unavailable=len(cases),wire_sha256=digests,
                platform=sys.platform,sqlite=sqlite3.sqlite_version,python=sys.version.split()[0],
                node=versions[0],openssl=versions[1])

if __name__=='__main__':
    if sys.argv[1:]==['read']:
        data = sys.stdin.buffer.read(16385)
        need(len(data)<=16384)
        req = json.loads(data)
        need(data==pack(req))
        result = dict(SAFE,label=inspect(Path.cwd(),req))
    elif len(sys.argv)==1:
        result = run()
    else:
        raise SystemExit(79)
    print(json.dumps(result,sort_keys=True))
    raise SystemExit(79)
