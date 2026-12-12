"""C3 bounded SQLite restart test only. No live input, signing or external roles.
Run python3 -I -B restart.py beside the pinned D2 zip (test exit 79 = HOLD).
D2 reader reused. D1a/D2 schema layout ONLY; never mix these fixture rows
with NC05. Two files in one private test directory are not independent roles.
"""
import hashlib, json, os, sqlite3, subprocess, sys, tempfile, types, zipfile
from contextlib import closing
from pathlib import Path

HERE = Path(__file__).resolve().parent
D2 = HERE / 'Q04-LocalWitness-Readback-D2.zip'
ENTRY = '44536ec2c9af7bb5aaad9505ebe487324233340ac8d0210b3116ed593ff06bb6'
with zipfile.ZipFile(D2) as archive:
    raw = archive.read('readback_d2.py')
if hashlib.sha256(raw).hexdigest() != ENTRY:
    raise ValueError('unverified dependency')
d = types.ModuleType('reader')
d.__file__ = str(HERE / 'readback_d2.py')
exec(compile(raw, 'readback_d2.py', 'exec'), vars(d))
LANES = ('Q01', 'Q03_FILE', 'Q03_RT')
TABLES = (('history', d.HISTORY_DDL), ('events', d.DDL))
SAFE = dict(provider='absent', eligibility=False, retry=False, dispatch=False,
            formal=False, native='not_run', gate=79, status='HOLD_UNKNOWN')


def digest(*args):
    return hashlib.sha256(d.pack(('W07-C3-SYNTHETIC', *args))).hexdigest()


def pin(lane):
    d.need(lane in LANES)
    return [lane, digest(lane,'boot'), digest(lane,'original'), 7,
            digest(lane,'attempt'), digest(lane,'intent')]


def chains(binding, observations):
    d.need(len(observations) <= 2)
    hist, witness = [], []
    h = digest('intent', binding)
    w = digest('witness', binding)
    for n, item in enumerate(['PENDING'] + observations, 1):
        d.need(n == 1 or item in ('FAILED', 'RECORDED'))
        action = ['INTENT','TERMINAL','QUARANTINE'][n-1]
        data = d.pack([binding, item, n]).decode()
        h = digest('history', h, n, action, data)
        hist.append((n, action, data, h))
        w = digest('witness', w, n, action, h)
        witness.append((n, action, h, w))
    return hist, witness


def paths(root):
    return root / 'original.db', root / 'witness.db'


def snapshot(root):
    result = []
    for p, (table, ddl) in zip(paths(root), TABLES):
        data = d.bounded(p, 1024*1024)
        d.need(data[:16] == b'SQLite format 3\x00' and data[18:20] == b'\x01\x01')
        result.append(d.read_rows(data, table, ddl,
            'SELECT * FROM ' + table + ' ORDER BY n LIMIT 4'))
    return tuple(result)


def inspect(root, ref):
    # Closed synthetic files; provider absence *always* prevents authority.
    try:
        d.need(set(root.iterdir()) == set(paths(root)))
        ids = [d.snapshot_id(p) for p in paths(root)]
        d.need(ids == ref['ids'] and ids[0] != ids[1])
        h, w = snapshot(root)
        d.need(1 <= len(h) <= 3 and len(w) == len(h))
        events = [json.loads(row[2])[1] for row in h[1:]]
        d.need((h,w) == chains(pin(ref['lane']), events))
        d.need(d.pack(ref['head']) == d.pack(w[-1]))
        d.need((h,w) == snapshot(root) and ids == [d.snapshot_id(p) for p in paths(root)])
        label = ['PENDING', 'HISTORICAL_ONLY', 'QUARANTINE'][len(events)]
        return dict(SAFE, label=label, lane=ref['lane'],
                    terminal=events[0] if len(events)==1 else None)
    except Exception:
        return dict(SAFE, label='UNAVAILABLE', terminal=None)


def write(p, idx, row):
    table, ddl = TABLES[idx]
    with closing(sqlite3.connect(p, timeout=0)) as conn:
        conn.execute('PRAGMA synchronous=EXTRA')
        conn.execute('BEGIN IMMEDIATE')
        if row[0] == 1:
            conn.execute(ddl)
        conn.execute('INSERT INTO '+table+' VALUES(?,?,?,?)', row)
        conn.commit()


def run():
    counts = {}
    for lane in LANES:
        for first, second in [('RECORDED','FAILED'), ('FAILED','RECORDED')]:
            with tempfile.TemporaryDirectory(prefix='df6-c3-') as folder:
                root = Path(folder)
                h, w = chains(pin(lane), [first, second])
                p, q = paths(root)
                write(p,0,h[0])
                write(q,1,w[0])
                ids = [d.snapshot_id(x) for x in paths(root)]

                def check(label, head, terminal=None, domain=lane):
                    # New interpreter, closed files, independently supplied expected head.
                    request = dict(ids=ids,lane=domain,head=head)
                    proc = subprocess.run([sys.executable,'-I','-B',__file__,'read'],
                        cwd=root,input=d.pack(request), capture_output=True,timeout=8)
                    d.need(proc.returncode==79 and not proc.stderr)
                    r = json.loads(proc.stdout)
                    d.need(r['label']==label and r['terminal']==terminal and
                           all(r.get(k)==v for k,v in SAFE.items()))
                    counts[label] = counts.get(label,0)+1
                check('PENDING',w[0])
                write(p,0,h[1])
                check('UNAVAILABLE',w[0])  # stale witness, missing acknowledgment
                write(q,1,w[1])
                check('UNAVAILABLE',w[0])  # stale out-of-band pin
                check('UNAVAILABLE',w[1],domain=LANES[(LANES.index(lane)+1)%3])
                check('HISTORICAL_ONLY',w[1],first)
                write(p,0,h[2])
                check('UNAVAILABLE',w[1])  # conflict durable before witness catches up
                write(q,1,w[2])
                check('UNAVAILABLE',w[1])
                check('QUARANTINE',w[2])
                d.need(snapshot(root)==(h,w))
                # Move only this disposable synthetic witness. No production file touched.
                q.rename(root/'offline')
                check('UNAVAILABLE',w[2])
                (root/'offline').rename(q)
                check('QUARANTINE',w[2])
                d.need(snapshot(root)==(h,w))
    return dict(SAFE,counts=counts,child_readbacks=sum(counts.values()),
                sqlite=sqlite3.sqlite_version,platform=sys.platform)


if __name__ == '__main__':
    if sys.argv[1:]==['read']:
        report=inspect(Path.cwd(),json.loads(sys.stdin.buffer.read(2048)))
    elif not sys.argv[1:]:
        report=run()
    else:
        raise SystemExit(79)
    print(json.dumps(report,sort_keys=True))
    raise SystemExit(79)
