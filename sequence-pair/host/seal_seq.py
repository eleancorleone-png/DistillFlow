"""Bounded AES-GCM encrypted synthetic audit; no provider key."""
import hashlib,io,json,os,pathlib,re,stat,sys,zipfile
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import cryptography
from cryptography.hazmat.bindings import _rust
CAP=40*1024*1024
MAGIC=b'DF-SEQ-AUDIT/1\0'
def need(x):
    if not x:raise ValueError('HOLD_AUDIT')
def hash_bytes(b):return hashlib.sha256(b).hexdigest()
def c(x):return (json.dumps(x,sort_keys=True,separators=(',',':'))+'\n').encode()
def safe_read(p,cap):
    with os.fdopen(os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),'rb') as f:
        s=os.fstat(f.fileno());need(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and 0<s.st_size<=cap)
        b=f.read(cap+1);need(len(b)==s.st_size==os.fstat(f.fileno()).st_size)
        return b
def allowed(n):return n in ('report.json','ledger/ledger.sqlite') or re.fullmatch(r'0[1-8]-(request|response)\.json',n) is not None
def assemble(root):
    root=pathlib.Path(root);paths=[p for p in root.iterdir() if p.name!='ledger']+[root/'ledger/ledger.sqlite']
    names=[str(p.relative_to(root)) for p in paths];need(len(names)==len(set(names)) and 1<=len(names)<=18 and all(allowed(n) for n in names))
    buf=io.BytesIO();manifest={}
    with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED,allowZip64=False) as z:
        total=0
        for n in sorted(names):
            b=safe_read(root/n,2*1024*1024);total+=len(b);need(total<=CAP);manifest[n]={'size':len(b),'sha256':hash_bytes(b)};z.writestr(n,b)
        z.writestr('manifest.json',c({'schema':'DF-SEQ-AUDIT-MANIFEST/1','files':manifest}))
    result=buf.getvalue();need(0<len(result)<=CAP);return result
def aad(trigger,fixture,run):
    need(re.fullmatch('[a-f0-9]{40}',trigger) and re.fullmatch('[a-f0-9]{64}',fixture))
    need(type(run) is str and re.fullmatch('[0-9]{1,30}',run))
    return c({'schema':'DF-SEQ-AUDIT/1','trigger':trigger,'fixture_sha256':fixture,'run_id':run})
def seal(data,key,trigger,fixture,run):
    need(type(data) is bytes and 0<len(data)<=CAP and type(key) is bytes and len(key)==32)
    nonce=os.urandom(12);return MAGIC+nonce+AESGCM(key).encrypt(nonce,data,aad(trigger,fixture,run))
def open_sealed(blob,key,trigger,fixture,run):
    need(blob.startswith(MAGIC) and len(MAGIC)+28<len(blob)<=CAP+len(MAGIC)+28)
    i=len(MAGIC);return AESGCM(key).decrypt(blob[i:i+12],blob[i+12:],aad(trigger,fixture,run))
def extract(raw,dest):
    need(0<len(raw)<=CAP);dest=pathlib.Path(dest)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist();need(len(names)==len(set(names)) and 'manifest.json' in names and len(names)<=19)
        need(all(x.compress_type==zipfile.ZIP_STORED and x.file_size<=2*1024*1024 and not x.is_dir() for x in z.infolist()))
        m=json.loads(z.read('manifest.json'));need(type(m) is dict and set(m)=={'schema','files'} and m['schema']=='DF-SEQ-AUDIT-MANIFEST/1')
        files=m['files'];need(type(files) is dict and set(files)==set(names)-{'manifest.json'} and 'ledger/ledger.sqlite' in files and all(allowed(n) for n in files))
        data={}
        for n,ref in files.items():
            b=z.read(n);need(ref==dict(size=len(b),sha256=hash_bytes(b)));data[n]=b
        dest.mkdir(mode=0o700)
        for n,b in data.items():
            q=dest/n;q.parent.mkdir(mode=0o700,exist_ok=True)
            put(q,b)
def put(p,b):
    with os.fdopen(os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600),'wb') as f:
        need(f.write(b)==len(b));f.flush();os.fsync(f.fileno())
def profile():
    actual={'python':sys.version.split()[0],'cryptography':cryptography.__version__,'backend':hash_bytes(pathlib.Path(_rust.__file__).read_bytes())}
    zero=AESGCM(bytes(32));expected=bytes.fromhex('530f8afbc74536b9a963b4f1c4cb738b')
    need(zero.encrypt(bytes(12),b'',b'')==expected and zero.decrypt(bytes(12),expected,b'')==b'')
    try:zero.decrypt(bytes(12),expected[:-1]+bytes([expected[-1]^1]),b'')
    except Exception:return actual
    raise ValueError('AUTH_TEST')
def approved_profile():
    need(profile()=={'python':os.environ.get('DF_G2_CRYPTO_PYTHON'),'cryptography':os.environ.get('DF_G2_CRYPTO_VERSION'),'backend':os.environ.get('DF_G2_CRYPTO_BACKEND_SHA')})
def key():
    s=os.environ.pop('DF_G2_TRANSPORT_KEY');need(re.fullmatch('[a-f0-9]{64}',s));return bytes.fromhex(s)
def main():
    approved_profile();need('DEEPSEEK_API_KEY' not in os.environ)
    mode=sys.argv[1]
    if mode=='check-profile':print('DF175_CRYPTO_PROFILE_PASS');return
    trigger=os.environ['GITHUB_SHA'];fixture=sys.argv[2];run=os.environ['GITHUB_RUN_ID']
    if mode=='encrypt':
        root=pathlib.Path(os.environ['RUNNER_TEMP']);encrypted=root/'df-seq-encrypted';encrypted.mkdir(mode=0o700)
        put(encrypted/'audit.enc',seal(assemble(root/'df-seq-output'),key(),trigger,fixture,run))
        print('DF175_ENCRYPTED_AUDIT_PASS');return
    if mode=='decrypt':
        source=pathlib.Path(sys.argv[3]);dest=pathlib.Path(os.environ['RUNNER_TEMP'])/'df-seq-recovered'
        extract(open_sealed(safe_read(source,CAP+len(MAGIC)+28),key(),trigger,fixture,run),dest)
        print('DF175_AUTHENTICATED_AUDIT_RECOVERED');return
    raise ValueError('mode')
if __name__=='__main__':
    try:main()
    except BaseException:
        print('DF175_AUDIT_HOLD',file=sys.stderr);sys.exit(2)
