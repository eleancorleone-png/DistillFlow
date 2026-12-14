#!/usr/bin/env python3
"""Linux test only. Arguments: guard directory, exact pinned at-use C source."""
import hashlib, pathlib, sqlite3, subprocess, sys, tempfile
from contextlib import closing
D = pathlib.Path(__file__).resolve().parent
G, A = [pathlib.Path(p).resolve() for p in sys.argv[1:]]
assert __debug__ and sys.platform.startswith('linux')
assert hashlib.sha256(A.read_bytes()).hexdigest() == '04fba70f23cb23a9f30dadacdcf8a4b66fb4cd7fbf06d0cc800e33aa26c649d5'
with tempfile.TemporaryDirectory() as tmp:
    T = pathlib.Path(tmp)
    # Frozen source is copied to avoid include-path contamination.
    (T/'nc05_at_use_r1.c').write_bytes(A.read_bytes())
    subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-pedantic','-O2',
        '-DNC05_OFFLINE_TEST','-I',str(D/'harness'),'-I',str(G/'harness'),'-I',str(D),
        '-I',str(G),str(G/'nc05_guard_r1.c'),str(T/'nc05_at_use_r1.c'),
        str(D/'harness'/'tail_test.c'),'-l:libsqlite3.so.0','-lcrypto','-o',str(T/'t')],
        check=True, timeout=30)
    for case in range(10):
        home = T/str(case)
        home.mkdir()
        subprocess.run([str(T/'t'),str(case)],cwd=home,timeout=5,check=True)
        with closing(sqlite3.connect((home/'fixture.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
            assert db.execute('SELECT generation, revoked, phase, tick, length(receipt) FROM nc05').fetchall()==[(7,0,'CONSUMED',13,32)]
print("10/10 synthetic guarded SQLite readbacks; no real authority or effects.")
