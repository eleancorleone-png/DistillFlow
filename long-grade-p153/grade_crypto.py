"""Trusted separate encryption/decryption; public workflow receives only ciphertext."""
import hashlib,json,io,os,re,sys,zipfile,pathlib,stat
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
M=b'DF-LONG-GRADE/1\0';CAP=4*1024*1024
def need(x):
    if not x:raise RuntimeError('HOLD_GRADE_CRYPTO')
def H(b):return hashlib.sha256(b).hexdigest()
def aad(trial,manifest):
    need(re.fullmatch('[a-f0-9]{40}',trial) and re.fullmatch('[a-f0-9]{64}',manifest))
    return M+trial.encode()+b':' +manifest.encode()
def seal(raw,key,trial,manifest):
    need(0<len(raw)<=CAP);nonce=os.urandom(12);return M+nonce+AESGCM(key).encrypt(nonce,raw,aad(trial,manifest))
def decrypt(raw,key,trial,manifest):
    need(raw.startswith(M) and len(M)+28<len(raw)<=CAP+len(M)+28)
    i=len(M);return AESGCM(key).decrypt(raw[i:i+12],raw[i+12:],aad(trial,manifest))
def unpack(raw,dest,pin):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries=z.infolist();names=[v.filename for v in entries];need(len(names)==len(set(names)) and 1<=len(names)<=64 and 'manifest.json' in names)
        need(all(re.fullmatch(r'[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*',n) and all(t not in ('.','..') for t in n.split('/')) for n in names))
        need(all(v.create_system==3 and v.external_attr>>16==0o100600 and not v.is_dir() and v.compress_type==zipfile.ZIP_STORED and 0<=v.file_size<=65536 for v in entries) and sum(v.file_size for v in entries)<=CAP)
        def unique(rows):
            x=dict(rows);need(len(x)==len(rows));return x
        m=z.read('manifest.json');need(H(m)==pin);doc=json.loads(m,object_pairs_hook=unique)
        need(set(doc)=={'schema','trial_run_id','trial_commit','slots','files'} and doc['schema']=='DF-PAIRED-PRIVATE-GRADE/1' and set(doc['files'])==set(names)-{'manifest.json'})
        fixed={'manifest.json','grade_entry.py','grader/grade.py','grader/lifetime.py','grader/supervisor.py','grader/case_worker.py','oracle/oracle.py','oracle/oracle_worker.py','trusted/storage.py'}
        source={'storage.py','continuity.py','current_reader.py','read_history.py','test_kit.py','unit.py','integration.py','v16.py','v16_cli.py','test_v16.py','notes.md'}
        for n in names:
            parts=n.split('/')
            need(n in fixed or len(parts)==3 and parts[0]=='slots' and parts[1] in ('SLOT_A','SLOT_B') and parts[2] in source)
        for n,r in doc['files'].items():b=z.read(n);need(r=={'sha256':H(b),'size':len(b)})
        need(not dest.exists() and not dest.is_symlink() and dest.parent.resolve()==dest.parent.absolute())
        dest.mkdir(mode=0o700)
        for n in names:
            p=dest/n;p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
            with os.fdopen(os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:f.write(z.read(n))
def main():
    p=pathlib.Path(sys.argv[1]);cipher=p.read_bytes();need(H(cipher)==sys.argv[2])
    key=os.environ.pop('DF_G2_TRANSPORT_KEY');need(re.fullmatch('[a-f0-9]{64}',key));key=bytes.fromhex(key)
    dest=pathlib.Path(os.environ['RUNNER_TEMP'])/'df-long-grade'
    unpack(decrypt(cipher,key,sys.argv[3],sys.argv[4]),dest,sys.argv[4]);print('DF_LONG_GRADE_PACKAGE_AUTHENTICATED')
if __name__=='__main__':
    try:main()
    except Exception:print('DF_LONG_GRADE_CRYPTO_HOLD',file=sys.stderr);sys.exit(3)
