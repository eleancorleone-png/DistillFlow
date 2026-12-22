"""Explicit local synthetic receiver; exact pins from caller, not authorization."""
import os,stat,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import v16
from role_delta import CAP,checked_snapshot,checked_pin,apply_delta
MAX_FRAME=CAP+2048

def receive(raw,seat):
    v16.require(type(raw) is bytes and len(raw)<=MAX_FRAME)
    x=v16.parse(raw);v16.require(v16.canonical(x)==raw and type(x) is dict)
    if x.get('mode')=='FULL':
        v16.keys(x,'mode','target_sha256','payload')
        out=v16.canonical(x['payload']);checked_snapshot(out);checked_pin(out,x['target_sha256'])
        return out
    v16.keys(x,'mode','base_sha256','target_sha256','payload');v16.require(x['mode']=='DELTA')
    p=seat/'base.json'
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        s=os.fstat(f.fileno())
        v16.require(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and not(s.st_mode&0o077) and 0<s.st_size<=CAP)
        b=f.read(CAP+1);after=os.fstat(f.fileno())
        v16.require(len(b)==s.st_size==after.st_size and len(b)<=CAP)
    return apply_delta(b,v16.canonical(x['payload']),base_pin=x['base_sha256'],target_pin=x['target_sha256'])

def main():
    try:
        v16.require(len(sys.argv)==1 and os.name=='posix' and os.geteuid()!=0)
        seat=Path.cwd();s=seat.lstat()
        v16.require(stat.S_ISDIR(s.st_mode) and s.st_uid==os.geteuid() and not(s.st_mode&0o077))
        raw=sys.stdin.buffer.read(MAX_FRAME+1)
        body=receive(raw,seat);code=0
    except (v16.Hold,OSError,ValueError,TypeError,OverflowError,RecursionError):
        body=b'{"status":"DENIED"}\n';code=2
    try:sys.stdout.buffer.write(body);sys.stdout.buffer.flush()
    except (OSError,KeyboardInterrupt):return 75
    return code
if __name__=='__main__':raise SystemExit(main())
