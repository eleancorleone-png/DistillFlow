"""C4 offline rollback boundary. Run python3 -I -B df6_c4.py with pinned C3
and its D2 zip beside this file. All readers exit HOLD (79). The out-of-band
floor is a fixture reference held by a parent process, not trusted authority.
"""
import hashlib, json, sqlite3, subprocess, sys, types
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

here = Path(__file__).resolve().parent
path = here / 'df6_c3_restart.py'
raw = path.read_bytes()
if hashlib.sha256(raw).hexdigest() != '2d295cd4865a5826a7b513cb8e7fa5e611bd278475110ba487df49b2ba3f7bb6':
    raise ValueError('C3 mismatch')
c = types.ModuleType('c3')
c.__file__ = str(path)
exec(compile(raw, str(path), 'exec'), vars(c))
need, pack = c.d.need, c.d.pack
DDL = ('CREATE TABLE floors(n INTEGER PRIMARY KEY, lane TEXT NOT NULL, '
       'head TEXT NOT NULL UNIQUE, chain TEXT NOT NULL UNIQUE) STRICT')


def record(lane, rows, event):
    n = len(rows)+1
    need(event[0] == n and n <= 3)
    prev = rows[-1][-1] if rows else c.digest('C4', c.pin(lane))
    return (n, lane, event[-1], c.digest('C4-floor', prev, lane, n, event))


def advance(file, lane, witness):
    # Compare entire existing prefix before appending. No update, no repair.
    with closing(sqlite3.connect(file, timeout=0)) as db:
        db.execute('PRAGMA synchronous=EXTRA')
        db.execute('BEGIN IMMEDIATE')
        if len(witness)==1:
            db.execute(DDL)
        rows = db.execute('SELECT * FROM floors ORDER BY n LIMIT 4').fetchall()
        need(rows == prefix(lane, witness[:-1]))
        row = record(lane, rows, witness[-1])
        db.execute('INSERT INTO floors VALUES(?,?,?,?)', row)
        db.commit()
        return row


def prefix(lane, witness):
    rows = []
    for event in witness:
        rows.append(record(lane, rows, event))
    return rows


def inspect(base, floor):
    root = base/'candidate'
    anchor = base/'separate'/'floor.db'
    try:
        need(set(anchor.parent.iterdir()) == {anchor})
        need(c.d.snapshot_id(anchor) == floor['aid'])
        a = c.d.bounded(anchor, 1024*1024)
        rows = c.d.read_rows(a, 'floors', DDL, 'SELECT * FROM floors ORDER BY n LIMIT 4')
        need(1 <= len(rows) <= 3 and pack(rows[-1]) == pack(floor['tip']))
        lane = floor['lane']
        _, w = c.snapshot(root)
        need(rows == prefix(lane, w))
        r = c.inspect(root, dict(lane=lane, ids=floor['ids'], head=w[-1]))
        need(r['label'] != 'UNAVAILABLE' and w == c.snapshot(root)[1])
        need(c.d.snapshot_id(anchor) == floor['aid'] and a == c.d.bounded(anchor, 1024*1024))
        need(set(anchor.parent.iterdir()) == {anchor})
        return r
    except Exception:
        return dict(c.SAFE, label='UNAVAILABLE', terminal=None)


def run():
    counts = {}
    for lane in c.LANES:
        with TemporaryDirectory(prefix='w07c4-') as folder:
            base = Path(folder)
            root = base/'candidate'
            root.mkdir()
            anchor = base/'separate'/'floor.db'
            anchor.parent.mkdir()
            p,q = c.paths(root)
            h,w = c.chains(c.pin(lane), ['RECORDED','FAILED'])

            def step(i):
                c.write(p,0,h[i])
                c.write(q,1,w[i])
                tip = advance(anchor,lane,w[:i+1])
                return dict(tip=tip, lane=lane, aid=c.d.snapshot_id(anchor),
                            ids=[c.d.snapshot_id(x) for x in (p,q)])

            def check(case, ref, label):
                child = subprocess.run([sys.executable,'-I','-B',str(Path(__file__).resolve()),'read'],
                    cwd=base, input=pack(ref), capture_output=True, timeout=8)
                need(child.returncode==79 and not child.stderr)
                result=json.loads(child.stdout)
                need(result['label']==label and all(result[k]==v for k,v in c.SAFE.items()))
                need(result['terminal']==('RECORDED' if label=='HISTORICAL_ONLY' else None))
                counts[case]=counts.get(case,0)+1
                return child.stdout

            step(0)
            old=step(1)
            prior=check('prior_cut',old,'HISTORICAL_ONLY')
            saved=[x.read_bytes() for x in (p,q,anchor)]
            latest=step(2)
            check('conflict',latest,'QUARANTINE')
            check('stale_floor',old,'UNAVAILABLE')
            check('absent_floor',{},'UNAVAILABLE')
            final=[x.read_bytes() for x in (p,q,anchor)]
            # Test-only restore of disposable, quiescent DB images, same inodes.
            p.write_bytes(saved[0])
            q.write_bytes(saved[1])
            check('candidate_pair_restored',latest,'UNAVAILABLE')
            check('candidate_and_stale_floor',old,'UNAVAILABLE')
            anchor.write_bytes(saved[2])
            check('all_files_restored_floor_retained',latest,'UNAVAILABLE')
            need([x.read_bytes() for x in (p,q,anchor)] == saved)
            repeated=check('all_files_and_floor_restored',old,'HISTORICAL_ONLY')
            need(repeated==prior)  # indistinguishable; STILL HOLD 79
            p.write_bytes(final[0])
            q.write_bytes(final[1])
            check('stale_anchor',latest,'UNAVAILABLE')
            check('stale_anchor_and_floor',old,'UNAVAILABLE')
            anchor.rename(base/'withheld')
            check('absent_anchor',latest,'UNAVAILABLE')
            (base/'withheld').rename(anchor)
            anchor.write_bytes(final[2])
            check('conflict_recovered',latest,'QUARANTINE')
            need([x.read_bytes() for x in (p,q,anchor)] == final)
    return dict(c.SAFE, counts=counts, child_readbacks=sum(counts.values()),
                sqlite=sqlite3.sqlite_version, platform=sys.platform)


if __name__ == '__main__':
    if sys.argv[1:]==['read']:
        out=inspect(Path.cwd(),json.loads(sys.stdin.buffer.read(2048)))
    elif not sys.argv[1:]:
        out=run()
    else:
        raise SystemExit(79)
    print(json.dumps(out,sort_keys=True))
    raise SystemExit(79)
