"""Validate one fixed native synthetic occurrence and export only an encrypted envelope."""
import hashlib,json,os,re,subprocess,sys
from pathlib import Path

DONOR="84546b409bb62dfeacf6783c691311d07be33762"
DONOR_TREE="9a5aba5a5c67e57b2ba47685e4b7cd0ccdd1fd0d"
RECIPIENT_SHA="5c70cc9857f886c0b758f7d07aecc2d1616b1992f45767b3b2cb1b44d1a15ebc"
def sha(v): return hashlib.sha256(v).hexdigest()
def require(v):
    if not v: raise ValueError("W09_HOLD")
def pairs(p):
    obj=dict(p);require(len(obj)==len(p));return obj
def canonical(o):
    return json.dumps(o,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode("ascii")
def git(path,*args):
    return subprocess.check_output(["git","-C",str(path),*args],stdin=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10).strip()
def verify_native_selected(raw,proof):
    require(0<len(raw)<=32768)
    parts=json.loads(raw,object_pairs_hook=pairs)
    require(type(parts) is list and len(parts)==4)
    reserve=json.loads(parts[0],object_pairs_hook=pairs)
    expected={"status":"LOCAL_PREVIEW_ONLY","current":"REVISION","intent":[{"role":"goal","text":"Count synthetic lighthouse cards."},{"role":"confirmed","text":"Keep the north stack last."},{"role":"confirmed","text":"Keep all of the west stack."}]}
    require(reserve["expected_body_sha256"]==sha(canonical(expected)+b"\n") and reserve["current"]=="REVISION")
    proof._verify(raw,reserve,sha(raw))
    reply=json.loads(parts[2],object_pairs_hook=pairs)
    body=reply["result"]["content"][0]["text"].encode("utf-8")
    require(0<len(body)<=8192 and json.loads(body,object_pairs_hook=pairs)==expected)
    return parts,reserve,body
def main():
    require(len(sys.argv)==5 and sys.flags.isolated and sys.dont_write_bytecode)
    codec,age,recipient,output=map(Path,sys.argv[1:])
    e=os.environ
    require(e.get("GITHUB_REPOSITORY")=="eleancorleone-png/DistillFlow" and e.get("GITHUB_REF")=="refs/heads/experiment/aws-custody-probe" and e.get("GITHUB_EVENT_NAME")=="push" and e.get("GITHUB_RUN_ATTEMPT")=="1" and e.get("RUNNER_ENVIRONMENT")=="github-hosted")
    require(re.fullmatch("[a-f0-9]{40}",e["GITHUB_SHA"]) and re.fullmatch("[1-9][0-9]{0,19}",e["GITHUB_RUN_ID"]))
    require(git(codec,"rev-parse","HEAD").decode()==DONOR and git(codec,"rev-parse","HEAD^{tree}").decode()==DONOR_TREE and not git(codec,"status","--porcelain","--untracked-files=all"))
    sys.path.insert(1,str(codec))
    from distillflow import local_custody_reopen as proof
    require(Path(proof.__file__).resolve()==codec/"distillflow"/"local_custody_reopen.py")
    raw=sys.stdin.buffer.read(32769)
    parts,reserve,body=verify_native_selected(raw,proof)
    require(sha(recipient.read_bytes())==RECIPIENT_SHA)
    record=canonical(dict(schema="DF-W09-ENCRYPTED-NATIVE-SELECTED/1",source=e["GITHUB_SHA"],run=e["GITHUB_RUN_ID"],occurrence=reserve["occurrence"],product=DONOR,body_sha256=sha(body),body_bytes=len(body),envelope_sha256=sha(raw),envelope=parts))
    require(len(record)<=65536)
    p=subprocess.run([str(age),"-R",str(recipient)],input=record,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=12,check=False)
    require(p.returncode==0 and not p.stderr and 0<len(p.stdout)<=70000)
    with output.open("xb") as f:f.write(p.stdout)
    print("DF_W09_ENCRYPTED_NATIVE_SELECTED_READY")
    print("DF_W09_CIPHERTEXT_SHA256="+sha(p.stdout))
if __name__=="__main__":
    try:main()
    except Exception:raise SystemExit("HOLD_W09_SELECTED_OUTPUT_NO_RETRY") from None
