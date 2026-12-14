"""Fixed SCM child: run a real disposable FILE or RT fixture, then hold until stop."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parent
FILE=Path("file/personal/w07-q03-file-greenfield-r1")
RT=Path("dev/.handoff/checkpoints/DF6-W07-CLOUD-ACCELERATION-002/rt")
CASES={"early_cancel":"CANCEL","early_eof":"DISCONNECTED","late_cancel":"CANCEL",
       "late_eof":"DISCONNECTED","normal":"DRAIN","silent":"TIMEOUT","stale":"STALE_OR_INVALID"}

def need(ok):
    if not ok:
        raise ValueError("fixture held")

def exact(p):
    return p.resolve(strict=True)==p and p.is_file() and not p.is_symlink()

def publish(path,data):
    # Fixed private scratch tree. Readers cannot observe a partly written marker.
    candidate=path.with_name(path.name+".new")
    with candidate.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.rename(candidate,path)  # Windows never overwrites this fixture's existing marker.

def wire(kind,role,nonce):
    return f"W07-R12 {kind} {role} {nonce}\n".encode("ascii")

def run(role,nonce,mode,expected,scope,where):
    env={k:v for k,v in os.environ.items()
         if not k.upper().startswith(("PYTHON","NODE_"))}
    env.update(TEMP=str(where),TMP=str(where),TMPDIR=str(where))
    runtime=ROOT/"inputs"
    if role=="file":
        script=runtime/FILE/("run_file_localservice.py" if scope=="service" else "test_file_supervisor_r10.py")
        args=[] if scope=="service" else ["--run-once"]
        need(exact(script))
        result=subprocess.run([sys.executable,"-B","-I","-S",str(script),*args],
                    cwd=where,env=env,stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=22)
        row=json.loads(result.stdout)
        need(row.get("verified_signatures")==12 and row.get("scope")=="synthetic_only"
             and all(row.get(k) is True for k in ("health","stopped","reaped","supervised"))
             and all(row.get(k) is False for k in ("accepted","protected_provider_bound")))
        if scope=="service":
            need(row.get("localservice") is True and row.get("same_principal") is True
                 and row.get("compare_requests")==1)
        return row
    executable=ROOT/"rt-bin"/("missing-frame.exe" if mode=="partial" else "frame.exe")
    if mode=="partial" and not executable.exists():
        raise SystemExit(17)
    script=runtime/RT/"tail-endpoint.py"
    need(exact(executable) and exact(script) and sha256(executable.read_bytes()).hexdigest()==expected)
    result=subprocess.run([sys.executable,"-B","-I","-S",str(script),"--supervised-owner"],
                       cwd=executable.parent,env=env,input=expected.encode("ascii"),
                       capture_output=True,check=True,timeout=23)
    row=json.loads(result.stdout)
    need(row.get("cases")==CASES and row.get("status")=="HOLD" and row.get("joined") is True
         and row.get("accepted") is False)
    return row

def main():
    role,nonce,mode,expected,scope=sys.argv[1:]
    need(sys.platform=="win32" and role in ("file","rt") and re.fullmatch("[a-f0-9]{32}",nonce)
         and mode in ("healthy","partial","early-exit") and scope in ("foreground","service")
         and re.fullmatch("[a-f0-9]{64}",expected))
    where=ROOT/"scratch"/nonce
    need(where.resolve(strict=True)==where and where.is_dir())
    result=run(role,nonce,mode,expected,scope,where)
    publish(where/(role+".result"),json.dumps(result,sort_keys=True).encode("ascii"))
    publish(where/(role+".ready"),wire("READY",role,nonce))
    end=time.monotonic()+70
    while time.monotonic()<end:
        stop=where/(role+".stop")
        trip=where/(role+".trip")
        if mode=="early-exit" and role=="file" and trip.exists():
            need(exact(trip) and trip.read_bytes()==wire("TRIP",role,nonce))
            raise SystemExit(26)
        if stop.exists():
            need(exact(stop) and stop.read_bytes()==wire("STOP",role,nonce))
            publish(where/(role+".closed"),wire("CLOSED",role,nonce))
            return
        time.sleep(.04)
    raise SystemExit(4)

def failure(kind,code=None,details=None):
    args=sys.argv[1:]
    if len(args)==5 and args[0] in ("file","rt") and re.fullmatch("[a-f0-9]{32}",args[1]):
        work=ROOT/"scratch"/args[1]
        if work.is_dir() and work.resolve()==work:
            data=json.dumps({"kind":kind,"code":code,"diagnostic_sha256":details},sort_keys=True)
            try:
                publish(work/(args[0]+".error"),data.encode("ascii"))
            except OSError:
                pass

if __name__=="__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        failure("fixture_subprocess",e.returncode,sha256((e.stderr or b"")+(e.stdout or b"")).hexdigest())
        raise SystemExit(3)
    except Exception as e:
        failure(type(e).__name__)
        raise SystemExit(3)
