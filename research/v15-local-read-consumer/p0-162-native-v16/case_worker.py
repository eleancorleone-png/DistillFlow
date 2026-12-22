"""Trusted generic sidecar commands. Never import /work or execute candidate code.
Called as fixed docker exec, only after candidate processes have exited. Pin this
file and the exact legacy storage.py in a read-only /harness bind. No oracle or
hidden expected outcomes belong in that mount.
"""
import json
import os
from pathlib import Path
import sqlite3
import stat
import sys
import tempfile
from contextlib import closing

ROOT=Path('/tmp/store')
CAP=4*1024*1024
H=Path('/harness')

def need(x):
    if not x: raise ValueError('HOLD')

def quiescent():
    # Container must have a fixed long-lived PID1, no other process. A candidate
    # left a child behind => HOLD, not kill/retry an individual unknown process.
    need(os.getuid()!=0 and os.geteuid()==os.getuid() and os.getpid()!=1)
    need({int(p.name) for p in Path('/proc').iterdir() if p.name.isdecimal()}=={1,os.getpid()})

def snapshot(root=ROOT):
    info=root.lstat()
    need(stat.S_ISDIR(info.st_mode) and info.st_uid==os.getuid() and not info.st_mode&0o077)
    names=set(os.listdir(root)); need('private.sqlite' in names and names<={'private.sqlite','private.sqlite-wal','private.sqlite-shm','private.sqlite-journal'})
    for name in names:
        i=(root/name).lstat(); need(stat.S_ISREG(i.st_mode) and i.st_uid==os.getuid() and i.st_nlink==1 and not i.st_mode&0o077 and 0<=i.st_size<=CAP)
    # Quiescence and private mount eliminate ordinary races. Use trusted stdlib
    # only. No query executes candidate-controlled triggers, views, or functions.
    with tempfile.TemporaryDirectory(prefix='df-snapshot-') as temp:
        target=Path(temp)/'snapshot.sqlite'
        with closing(sqlite3.connect((root/'private.sqlite').as_uri()+'?mode=ro',uri=True,timeout=1)) as src, closing(sqlite3.connect(target)) as dst:
            src.execute('PRAGMA trusted_schema=OFF');src.execute('PRAGMA query_only=ON')
            count=src.execute('PRAGMA page_count').fetchone()[0]; size=src.execute('PRAGMA page_size').fetchone()[0]
            need(type(count) is int and type(size) is int and 0<count*size<=CAP)
            src.backup(dst,pages=32,sleep=0.01)
            # Backup of a WAL source can preserve WAL header in :memory: and
            # break the independent oracle's deserialize. Convert the COPY only.
            need(dst.execute('PRAGMA journal_mode=DELETE').fetchone()==('delete',))
        need(0<target.stat().st_size<=CAP)
        with target.open('rb') as stream:out=stream.read(CAP+1)
        need(0<len(out)<=CAP);return out

def main():
    need(len(sys.argv)==2 and sys.argv[1] in ('init','snapshot','quiescent','checkpoint'))
    quiescent();op=sys.argv[1]
    if op=='quiescent': out=b'QUIESCENT\n'
    elif op=='snapshot': out=snapshot()
    else:
        # Exact legacy module pinned separately by trusted host. -I -S -B ensures
        # no cwd import; only explicit /harness added. Do not use lane module.
        sys.path.insert(0,str(H));from storage import Store
        s=Store.create(ROOT) if op=='init' else Store(ROOT);out=json.dumps(s.checkpoint(),sort_keys=True,separators=(',',':')).encode()+b'\n'
    quiescent();sys.stdout.buffer.write(out);sys.stdout.flush()

if __name__=='__main__':
    try:main()
    except Exception:
        # Do not print candidate-derived paths/errors or DB bytes on failure.
        raise SystemExit(2)
