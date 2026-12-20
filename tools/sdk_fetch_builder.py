"""Build only the fixed CI SDK from reviewed public PyPI wheel bytes."""
import hashlib,json,re,sys,urllib.request
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_STORED
def check(x):
    if not x: raise ValueError('SDK_SOURCE_HOLD')
def sha(b): return hashlib.sha256(b).hexdigest()
def build(target,lock,inventory,wheel_root=None):
    lock=lock.read_bytes()
    inventory=inventory.read_bytes()
    check(sha(lock)=='3bae1c0c4cc44c00bc2d3fe94e5c2ac3eeff3e703827683f616d1aff0d6ae92d' and
          sha(inventory)=='0aadb4d8ef51843682d54ff46ac7cc949626b6329d4790209b932c0743421c1c')
    inv=json.loads(inventory)
    match=re.compile(r'([a-z0-9-]+) @ (https://files\.pythonhosted\.org/packages/[a-f0-9/]+/([A-Za-z0-9_+.-]+\.whl)) --hash=sha256:([0-9a-f]{64})')
    rows=[match.fullmatch(line) for line in lock.decode('ascii').splitlines()]
    check(len(rows)==32 and all(rows) and len({m[1] for m in rows})==32)
    pins=inv['sdk_files']
    check(len(pins)==len({k.casefold() for k in pins})==1177 and
          all(all(re.fullmatch(r'[A-Za-z0-9_.+ -]+',p) and p not in ('.','..') and
                  not p.endswith(('.', ' ')) for p in k.split('/')) for k in pins))
    def fetch(m):
        _,url,leaf,digest=m.groups()
        if wheel_root is None:
            with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'DistillFlow pinned SDK witness'}),timeout=45) as resp:
                check(resp.geturl()==url and resp.status==200)
                raw=resp.read(30000001)
        else:
            raw=(wheel_root/leaf).read_bytes()
        check(0<len(raw)<=30000000 and sha(raw)==digest)
        seen={}
        with ZipFile(BytesIO(raw)) as z:
            for f in z.infolist():
                if f.filename in pins:
                    check(f.filename not in seen and f.file_size==pins[f.filename]['bytes'])
                    body=z.read(f)
                    check(sha(body)==pins[f.filename]['sha256'])
                    seen[f.filename]=body
        return seen
    full={}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for part in pool.map(fetch,rows):
            check(not set(part)&set(full))
            full.update(part)
    check(set(full)==set(pins))
    with ZipFile(target,'x',compression=ZIP_STORED) as archive:
        for k,v in sorted(full.items()):
            row=ZipInfo(k,date_time=(1980,1,1,0,0,0))
            row.create_system=3;row.external_attr=0o100444<<16
            archive.writestr(row,v)
    byte=target.read_bytes()
    check(len(byte)==42614059 and sha(byte)=='4f406c5357a9e1ceba626a5d45fe03f574feca555c0cb1833693d30e945f4329')
if __name__=='__main__':
    check(len(sys.argv) in (4,5))
    build(*(Path(a) for a in sys.argv[1:]))
