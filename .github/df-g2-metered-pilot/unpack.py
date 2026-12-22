"""Trusted local CI preflight. No credential access, network, or dispatch."""
import os,sys,json,hashlib,re,stat,zipfile,subprocess
from pathlib import Path
ZIP_SHA="fdacca9f5ef53996ddabfc8daaddb4de8bcc1ee77c89697b4a6f69bbe968dfe7"
MANIFEST_SHA="ee4e4249e2c7eeaad8887d158ec29085c802183225bebf2179ca0cfcf2213cd9"
BRANCH="refs/heads/experiment/df-g2-metered-pilot"
MEMBERS=78
def need(x):
    if not x:raise ValueError("HOLD_CI_PREFLIGHT")
def h(b):return hashlib.sha256(b).hexdigest()
def c(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()+b"\n"
def strict(b):
    def unique(pairs):
        d=dict(pairs);need(len(d)==len(pairs));return d
    x=json.loads(b,object_pairs_hook=unique);need(c(x)==b);return x
def safe(n):
    return type(n) is str and 0<len(n)<=256 and not n.startswith("/") and "\\" not in n and all(re.fullmatch(r"[A-Za-z0-9_.-]+",p) and p not in (".","..") for p in n.split("/"))
def extract(p,dest):
    st=p.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size==194608 and h(p.read_bytes())==ZIP_SHA)
    with zipfile.ZipFile(p) as z:
        entries=z.infolist();names=[i.filename for i in entries]
        need(len(entries)==len(set(names))==MEMBERS and all(safe(n) for n in names))
        need(all(i.create_system==3 and (i.external_attr>>16)==0o100600 and not i.is_dir() and i.compress_type==zipfile.ZIP_STORED and 0<i.file_size<=1_048_576 for i in entries))
        m=z.read("candidate-manifest.json");need(h(m)==MANIFEST_SHA);manifest=strict(m)
        need(manifest["scope"]=="P120_SYNTHETIC_PROSPECTIVE_ONLY" and manifest["max_calls"]==8 and manifest["max_output_tokens"]==1024)
        files=manifest["files"];need(type(files) is dict and set(names)==set(files)|{"candidate-manifest.json"})
        for n,r in files.items():
            b=z.read(n);need(type(r) is dict and set(r)=={"sha256","size"} and type(r["size"]) is int and r["size"]==len(b) and r["sha256"]==h(b))
        dest.mkdir(mode=0o700)
        for n in names:
            q=dest/n;parent=dest
            for component in Path(n).parts[:-1]:
                parent=parent/component
                if not parent.exists():parent.mkdir(mode=0o700)
                need(parent.is_dir() and not parent.is_symlink() and stat.S_IMODE(parent.stat().st_mode)==0o700)
            with os.fdopen(os.open(q,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),"wb") as f:need(f.write(z.read(n))==z.getinfo(n).file_size)
        need({p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file()}==set(names))
def main():
    need(os.geteuid()!=0 and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    env=os.environ;sha=env.get("GITHUB_SHA");tmp=Path(env["RUNNER_TEMP"])
    need(env.get("GITHUB_EVENT_NAME")=="push" and env.get("GITHUB_REF")==BRANCH and env.get("GITHUB_RUN_ATTEMPT")=="1")
    need(type(sha) is str and re.fullmatch("[0-9a-f]{40}",sha) and sha==env.get("APPROVED_TRIGGER_SHA") and env.get("GITHUB_REPOSITORY")==env.get("APPROVED_REPOSITORY") and bool(env.get("APPROVED_REPOSITORY")))
    if sys.argv[1:]==["preflight"]:
        repo=Path(env["GITHUB_WORKSPACE"]);actual=subprocess.run(["git","rev-parse","HEAD"],cwd=repo,capture_output=True,check=True,text=True).stdout.strip();need(actual==sha)
        base=repo/".github/df-g2-metered-pilot";marker=strict((base/"marker.json").read_bytes())
        if marker=={"schema":"DF-G2-METERED-PILOT-PREFLIGHT/1","mode":"preflight"}:
            with open(env["GITHUB_OUTPUT"],"a") as f:f.write("mode=preflight\n")
            print("Exact approved no-secret profile preflight trigger.");return
        need(type(marker) is dict and set(marker)=={"schema","mode","approval_reference","candidate_sha256","manifest_sha256","ciphertext_sha256"} and marker["schema"]=="DF-G2-METERED-PILOT-MARKER/2" and marker["mode"]=="paid" and marker["candidate_sha256"]==ZIP_SHA and marker["manifest_sha256"]==MANIFEST_SHA and type(marker["approval_reference"]) is str and re.fullmatch("[A-Za-z0-9_.:-]{1,128}",marker["approval_reference"]) and re.fullmatch("[0-9a-f]{64}",marker["ciphertext_sha256"]))
        cipher=base/"candidate.enc";st=cipher.lstat();need(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and 0<st.st_size<=200000 and h(cipher.read_bytes())==marker["ciphertext_sha256"])
        config=c(dict(trigger_sha=sha,cipher_path=str(cipher),cipher_sha256=marker["ciphertext_sha256"]))
        with os.fdopen(os.open(tmp/"df-g2-preflight.json",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"wb") as f:need(f.write(config)==len(config))
        with os.fdopen(os.open(tmp/"df-g2-approval-reference",os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),"w") as f:f.write(marker["approval_reference"])
        with open(env["GITHUB_OUTPUT"],"a") as f:f.write("mode=paid\n")
        print("Exact approved branch/commit/encrypted fixture validated.")
    elif sys.argv[1:]==["unpack"]:
        config=strict((tmp/"df-g2-preflight.json").read_bytes());need(config["trigger_sha"]==sha)
        plaintext=tmp/"df-g2-candidate.zip";extract(plaintext,tmp/"df-g2-metered-candidate");plaintext.unlink()
        print("Exact authenticated synthetic candidate unpacked privately.")
    else:raise ValueError("mode")
if __name__=="__main__":main()
