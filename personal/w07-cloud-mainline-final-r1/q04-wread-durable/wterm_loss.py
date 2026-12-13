"""Hosted-only Q04 proof ACK loss: actual W scopes, durable receipt, read-only reconcile."""
import hashlib,json,os,re,secrets,sqlite3,subprocess,sys,tempfile
from pathlib import Path

BRIDGE='personal/w07-cloud-mainline-final-r1/q04-wread-durable/wread_durable.py'
BRIDGE_BLOB='756319a160217f745f548c972b7fd5cefe6bf1e6'
FIXED='c69947303dd365ee988ce439d490bdc8f21680bec247508843f5404113e18569'
HOLD='HOLD_READ_ONLY_NO_REPLAY'
PROOF_DDL='CREATE TABLE terminal_proof(id INTEGER PRIMARY KEY CHECK(id=1), body BLOB NOT NULL) STRICT'
ROOT=Path(__file__).resolve().parents[3]

def sha(b): return hashlib.sha256(b).hexdigest()
def canon(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode('ascii')
def hx(s,n=64): return type(s) is str and re.fullmatch('[0-9a-f]{%d}'%n,s) is not None and int(s,16)!=0

def swap(c,x,y):
    if c.count(x)!=1: raise RuntimeError('unexpected frozen source shape')
    return c.replace(x,y)

def body(key,digest):
    a,s,f=key
    if not hx(a) or not hx(s) or not hx(f,48) or digest!=FIXED: raise RuntimeError('invalid proof binding')
    return {'attempt':a,'scope_sha256':sha(bytes.fromhex(s)),
            'held_object_sha256':sha(bytes.fromhex(f)),'actual_w_sha256':digest,
            'w_reads':1,'state':'TERMINAL_FIXTURE_ONLY','production_ports_bound':0}

def persist(board):
    if getattr(board,'raw_sha',None)!=FIXED or not board.confirmed or board.reads!=1:
        raise RuntimeError('missing verified native W digest')
    board.db.execute('INSERT INTO terminal_proof VALUES(1,?)',(canon(body(board.key,board.raw_sha)),))

def legacy(repo):
    data=(repo/BRIDGE).read_bytes()
    if hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()!=BRIDGE_BLOB:
        raise RuntimeError('prior durable broker pin mismatch')
    src=data.decode('ascii')
    src=swap(src,"            elif line.startswith(b'Q04_VERTICAL_PASS '):",
        "            elif line.startswith(b'Q04_DW_NATIVE_DIGEST '):\n"
        "                measured=re.fullmatch(rb'Q04_DW_NATIVE_DIGEST ([0-9a-f]{64})\\r?\\n',line)\n"
        "                digest=measured.group(1).decode('ascii') if measured else ''\n"
        "                if (not board.confirmed or board.reads!=1 or not board.db.in_transaction\n"
        "                        or not board.current() or getattr(board,'raw_sha',None) is not None\n"
        "                        or digest!=FIXED):\n"
        "                    raise RuntimeError('invalid native digest observation')\n"
        "                board.raw_sha=digest\n"
        "            elif line.rstrip(b'\\r\\n')==b'Q04_VERTICAL_PASS real_child_exit0=true k_pr44_raw_eof=33 w_same_object=true independent_cursor=true cleanup=true production_ports=0':")
    src=swap(src,"            add(board.db,'TERMINAL',board.key)\n            board.db.execute('COMMIT')",
        "            add(board.db,'TERMINAL',board.key)\n            persist(board)\n            board.db.execute('COMMIT')")
    m={'__name__':'q04_existing_fixture','__file__':str(repo/BRIDGE),'persist':persist,'FIXED':FIXED}
    exec(compile(src,str(repo/BRIDGE),'exec'),m)
    return m

def prepare(repo,out):
    legacy(repo)['prepare'](repo,out)
    path=out/'test_vertical_durable_win.c'
    src=path.read_bytes().decode('ascii')
    line='    CHECK(!memcmp(out.bytes,sample->original,33) && !memcmp(out.sha256,fixed_sha,32));'
    src=swap(src,line,line+'\n    { unsigned j; printf("Q04_DW_NATIVE_DIGEST ");\n'
                          '      for(j=0;j<32;j++) printf("%02x",(unsigned)out.sha256[j]);\n'
                          '      puts(""); fflush(stdout); }')
    path.write_bytes(src.encode('ascii'))

def path_ok(path):
    return path.name=='fixture.db' and path.parent.name.startswith('df-q04-term-loss-') and path.is_file()

def readback(path,attempt,digest):
    if not path_ok(path) or not hx(attempt) or not hx(digest): return HOLD
    db=None
    try:
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=2,isolation_level=None)
        db.execute('PRAGMA query_only=ON'); db.execute('BEGIN')
        state=db.execute('SELECT phase,attempt,scope,object_id FROM event ORDER BY n LIMIT 3').fetchall()
        if len(state)!=2: return HOLD
        key=state[0][1:]
        if key[0]!=attempt or state!=[('SPENT',*key),('TERMINAL',*key)]: return HOLD
        want=canon(body(key,digest))
        if db.execute('SELECT id,body FROM terminal_proof LIMIT 2').fetchall()!=[(1,want)]: return HOLD
        return want.decode('ascii')
    except (OSError,ValueError,sqlite3.Error,RuntimeError):
        return HOLD
    finally:
        if db is not None: db.close()

def worker(exe,path,attempt,lost):
    if (os.name!='nt' or exe.name!='q04-vertical-durable.exe' or not exe.is_file()
            or path.name!='fixture.db' or not path.parent.name.startswith('df-q04-term-loss-') or not hx(attempt)):
        raise RuntimeError('fixed private hosted fixture only')
    m=legacy(ROOT)
    db=m['setup'](path)
    try:
        db.execute(PROOF_DDL)
        b=m['Board'](db,'pass'); b.attempt=attempt
        m['execute'](b,exe,path.parent)
        encoded=canon(body(b.key,b.raw_sha))
        if (db.in_transaction or m['rows'](db)!=[('SPENT',*b.key),('TERMINAL',*b.key)]
                or db.execute('SELECT id,body FROM terminal_proof LIMIT 2').fetchall()!=[(1,encoded)]):
            raise RuntimeError('terminal was not committed with exact proof')
    finally:
        db.close()
    if lost:
        os._exit(86)  # Deliberately close the test caller transport with no proof.
    sys.stdout.buffer.write(encoded+b'\n'); sys.stdout.buffer.flush()


def ask(path,a,d):
    p=subprocess.run([sys.executable,'-IB',str(Path(__file__).resolve()),'readback',str(path),a,d],
        capture_output=True,timeout=5,check=True)
    if p.stderr: raise RuntimeError('readonly worker diagnostic')
    return p.stdout.strip().decode('ascii')


def inconsistent_scope_control(snapshot,attempt):
    # One known-good synthetic ledger copy only; never modifies the fixture original.
    with tempfile.TemporaryDirectory(prefix='df-q04-term-loss-') as x:
        clone=Path(x).resolve()/'fixture.db'
        clone.write_bytes(snapshot)
        db=sqlite3.connect(clone,timeout=2)
        try:
            old=db.execute("SELECT scope FROM event WHERE phase='TERMINAL'").fetchone()
            if old is None: raise RuntimeError('wrong mismatch fixture')
            alternate='2'*64 if old[0]!='2'*64 else '3'*64
            db.execute("UPDATE event SET scope=? WHERE phase='TERMINAL'", (alternate,))
            db.commit()
        finally:
            db.close()
        before=clone.read_bytes()
        if ask(clone,attempt,FIXED)!=HOLD or before!=clone.read_bytes():
            raise RuntimeError('inconsistent fixture scope accepted or mutated')
        print('Q04_W_TERMINAL case=inconsistent_scope_copy native_w_reads=0 state=HOLD byte_identical=1 production_ports=0',flush=True)


def test(exe):
    if os.name!='nt': raise RuntimeError('native Windows run required')
    here=str(Path(__file__).resolve())
    for case in ('delivered','lost'):
        with tempfile.TemporaryDirectory(prefix='df-q04-term-loss-') as tmp:
            path=Path(tmp).resolve()/'fixture.db'; a=secrets.token_hex(32)
            proc=subprocess.run([sys.executable,'-IB',here,'worker',str(exe),str(path),a,case],
                               capture_output=True,timeout=30,check=False)
            if proc.stderr or (case=='lost' and (proc.returncode!=86 or proc.stdout!=b'')) or (
                    case=='delivered' and (proc.returncode!=0 or not proc.stdout)):
                raise RuntimeError('caller delivery observation mismatch')
            before=path.read_bytes()
            verified=ask(path,a,FIXED)
            obj=json.loads(verified)
            if (obj['attempt']!=a or obj['actual_w_sha256']!=FIXED or obj['w_reads']!=1
                    or obj['production_ports_bound']!=0 or not hx(obj['held_object_sha256'])
                    or not hx(obj['scope_sha256']) or obj['state']!='TERMINAL_FIXTURE_ONLY'):
                raise RuntimeError('wrong reconciled proof')
            if (case=='delivered' and proc.stdout.strip()!=verified.encode('ascii')) or (
                    ask(path,a,FIXED)!=verified or ask(path,secrets.token_hex(32),FIXED)!=HOLD
                    or ask(path,a,'1'*64)!=HOLD or path.read_bytes()!=before):
                raise RuntimeError('fresh readonly comparison or rejection failed')
            print('Q04_W_TERMINAL case=%s native_w_reads=1 receipt_bytes_to_caller=%d no_w_relaunch=1 byte_identical=1 proof_sha256=%s production_ports=0' %
                  (case,len(proc.stdout),sha(verified.encode('ascii'))),flush=True)
            if case=='lost': inconsistent_scope_control(before,a)
    with tempfile.TemporaryDirectory(prefix='df-q04-term-loss-') as tmp:
        m=legacy(ROOT); d=Path(tmp).resolve()/'fixture.db'; a=secrets.token_hex(32)
        db=m['setup'](d)
        try:
            db.execute(PROOF_DDL)
            m['add'](db,'SPENT',(a,secrets.token_hex(32),secrets.token_hex(24)))
        finally:
            db.close()
        before=d.read_bytes()
        if ask(d,a,FIXED)!=HOLD or d.read_bytes()!=before:
            raise RuntimeError('spent-only unexpectedly authorized a terminal or wrote data')
        print('Q04_W_TERMINAL case=only_spent_synthetic native_w_reads=0 state=HOLD byte_identical=1 production_ports=0',flush=True)


if __name__=='__main__':
    arg=sys.argv[1:]
    if len(arg)==3 and arg[0]=='prepare': prepare(Path(arg[1]).resolve(),Path(arg[2]).resolve())
    elif len(arg)==2 and arg[0]=='test': test(Path(arg[1]).resolve())
    elif len(arg)==5 and arg[0]=='worker' and arg[4] in ('lost','delivered'):
        worker(Path(arg[1]).resolve(),Path(arg[2]).resolve(),arg[3],arg[4]=='lost')
    elif len(arg)==4 and arg[0]=='readback': print(readback(Path(arg[1]).resolve(),arg[2],arg[3]))
    else: raise SystemExit(79)
