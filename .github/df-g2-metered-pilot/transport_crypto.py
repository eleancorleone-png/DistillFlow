"""Vetted AES-GCM envelope. No network/install; key only from external env."""
from pathlib import Path
import os,sys,json,hashlib,stat,io,zipfile,re,argparse
ZIP_SHA="956192401d2b5e07ff01731b0c46d4a5532a65c05d039ef4158b451b00c1eec5"
MANIFEST_SHA="a5a2b9cd6d16cf0010bc1380e077e38547ddf622b22f14ec7534bb577fe28332"
MAGIC=b"DFG2-AESGCM-1\0"
CAP=12*1024*1024
def need(x):
    if not x:raise ValueError("HOLD_ENCRYPTED_TRANSPORT")
def h(b):return hashlib.sha256(b).hexdigest()
def c(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()+b"\n"
def profile():
    import cryptography
    from cryptography.hazmat.bindings import _rust
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    return dict(python=sys.version.split()[0],cryptography=cryptography.__version__,backend_sha256=h(Path(_rust.__file__).read_bytes())),AESGCM
def self_test(cls):
    # NIST-style AES-256-GCM zero key/nonce, empty plaintext/AAD known tag.
    key=bytes(32);nonce=bytes(12)
    expected=bytes.fromhex("530f8afbc74536b9a963b4f1c4cb738b")
    need(cls(key).encrypt(nonce,b"",b"")==expected)
    need(cls(key).decrypt(nonce,expected,b"")==b"")
    bad=expected[:-1]+bytes([expected[-1]^1])
    try:cls(key).decrypt(nonce,bad,b"")
    except Exception:return
    raise ValueError("AESGCM auth failure not enforced")
def checked_profile():
    actual,cls=profile();self_test(cls)
    expected=dict(python=os.environ.get("DF_G2_CRYPTO_PYTHON"),cryptography=os.environ.get("DF_G2_CRYPTO_VERSION"),backend_sha256=os.environ.get("DF_G2_CRYPTO_BACKEND_SHA"))
    # Local and hosted builds need not match. Optional pins must be exact
    # if supplied; each actual paid workflow still checks its own preflight.
    if any(v is not None and v!="" for v in expected.values()):need(actual==expected)
    return actual,cls
def env_key():
    s=os.environ.pop("DF_G2_TRANSPORT_KEY")
    need(type(s) is str and re.fullmatch("[0-9a-f]{64}",s) is not None)
    return bytes.fromhex(s)
def aad(purpose,trigger=None):
    need(purpose in ("fixture","audit"))
    if purpose=="fixture":need(trigger is None)
    else:need(type(trigger) is str and re.fullmatch("[0-9a-f]{40}",trigger) is not None)
    return c(dict(schema="DF-G2-AESGCM-ENVELOPE/1",purpose=purpose,candidate_sha256=ZIP_SHA,manifest_sha256=MANIFEST_SHA,trigger_sha=trigger))
def seal(cls,key,plain,purpose,trigger=None):
    need(type(key) is bytes and len(key)==32 and type(plain) is bytes and 0<len(plain)<=CAP)
    n=os.urandom(12)
    return MAGIC+n+cls(key).encrypt(n,plain,aad(purpose,trigger))
def open_envelope(cls,key,cipher,purpose,trigger=None):
    need(type(key) is bytes and len(key)==32 and type(cipher) is bytes and cipher.startswith(MAGIC) and len(cipher)>len(MAGIC)+28 and len(cipher)<=CAP+len(MAGIC)+28)
    i=len(MAGIC);plain=cls(key).decrypt(cipher[i:i+12],cipher[i+12:],aad(purpose,trigger));need(0<len(plain)<=CAP);return plain
def read(p,cap=CAP):
    s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and 0<s.st_size<=cap);b=p.read_bytes();need(len(b)==s.st_size);return b
def put(p,b):
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),"wb") as f:need(f.write(b)==len(b))
def strict(b):
    def unique(pairs):
        d=dict(pairs);need(len(d)==len(pairs));return d
    x=json.loads(b,object_pairs_hook=unique);need(c(x)==b);return x
def audit_name(n):
    return n in {"sanitized-run.json","approval-reference.json","artifact-manifest.json"}|{a+"-answer.raw" for a in ("BASELINE","A","B","A_PLUS_B")} or re.fullmatch(r"call-[1-8]/(?:attempt|receipt|response)\.json",n) is not None
def audit_zip(root):
    raw=read(root/"artifact-manifest.json");m=strict(raw);files=m["files"];need(type(files) is dict and all(audit_name(n) and n!="artifact-manifest.json" for n in files))
    actual={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file() or p.is_symlink()};need(actual==set(files)|{"artifact-manifest.json"})
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for n in sorted(actual):
            b=read(root/n)
            if n!="artifact-manifest.json":need(files[n]==dict(sha256=h(b),size=len(b)))
            i=zipfile.ZipInfo(n,(2020,1,1,0,0,0));i.create_system=3;i.external_attr=0o100600<<16;z.writestr(i,b)
    return buf.getvalue()
def unpack_audit(plain,dest):
    with zipfile.ZipFile(io.BytesIO(plain)) as z:
        entries=z.infolist();names=[i.filename for i in entries];need(len(names)==len(set(names)) and 1<=len(names)<=31 and all(audit_name(n) for n in names))
        need(all(i.create_system==3 and (i.external_attr>>16)==0o100600 and not i.is_dir() and i.compress_type==zipfile.ZIP_STORED and 0<i.file_size<=1_048_576 for i in entries))
        m=strict(z.read("artifact-manifest.json"));need(set(names)==set(m["files"])|{"artifact-manifest.json"})
        for n,r in m["files"].items():
            b=z.read(n);need(r==dict(sha256=h(b),size=len(b)))
        dest.mkdir(mode=0o700)
        for n in names:put(dest/n,z.read(n))
def main():
    p=argparse.ArgumentParser();p.add_argument("mode",choices=("check-profile","encrypt-fixture","decrypt-ci-fixture","encrypt-ci-audit","decrypt-audit"));p.add_argument("--input");p.add_argument("--output");p.add_argument("--trigger-sha");a=p.parse_args()
    actual,cls=checked_profile()
    if a.mode=="check-profile":
        tmp=os.environ.get("RUNNER_TEMP")
        if tmp:put(Path(tmp)/"df-g2-crypto-profile.json",c(actual))
        print(json.dumps(actual,sort_keys=True,separators=(",",":")));return
    if a.mode in ("decrypt-ci-fixture","encrypt-ci-audit"):
        tmp=Path(os.environ["RUNNER_TEMP"]);need(strict(read(tmp/"df-g2-crypto-profile.json"))==actual)
    key=env_key()
    if a.mode=="encrypt-fixture":
        b=read(Path(a.input));need(h(b)==ZIP_SHA);put(Path(a.output),seal(cls,key,b,"fixture"));print("Private fixture ciphertext prepared.")
    elif a.mode=="decrypt-ci-fixture":
        tmp=Path(os.environ["RUNNER_TEMP"]);cfg=strict(read(tmp/"df-g2-preflight.json"));cipher=read(Path(cfg["cipher_path"]));need(h(cipher)==cfg["cipher_sha256"])
        b=open_envelope(cls,key,cipher,"fixture");need(h(b)==ZIP_SHA);put(tmp/"df-g2-candidate.zip",b);print("Authenticated fixture decrypted privately.")
    elif a.mode=="encrypt-ci-audit":
        tmp=Path(os.environ["RUNNER_TEMP"]);cfg=strict(read(tmp/"df-g2-preflight.json"));b=audit_zip(tmp/"df-g2-metered-artifact")
        put(tmp/"df-g2-encrypted-audit"/"audit.enc",seal(cls,key,b,"audit",cfg["trigger_sha"]));print("Private audit ciphertext prepared.")
    else:
        cipher=read(Path(a.input));plain=open_envelope(cls,key,cipher,"audit",a.trigger_sha);unpack_audit(plain,Path(a.output));print("Authenticated audit recovered privately.")
if __name__=="__main__":
    try:main()
    except Exception:
        # No traceback, key, source, or raw provider content.
        print("HOLD encrypted transport unavailable or invalid",file=sys.stderr);sys.exit(2)
