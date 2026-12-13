"""Hosted-only W one-use durability fixture; never runs original Windows targets."""
import hashlib
import os
from pathlib import Path
import queue
import re
import secrets
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

VERT = 'personal/w07-cloud-mainline-final-r1/q04-vertical-fixture/test_vertical_win.c'
W = '.handoff/model-tools/q04-personal-custody-fixtures-ew-r1/q04_observe33_held_r1.c'
PIN = {VERT: '9cc2d2a415a1f4b45c9188bd2b0745e812d3036f', W: 'a44144defc0fc859a1910a742fd4a71aaf1278bd'}
HEAD = re.compile(rb'Q04_DW (SPEND|READ_AT_USE|POST_READ|CONFIRM) ([0-9a-f]{64}) ([0-9a-f]{48})\r?\n\Z')
HOLD = 'HOLD_SPENT_UNKNOWN_NO_REPLAY'
C = r'''
static BYTE dw_scope[32], dw_id[24];
int df_q04_w_durable_gateway(const char *stage) {
    unsigned i; char reply[16];
    printf("Q04_DW %s ",stage);
    for(i=0;i<32;i++) printf("%02x",(unsigned)dw_scope[i]);
    printf(" ");
    for(i=0;i<24;i++) printf("%02x",(unsigned)dw_id[i]);
    printf("\n");
    if(fflush(stdout)!=0) return 0;
    return fgets(reply,sizeof(reply),stdin)!=NULL && !strcmp(reply,"OK\n");
}
'''

def change(source, before, after):
    if source.count(before) != 1:
        raise RuntimeError('pinned native source shape did not match')
    return source.replace(before, after)

def checked(repo, rel):
    data = (repo/rel).read_bytes()
    tag = hashlib.sha1(f'blob {len(data)}\0'.encode() + data).hexdigest()
    if tag != PIN[rel]:
        raise RuntimeError('frozen source blob mismatch')
    return data.decode('ascii')

def prepare(repo, out):
    v, w = checked(repo, VERT), checked(repo, W)
    v = change(v, '#include "../q04-overlapped-native/test_overlapped_win.c"',
                 '#include "test_overlapped_win.c"')
    v = change(v, '#include "q04_k_capture_one_r1.h"',
                 '#include "q04_k_capture_one_r1.h"\n' + C)
    v = change(v, '    memcpy(run.k.scope_sha256,f->pin.scope_sha256,32);',
                 '    memcpy(run.k.scope_sha256,f->pin.scope_sha256,32);\n'
                 '    memcpy(dw_scope,run.k.scope_sha256,32);')
    v = change(v, '    memcpy(out,&run.w,sizeof(*out));',
                 '    memcpy(dw_id,&run.w.expected.volume,8);\n'
                 '    memcpy(dw_id+8,run.w.expected.id,16);\n'
                 '    if(!df_q04_w_durable_gateway("SPEND")) return 0;\n'
                 '    memcpy(out,&run.w,sizeof(*out));')
    v = change(v, 'same_file(run.seal,lease->original);',
                 'same_file(run.seal,lease->original) && df_q04_w_durable_gateway("CONFIRM");')
    w = change(w, '    BOOL ok=ReadFile(h,raw,READ_CAP,&count,NULL); /* Exactly one read, never retry. */',
                 '    BOOL ok;\n'
                 '    if(!df_q04_w_durable_gateway("READ_AT_USE")) { *got=0; return 0; }\n'
                 '    ok=ReadFile(h,raw,READ_CAP,&count,NULL);\n'
                 '    if(ok && count==SOURCE_BYTES) {\n'
                 '        puts("Q04_DW_NATIVE_W_READ"); fflush(stdout);\n'
                 '        if(!df_q04_w_durable_gateway("POST_READ")) {\n'
                 '            SecureZeroMemory(raw, READ_CAP); *got=0; return 0;\n'
                 '        }\n'
                 '    }')
    out.mkdir(parents=True,exist_ok=True)
    for name, data in [('test_vertical_durable_win.c',v),('q04_observe33_held_r1.c',w)]:
        with (out/name).open('xb') as f:
            f.write(data.encode('ascii'))

DDL = '''CREATE TABLE event(n INTEGER PRIMARY KEY, phase TEXT NOT NULL UNIQUE,
       attempt TEXT NOT NULL, scope TEXT NOT NULL, object_id TEXT NOT NULL) STRICT'''

def connect(path, write):
    d = sqlite3.connect(path.as_uri()+('?mode=rw' if write else '?mode=ro'), uri=True,
                        timeout=3, isolation_level=None)
    if write:
        d.execute('PRAGMA synchronous=EXTRA')
    else:
        d.execute('PRAGMA query_only=ON')
    if d.execute('PRAGMA journal_mode').fetchone() != ('delete',):
        d.close()
        raise RuntimeError('wrong journal mode')
    return d

def setup(path):
    with path.open('xb'):
        pass
    d = connect(path,True)
    d.execute(DDL)
    return d

def rows(db):
    return db.execute('SELECT phase,attempt,scope,object_id FROM event ORDER BY n').fetchall()

def is_fresh(db):
    # The same admission predicate is exercised by the new reconciler.
    return not rows(db)

def add(db, phase, key):
    db.execute('INSERT INTO event(phase,attempt,scope,object_id) VALUES (?,?,?,?)', (phase,*key))

def reconcile(path, key):
    d=connect(path,False)
    try:
        d.execute('BEGIN')
        # No launch path on either branch. A missing/mutated ledger stays HOLD.
        if not is_fresh(d) and rows(d)==[('SPENT',*key)]:
            return HOLD + ' ADMISSION=DENY_DURABLE_SPENT'
        return 'HOLD_RECONCILIATION_UNVERIFIED'
    finally:
        d.close()

class Board:
    def __init__(self, db, case):
        self.db, self.case = db, case
        self.attempt = secrets.token_hex(32)
        self.deadline = time.monotonic() + 15
        self.key = None
        self.calls = []
        self.reads = 0
        self.native_terminal = False
        self.confirmed = False

    def current(self):
        return time.monotonic() < self.deadline and rows(self.db)==[('SPENT',*self.key)]

    def phase(self, stage, scope, obj):
        if not any(c != '0' for c in scope) or not any(c != '0' for c in obj):
            raise RuntimeError('empty native binding')
        k=(self.attempt,scope,obj)
        if stage == 'SPEND' and not self.calls:
            self.calls.append(stage)
            self.key=k
            self.db.execute('BEGIN IMMEDIATE')
            if not is_fresh(self.db) or time.monotonic()>=self.deadline:
                raise RuntimeError('case not fresh')
            add(self.db,'SPENT',k)
            self.db.execute('COMMIT')
            if self.case == 'revoke':
                self.db.execute('BEGIN IMMEDIATE')
                add(self.db,'REVOKED',k)
                self.db.execute('COMMIT')
            if self.case == 'crash':
                return None
            return b'OK\n'
        if k!=self.key:
            raise RuntimeError('native binding changed')
        if stage == 'READ_AT_USE' and self.calls==['SPEND']:
            self.calls.append(stage)
            self.db.execute('BEGIN IMMEDIATE')
            if not self.current():
                self.db.execute('ROLLBACK')
                return b'HOLD\n'
            # Serialize only transitions of this fixture database, not OS effects.
            return b'OK\n'
        if stage == 'POST_READ' and self.calls==['SPEND','READ_AT_USE']:
            if self.reads!=1 or not self.db.in_transaction or not self.current():
                raise RuntimeError('wrong read-before-receipt observation')
            self.calls.append(stage)
            if self.case == 'after_read':
                return None  # Stop only this fixture after real ReadFile and before CONFIRM.
            return b'OK\n'
        if stage == 'CONFIRM' and self.calls==['SPEND','READ_AT_USE','POST_READ']:
            self.calls.append(stage)
            if self.reads!=1 or not self.db.in_transaction or not self.current():
                return b'HOLD\n'
            self.confirmed=True
            return b'OK\n'
        raise RuntimeError('repeated or unexpected native phase')

def execute(board, exe, scratch):
    env={k:os.environ[k] for k in ('SystemRoot','WINDIR') if k in os.environ}
    env.update(TEMP=str(scratch),TMP=str(scratch))
    p=subprocess.Popen([str(exe)],cwd=exe.parent,env=env,stdin=subprocess.PIPE,
                       stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
    q=queue.SimpleQueue()
    def trace():
        while True:
            line=p.stdout.readline(2049)
            if not line or len(line)>2048:
                q.put(None)
                return
            q.put(line)
    t=threading.Thread(target=trace,daemon=True)
    t.start()
    try:
        while True:
            remaining=board.deadline-time.monotonic()
            if remaining<=0:
                raise TimeoutError('bounded fixture stop')
            line=q.get(timeout=remaining)
            if line is None:
                break
            m=HEAD.fullmatch(line)
            if m:
                reply=board.phase(*(x.decode('ascii') for x in m.groups()))
                if reply is None:
                    p.kill()  # Test child created by this controller only.
                    break
                p.stdin.write(reply)
                p.stdin.flush()
            elif line.rstrip(b'\r\n')==b'Q04_DW_NATIVE_W_READ':
                if board.calls!=['SPEND','READ_AT_USE'] or not board.db.in_transaction:
                    raise RuntimeError('native read outside the fixture lease')
                board.reads+=1
            elif line.startswith(b'Q04_VERTICAL_PASS '):
                if board.native_terminal or not board.confirmed:
                    raise RuntimeError('invalid native terminal observation')
                board.native_terminal=True
        code=p.wait(timeout=3)
        if board.case=='pass':
            if (code!=0 or not board.native_terminal or not board.confirmed or board.reads!=1
                    or not board.db.in_transaction or not board.current()):
                raise RuntimeError('native W did not prove the full terminal')
            add(board.db,'TERMINAL',board.key)
            board.db.execute('COMMIT')
        elif (code==0 or board.native_terminal or board.confirmed or
              board.reads!=(1 if board.case=='after_read' else 0)):
            raise RuntimeError('negative fixture exceeded the observed read or publication boundary')
    finally:
        if board.db.in_transaction:
            board.db.execute('ROLLBACK')
        if p.poll() is None:
            p.kill()
            p.wait(timeout=3)
        t.join(timeout=2)
        p.stdout.close()
        p.stdin.close()

def test(exe):
    if os.name!='nt' or exe.name!='q04-vertical-durable.exe' or not exe.is_file():
        raise RuntimeError('requires fixed hosted Windows fixture executable')
    for case in ('pass','after_read'):
        with tempfile.TemporaryDirectory(prefix='df-q04-wread-') as space:
            root=Path(space).resolve()
            path=root/'fixture.db'
            db=setup(path)
            try:
                board=Board(db,case)
                execute(board,exe,root)
                expected={'pass':['SPENT','TERMINAL'],'after_read':['SPENT']}[case]
                if not board.key or rows(db)!=[(e,*board.key) for e in expected]:
                    raise RuntimeError('wrong durable state')
            finally:
                db.close()
            if case=='after_read':
                if board.calls!=['SPEND','READ_AT_USE','POST_READ'] or board.reads!=1:
                    raise RuntimeError('interruption was not after the read and before confirmation')
                before=path.read_bytes()
                one=subprocess.run([sys.executable,'-IB',str(Path(__file__).resolve()),'reconcile',str(path)],
                                   input=('\n'.join(board.key)+'\n').encode('ascii'),
                                   capture_output=True,timeout=5,check=False)
                if (one.returncode!=0 or one.stdout.strip()!=(HOLD+' ADMISSION=DENY_DURABLE_SPENT').encode('ascii') or one.stderr
                        or path.read_bytes()!=before):
                    raise RuntimeError('fresh read-only reconciliation failed')
            print('Q04_W_POSTREAD case=%s native_w_reads=%d state=%s no_w_relaunch=1 production_ports=0' %
                  (case,board.reads,expected[-1] if case=='pass' else HOLD),flush=True)

if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='prepare':
        prepare(Path(sys.argv[2]),Path(sys.argv[3]))
    elif len(sys.argv)==3 and sys.argv[1]=='test':
        test(Path(sys.argv[2]).resolve())
    elif len(sys.argv)==3 and sys.argv[1]=='reconcile':
        data=sys.stdin.buffer.read(180).decode('ascii').split('\n')
        p=Path(sys.argv[2]).resolve()
        if (p.name != 'fixture.db' or not p.parent.name.startswith('df-q04-wread-') or
                len(data)!=4 or data[-1]!='' or
                not all(re.fullmatch('[0-9a-f]{%d}' % n,s) for n,s in zip((64,64,48),data))):
            raise SystemExit(79)
        print(reconcile(p,tuple(data[:3])))
    else:
        raise SystemExit(79)
