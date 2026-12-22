"""Optional POSIX local synthetic toolkit; caller must select exact operation.

This is not a release, installed production trust root, or authorization API.
The caller must independently pin the package and checkpoint.
"""
import hashlib, os, stat, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
PINS={
'storage.py':'51b888a785c0ef008a64931d81d519f9d6c8cc6b0ce95ee7a527a5e4610afe18',
'v16.py':'d8fe53996fdaa15ee858f708d7cd9fb32e86dc59355513717a0d92e92d9c2602',
'v16_cli.py':'c144c33b01cde5e644cdf24f7e9e72eea636321288784653d0f051ec6c221317',
'read_many.py':'8fd8b38cdd36e6ebc826b56d915f079a0b73e6f39754194d5caee55f08bfea36',
'read_text.py':'733e39eef8729620193ed2254214e5f651bed0d4ee751d681bfa758030409fef',
}

def admit():
    if os.name!='posix' or os.geteuid()==0 or not(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
        return False
    info=HERE.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid!=os.geteuid() or info.st_mode&0o077:
        return False
    expected={'entry.py','SOURCE-PROVENANCE.json',*PINS}
    if {p.name for p in HERE.iterdir()}!=expected:
        return False
    for name in expected:
        info=(HERE/name).lstat()
        if not stat.S_ISREG(info.st_mode) or info.st_uid!=os.geteuid():
            return False
    for name,pin in PINS.items():
        p=HERE/name
        if not stat.S_ISREG(p.lstat().st_mode) or hashlib.sha256(p.read_bytes()).hexdigest()!=pin:
            return False
    return True

def run():
    # Do not import a candidate member before the fixed-member check.
    try:
        if not admit():return 2,b'{"status":"DENIED"}\n'
    except OSError:return 2,b'{"status":"DENIED"}\n'
    sys.path.insert(0,str(HERE))
    import sqlite3, v16, read_many, read_text
    from storage import Store,Hold
    try:
        v16.require(len(sys.argv)==3)
        op,path=sys.argv[1:]
        raw=sys.stdin.buffer.read(262145)
        v16.require(len(raw)<=262144)
        if op=='init':
            q=v16.parse(raw);v16.keys(q,'scope','create')
            v16.require(q['scope']=='LOCAL_SYNTHETIC_CONTINUATION_ONLY' and q['create'] is True)
            p=Path(path).absolute();parent=p.parent
            info=parent.lstat()
            v16.require(parent.resolve()==parent and stat.S_ISDIR(info.st_mode)
                        and info.st_uid==os.geteuid() and not(info.st_mode&0o077))
            try:
                p.lstat()
            except FileNotFoundError:
                pass
            else:
                raise Hold('EXISTING_STORE')
            try:
                s=Store.create(p)
                return 0,v16.canonical({'status':'CREATED','checkpoint':s.checkpoint()})
            except BaseException as exc:
                # Once reservation is attempted, partial creation is possible.
                # Keep the state for independent diagnosis; never retry or remove.
                raise v16.Unknown('CREATE_OUTCOME_UNKNOWN') from exc
        if op=='read-many':return 0,read_many.read_many(path,raw)
        if op=='read-text':return 0,read_text.project(read_many.read_many(path,raw))
        v16.require(op in ('commit','commit-before','commit-after','read','verify'))
        return v16.execute(op,path,raw)
    except v16.Unknown:
        return 75,b''
    except (Hold,OSError,sqlite3.Error,ValueError,TypeError,OverflowError,RecursionError):
        return 2,b'{"status":"DENIED"}\n'

if __name__=='__main__':
    code,out=run()
    if out:
        try:
            sys.stdout.buffer.write(out);sys.stdout.buffer.flush()
        except (OSError,KeyboardInterrupt):
            code=75
    raise SystemExit(code)
