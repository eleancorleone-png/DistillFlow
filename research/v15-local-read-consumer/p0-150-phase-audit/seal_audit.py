"""Encrypt bounded private synthetic audit on approved commit, no provider key."""
import hashlib,io,json,os,re,stat,sys,zipfile
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import cryptography
from cryptography.hazmat.bindings import _rust
CAP=520*1024*1024
M=b'DF-LONG-AUDIT/1\0'
def need(ok):
    if not ok: raise ValueError('HOLD_AUDIT')
def h(b):return hashlib.sha256(b).hexdigest()
def C(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()+b'\n'
def read(p,cap):
    s=p.lstat();need(stat.S_ISREG(s.st_mode) and s.st_nlink==1 and 0<=s.st_size<=cap);b=p.read_bytes();need(len(b)==s.st_size);return b
def key():
    s=os.environ.pop('DF_G2_TRANSPORT_KEY');need(re.fullmatch('[a-f0-9]{64}',s));return bytes.fromhex(s)
def profile():
    actual={'python':sys.version.split()[0],'cryptography':cryptography.__version__,'backend':h(Path(_rust.__file__).read_bytes())}
    zero=AESGCM(bytes(32));expected=bytes.fromhex('530f8afbc74536b9a963b4f1c4cb738b')
    need(zero.encrypt(bytes(12),b'',b'')==expected and zero.decrypt(bytes(12),expected,b'')==b'')
    try:zero.decrypt(bytes(12),expected[:-1]+bytes([expected[-1]^1]),b'')
    except Exception:return actual
    raise ValueError('AUTH_TEST')
def approved_profile(actual):
    need(actual=={'python':os.environ.get('DF_G2_CRYPTO_PYTHON'),'cryptography':os.environ.get('DF_G2_CRYPTO_VERSION'),'backend':os.environ.get('DF_G2_CRYPTO_BACKEND_SHA')})
def aad(trigger,fixture):
    need(re.fullmatch('[a-f0-9]{40}',trigger) and re.fullmatch('[a-f0-9]{64}',fixture))
    return C(dict(schema='DF-LONG-AUDIT/1',trigger=trigger,fixture_sha256=fixture))
def allowed(n):
    if n in ('report.json','ledger/ledger.sqlite'):return True
    if type(n) is not str:return False
    parts=n.split('/')
    if len(parts)!=3 or parts[:2]!=['engine','private-audit']:return False
    x=parts[2]
    return re.fullmatch(r'(?:initial-manifest|summary|[0-9]{3}-(?:request|response|truncated)|[0-9]{3}-tool-[0-9]{3}|runner-[0-9]{3}(?:-binding)?|(?:BASELINE|TREATMENT)-[1-4]-(?:unit|integration|checkpoint))\.json',x) or re.fullmatch(r'(?:BASELINE|TREATMENT)-[1-4]-source-(?:storage\.py|continuity\.py|current_reader\.py|read_history\.py|test_kit\.py|unit\.py|integration\.py|v16\.py|v16_cli\.py|test_v16\.py|notes\.md)',x)
def audit_zip(root):
    names=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file() or p.is_symlink()]
    # Editable live workspaces never exported; only trusted host immutable audit copies.
    names=[n for n in names if n=='report.json' or n.startswith(('ledger/','engine/private-audit/'))]
    need(0<len(names)<=1600 and all(allowed(n) for n in names))
    total=0;manifest={};buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        for n in sorted(names):
            b=read(root/n,2*1024*1024)
            total+=len(b);need(total<=512*1024*1024);manifest[n]={'size':len(b),'sha256':h(b)}
            z.writestr(n,b)
        z.writestr('manifest.json',C(dict(schema='DF-LONG-AUDIT-MANIFEST/1',files=manifest)))
    out=buf.getvalue();need(len(out)<=CAP);return out
def seal(data,k,trigger,fixture):
    need(type(data) is bytes and 0<len(data)<=CAP);nonce=os.urandom(12);return M+nonce+AESGCM(k).encrypt(nonce,data,aad(trigger,fixture))
def unseal(data,k,trigger,fixture):
    need(data.startswith(M) and len(M)+28<len(data)<=CAP+len(M)+28)
    i=len(M);return AESGCM(k).decrypt(data[i:i+12],data[i+12:],aad(trigger,fixture))
def put(path,data):
    with os.fdopen(os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:need(f.write(data)==len(data))
def main():
    mode=sys.argv[1]; actual=profile()
    if mode=='check-profile':
        approved_profile(actual);print('DF_LONG_CRYPTO_PROFILE_PASS');return
    if mode=='encrypt':
        approved_profile(actual)
        root=Path(os.environ['RUNNER_TEMP'])/'df-long-output'
        dest=root.parent/'df-long-encrypted';dest.mkdir(mode=0o700)
        trigger=os.environ['GITHUB_SHA'];fixture=sys.argv[2]
        put(dest/'audit.enc',seal(audit_zip(root),key(),trigger,fixture));print('DF_LONG_PRIVATE_AUDIT_ENCRYPTED');return
    raise ValueError('mode')
if __name__=='__main__':
    try:main()
    except BaseException:
        print('DF_LONG_AUDIT_HOLD',file=sys.stderr);sys.exit(2)
