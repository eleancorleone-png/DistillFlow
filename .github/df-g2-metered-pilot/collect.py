"""Separate no-secret artifact collection; no task/input/request files."""
import os,sys,json,hashlib,stat
from pathlib import Path
def need(x):
    if not x:raise ValueError("HOLD_ARTIFACT_COLLECTION")
def h(b):return hashlib.sha256(b).hexdigest()
def main():
    need(os.geteuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    tmp=Path(os.environ["RUNNER_TEMP"]);base=tmp/"df-g2-metered-candidate"/"one-approved-run";src=base/"observations";dest=tmp/"df-g2-metered-artifact";dest.mkdir(mode=0o700)
    # Allowed exact file names. Raw provider responses and synthetic final
    # answers only for separately approved independent audit; never request
    # payloads, task fixtures, seats, key, oracle, env, or entire run dir.
    paths=[]
    for n in ("sanitized-run.json",)+tuple(a+"-answer.raw" for a in ("BASELINE","A","B","A_PLUS_B")):
        paths.append((src/n,n))
    for i in range(1,9):
        for n in ("attempt.json","receipt.json","response.json"):paths.append((src/f"call-{i}"/n,f"call-{i}/{n}"))
    paths.append((base/"approval-reference.json","approval-reference.json"))
    entries={}
    for p,n in paths:
        if not p.exists():continue
        s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and 0<s.st_size<=1_048_576)
        b=p.read_bytes();need(len(b)==s.st_size);q=dest/n;q.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with os.fdopen(os.open(q,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),"wb") as f:need(f.write(b)==len(b))
        entries[n]=dict(sha256=h(b),size=len(b))
    out=dict(scope="PRIVATE_SYNTHETIC_TRIAL_AUDIT_ONLY",files=entries,raw_request_or_fixture_included=False,answer_oracle_included=False,unknown_if_no_run_receipt="sanitized-run.json" not in entries)
    with os.fdopen(os.open(dest/"artifact-manifest.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:f.write((json.dumps(out,sort_keys=True,separators=(",",":"))+"\n").encode())
    print("Private trial audit artifact prepared; raw source/request fixtures excluded.")
if __name__=="__main__":main()
