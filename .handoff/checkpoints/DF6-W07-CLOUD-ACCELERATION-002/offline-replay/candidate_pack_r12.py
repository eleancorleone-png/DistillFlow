"""Export or check the R12 verified native fixture sources, never install/run."""
from hashlib import sha256
from pathlib import Path
import importlib.util
from io import BytesIO
import json
import os
import sys
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo

HERE=Path(__file__).resolve().parent
DEST=HERE.parent/"w07-r12-candidate-sources.zip"
MANIFEST="33aa64adaa60ec749a9852a0f3a4cd5ba5afbecb1a1a4451329fd47781277dd9"
REPLAY="9f67b9391efd6ba4dc93869abdfb6e350121e7c977ee8939213d14ac4ff515d8"
ARCHIVE="e1e42c01bf8d874fa64fbee313cf5933b11d3af3cd5ffe501f95aeae5688d7e0"
EXTRAS={
    "candidate_lifecycle_r10.py": "daae82d0119e702f6a9d6d195bc06dd5c5f6aa6d1131c24ee39b7cff30a4f565",
    "candidate_lifecycle_r12.py": "3008fd068816753846d68cba64820639da52c69b3a720c31c1939caeecefe344",
}
MAX_ITEM=1024*1024
MAX_ZIP=16*1024*1024


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def pinned(name, digest):
    p=HERE/name
    require(p.resolve()==p and p.is_file() and p.stat().st_size<=MAX_ITEM,"fixture input path")
    data=p.read_bytes().replace(b"\r\n",b"\n")
    require(sha256(data).hexdigest()==digest,"unexpected pinned input")
    return data


def inputs():
    manifest=pinned("sources.json",MANIFEST)
    replay=pinned("replay.py",REPLAY)
    pins=json.loads(manifest)
    expected={"sources.json":MANIFEST,"replay.py":REPLAY,**EXTRAS}
    require(set(pins)=={"dev","file"},"missing source roots")
    for root,p in pins.items():
        for k,digest in p["sha256"].items():
            require(all(part not in ("", ".", "..") for part in k.split("/"))
                    and "\\" not in k and ":" not in k and k.isascii(),"invalid path")
            expected[root+"/"+k]=digest
    return manifest,replay,expected


def verify(path, expected):
    require(path.resolve()==path and path.is_file() and path.stat().st_size<=MAX_ZIP,"package path")
    with path.open("rb") as f:
        raw=f.read(MAX_ZIP+1)
    require(len(raw)<=MAX_ZIP,"package size")
    with ZipFile(BytesIO(raw),"r") as z:
        entries=z.infolist()
        require([i.filename for i in entries]==sorted(expected),"package path set")
        for row in entries:
            require(row.compress_type==ZIP_STORED and row.file_size<=MAX_ITEM and
                    row.compress_size==row.file_size and row.external_attr>>16==0o100644,
                    "package entry")
            with z.open(row) as f:
                data=f.read(MAX_ITEM+1)
            require(sha256(data).hexdigest()==expected[row.filename],"package content")
    digest=sha256(raw).hexdigest()
    require(digest==ARCHIVE,"unexpected archive bytes")
    return {"status":"verified_source_only","source_inputs":len(expected)-2-len(EXTRAS),
            "manifest_sha256":MANIFEST,"archive_sha256":digest,
            "executed":False,"installed":False,"accepted":False}


def export(manifest,replay,expected):
    require(not os.path.lexists(DEST),"candidate pack already exists")
    # Import the already pinned entry from already checked bytes without
    # rediscovering a module via search path.
    spec=importlib.util.spec_from_file_location("df_r9_pinned",HERE/"replay.py")
    current=importlib.util.module_from_spec(spec)
    exec(compile(replay,str(HERE/"replay.py"),"exec"),current.__dict__)
    with tempfile.TemporaryDirectory(prefix="df-r9-pack-",dir=HERE.parent) as tmp:
        parent=Path(tmp)
        mirror=parent/"snapshot"
        report={}
        current.verified_snapshot(mirror,report)
        require(report["manifest_lf_sha256"]==MANIFEST,"snapshot manifest drift")
        candidate=parent/"pack.zip"
        with ZipFile(candidate,"x",allowZip64=False) as z:
            for path in sorted(expected):
                if path in ("sources.json","replay.py"):
                    payload=manifest if path=="sources.json" else replay
                elif path in EXTRAS:
                    payload=pinned(path,EXTRAS[path])
                else:
                    payload=(mirror/path).read_bytes()
                require(len(payload)<=MAX_ITEM,"package input exceeds bound")
                info=ZipInfo(path,date_time=(2020,1,1,0,0,0))
                info.create_system=3
                info.external_attr=0o100644<<16
                z.writestr(info,payload,compress_type=ZIP_STORED)
        result=verify(candidate,expected)
        # Publish on the same filesystem, without replacing any existing path.
        os.link(candidate,DEST)
    return result


if __name__=="__main__":
    try:
        m,r,expected=inputs()
        if sys.argv[1:]==["--export"]:
            result=export(m,r,expected)
        elif sys.argv[1:]==["--check"]:
            result=verify(DEST,expected)
        else:
            raise ValueError("fixed --export or --check mode required")
        print(json.dumps(result,sort_keys=True))
    except Exception as exc:
        print(json.dumps({"status":"held_check_destination","error":type(exc).__name__,
                          "executed":False,"installed":False,"accepted":False}))
        raise SystemExit(1)
