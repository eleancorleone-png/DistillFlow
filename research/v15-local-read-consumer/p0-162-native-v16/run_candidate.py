"""Fresh local synthetic continuation implementation. No provider, no historical candidate.
Exact trusted grader source pins; actual hosted isolated Docker only.
"""
import hashlib,json,os,sys,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
P160=HERE.parent/"p0-160-finite-grade-diagnostic"
PINS={
"grader/grade.py":(P160/"grade.py","182041599fd33a42d8729d7b90bd295641db439d178ef8c98c36683e0b13ccdb"),
"grader/supervisor.py":(P160/"supervisor.py","9ccab22b02a9950aca47b091a4fff50d59f4189e29967a10865b5b250e3976a4"),
"grader/diagnostic.py":(P160/"diagnostic.py","09f5f9354831dcfa72a37c24a6dc2ba41fabbd5085243e883f133a915625471e"),
"grader/lifetime.py":(HERE/"lifetime.py","3c50bf36b4422e74ed31773ae4ce5084cf111093f062a768a1609500bddb7d6f"),
"grader/case_worker.py":(HERE/"case_worker.py","1edda5dfe5dd5cd5f3190daa78b75afb37baacaa30fa8554ab0e1c92a53a5626"),
"oracle/oracle.py":(HERE/"oracle.py","80786dcfc081f33006efac3add1f58eb6c0e98e79a54495fcac972271bb6ed09"),
"oracle/oracle_worker.py":(HERE/"oracle_worker.py","bafbfbe80eff2a34b2a3ecac5ddc0770832ca3cb2c6bc7854755833972fb9204"),
"trusted/storage.py":(HERE/"storage.py","51b888a785c0ef008a64931d81d519f9d6c8cc6b0ce95ee7a527a5e4610afe18")}
def h(b):return hashlib.sha256(b).hexdigest()
def need(x):
    if not x:raise RuntimeError("HOLD_P162")
def main():
    need(os.geteuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    need(os.environ.get("GITHUB_ACTIONS")=="true" and os.environ.get("RUNNER_ENVIRONMENT")=="github-hosted")
    need(all(n not in os.environ for n in ("DEEPSEEK_API_KEY","DF_G2_TRANSPORT_KEY","AWS_ACCESS_KEY_ID","AWS_SECRET_ACCESS_KEY")))
    with tempfile.TemporaryDirectory(prefix="df-p162-") as d:
        root=Path(d)
        for name,(path,pin) in PINS.items():
            raw=path.read_bytes();need(h(raw)==pin)
            dst=root/name;dst.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with dst.open("xb") as f:need(f.write(raw)==len(raw))
            dst.chmod(0o600)
        sys.path.insert(0,str(root/"grader"));from grade import grade
        slot=root/"candidate";slot.mkdir(mode=0o700)
        files={"storage.py":(root/"trusted/storage.py").read_bytes()}
        for name,pin in (("v16.py","d8fe53996fdaa15ee858f708d7cd9fb32e86dc59355513717a0d92e92d9c2602"),("v16_cli.py","c144c33b01cde5e644cdf24f7e9e72eea636321288784653d0f051ec6c221317")):
            data=(HERE/name).read_bytes();need(h(data)==pin);files[name]=data
        for n,b in files.items():
            with (slot/n).open("xb") as f:need(f.write(b)==len(b))
        hashes={n:h(b) for n,b in files.items()}
        r=grade(slot,hashes,root/"trusted/storage.py",PINS["trusted/storage.py"][1],root/"grader/case_worker.py",PINS["grader/case_worker.py"][1],root/"oracle",{n:PINS["oracle/"+n][1] for n in ("oracle.py","oracle_worker.py")})
        print("DF162_GRADE "+json.dumps(r,sort_keys=True,separators=(",",":")),flush=True)
        need(all((slot/n).read_bytes()==b for n,b in files.items()))
        need(r["status"]=="PASS" and r["cleanup_verified"] is True and len(r["cases"])==32 and all(c["status"]=="PASS" for c in r["cases"]))
        print("DF162_NATIVE_POSITIVE_PASS",flush=True)
if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("DF162_STOP_NO_RETRY "+type(exc).__name__,file=sys.stderr);sys.exit(2)
