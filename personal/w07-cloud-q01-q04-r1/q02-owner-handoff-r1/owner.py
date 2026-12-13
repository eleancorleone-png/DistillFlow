"""Read-only Q02 capability handoff. No self-discovery, no trace API calls."""
from hashlib import sha256
import json,os,re,sys
from pathlib import Path

PROGRAM="ae22599140a3cb1897cbf7c203db90954cf7cd69392152d6fafc500bbf5b61bc"
ARCHIVE="1e17527205bad1f1bcac2f812e9683e036cf136a9dbf75ed82cd44c6f00fa30b"
HOSTED="1e59012920534b8a97a3da8b10e33a84"
OWNER="future_owner_readonly_r1"
REF="49156680108"
FLAG="--owner-approved-readonly-once"
HOLD={"gate":"HOLD_SOURCE_SCOPE","allow_capture":False,"auto_retry":False,
      "acceptance":False,"authenticated":False,"original_provenance":"unverified",
      "kernel":"not_run","tdh_query":"not_run","sdk":"not_checked"}

def need(x):
    if not x: raise ValueError("hold")

def small(p):
    need(not p.is_symlink() and p.is_file())
    with p.open("rb") as f:
        b=f.read(8193)
    need(len(b)<=8192)
    return b

def load(program,archive):
    need(type(program) is bytes and sha256(program).hexdigest()==PROGRAM)
    need(type(archive) is bytes and sha256(archive).hexdigest()==ARCHIVE)
    # Only the byte-pinned sibling module. No dynamic CLI module selector or import search.
    ns={"__name__":"fixed_q02_readiness"}
    exec(compile(program,"fixed_readiness.py","exec"),ns)
    b=json.loads(archive)
    r=b["receipt"]
    raw=r["manifest"].encode("ascii")
    c=ns["compare"](raw,"hosted_r1",HOSTED,PROGRAM)
    need(b["job_id"]==151215782941 and r["run"]==REF and
         r["sha"]=="86f87e6de5c34e0d0259b4eb93c6767c475254cc" and
         c["comparison"]=="fixed_exports_only" and r["original_host"]=="not_run" and
         all(c[k]==r[k] for k in c))
    return ns, json.loads(raw)["surface"]

def ticket(t):
    need(type(t) is str and re.fullmatch("[a-f0-9]{32}",t) and int(t,16) and t!=HOSTED)

def inspect(ns,cloud,attempt,raw):
    """One pinned expected ticket, NOT admission. Pure comparison, no Windows calls."""
    ticket(attempt)
    need(type(raw) is bytes and 0<len(raw)<=4096)
    if raw.endswith(b"\r\n"): raw=raw[:-2]
    elif raw.endswith(b"\n"): raw=raw[:-1]
    c=ns["compare"](raw,OWNER,attempt,PROGRAM)
    need(c["comparison"]!="invalid_or_unavailable")
    s=json.loads(raw)["surface"]
    drift=[k for k in sorted(cloud) if s[k]!=cloud[k]]
    need((not drift)==(c["comparison"]=="fixed_exports_only"))
    return dict(HOLD,comparison=c["comparison"],changed_fields=drift,
                unavailable=c["unavailable"],baseline_run=REF,
                input_sha256=c["report_sha256"],scope="OFFLINE_UNAUTHENTICATED_COMPARISON")

def main(args):
    need(len(args)==2 and args[0] in (FLAG,"--compare"))
    mode,t=args
    ticket(t)
    need(sys.flags.isolated and sys.flags.dont_write_bytecode and sys.flags.no_site)
    if mode==FLAG:
        need(sys.platform=="win32" and not any(os.getenv(k) for k in
             ("CI","GITHUB_ACTIONS","RUNNER_ENVIRONMENT","GITHUB_RUN_ID")))
    path=Path(__file__).resolve().parent.parent/"q02-readiness-r1"
    ns,baseline=load(small(path/"readiness.py"),small(path/"windows-receipt.json"))
    if mode=="--compare":
        d=inspect(ns,baseline,t,sys.stdin.buffer.read(4097))
        print(ns["wire"](d).decode("ascii"))
        return 0 if not d["changed_fields"] else 3
    # One fixed lookup; never issue a replacement ticket, scan, trace, or retry.
    sample=ns["surface"]()
    raw=ns["wire"](dict(schema="DF-Q02-CAPS-1",domain=OWNER,attempt=t,
              program_sha256=PROGRAM,basis=ns["BASIS"],surface=sample))
    d=inspect(ns,baseline,t,raw)
    print(raw.decode("ascii"))
    return 0 if not d["changed_fields"] else 3

if __name__=="__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except Exception:
        print(json.dumps(dict(HOLD,comparison="INVALID_OR_UNAVAILABLE"),sort_keys=True))
        raise SystemExit(2)
