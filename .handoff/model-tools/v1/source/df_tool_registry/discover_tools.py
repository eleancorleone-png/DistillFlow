"""Deterministic, read-only discovery over freshly read local tool manifests."""
import argparse
import hashlib
import json
import re
import stat
import sys
from pathlib import Path

NAME=re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
FILE=re.compile(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,119}\.zip")
VERSION=re.compile(r"[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}")
SHA=re.compile(r"[0-9a-f]{64}")
LIMIT=16*1024*1024

def shape(test, value):
    return isinstance(value,str) and test.fullmatch(value) is not None

def unique(pairs):
    x={}
    for k,v in pairs:
        if k in x:
            raise ValueError("duplicate_field")
        x[k]=v
    return x

def ensure(p, is_dir=False):
    s=p.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s,"st_file_attributes",0)&0x400 or not (
        stat.S_ISDIR(s.st_mode) if is_dir else stat.S_ISREG(s.st_mode)
    ):
        raise ValueError("unsafe_or_nonregular")
    return s

def tag(s):
    return s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns

def read(p, limit):
    s=ensure(p)
    if s.st_size>limit:
        raise ValueError("size_limit")
    with p.open("rb") as f:
        import os
        if tag(os.fstat(f.fileno()))!=tag(s):
            raise ValueError("changed")
        b=f.read(limit+1)
        if len(b)!=s.st_size or tag(os.fstat(f.fileno()))!=tag(s):
            raise ValueError("changed")
    if tag(ensure(p))!=tag(s):
        raise ValueError("changed")
    return b

def discover(root, skills, candidate):
    if not root.is_absolute() or ".." in root.parts or root==Path(root.anchor):
        raise ValueError("use_exact_local_registry_root")
    if str(root).startswith(("//","\\\\")):
        raise ValueError("local_registry_only")
    for parent in reversed((root,*root.parents)):
        ensure(parent,True)
    chosen=[]
    for index,p in enumerate(root.iterdir()):
        if index>=128:
            raise ValueError("directory_entry_limit")
        if p.name.endswith(".tool.json"):
            chosen.append(p)
    if len(chosen)>32:
        raise ValueError("manifest_count_limit")
    rows,errors,cache={},[],{}
    for p in sorted(chosen):
        try:
            raw=read(p,32768)
            d=json.loads(raw,object_pairs_hook=unique)
            if not isinstance(d,dict) or set(d)!={"id","version","capabilities","package","sha256",
                "entry","usage","review"}:
                raise ValueError("invalid_manifest_fields")
            if not (shape(NAME,d["id"]) and shape(VERSION,d["version"]) and shape(FILE,d["package"])
                    and shape(SHA,d["sha256"]) and isinstance(d["capabilities"],list)
                    and 1<=len(d["capabilities"])<=16 and all(shape(NAME,k) for k in d["capabilities"])
                    and d["usage"] in ("local_helper","integration_candidate")
                    and d["review"] in ("not_independently_reviewed","independently_reviewed")
                    and isinstance(d["entry"],list) and 1<=len(d["entry"])<=10 and
                    all(isinstance(k,str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",k) for k in d["entry"])):
                raise ValueError("invalid_manifest_values")
            key=d["id"]
            if key in rows:
                rows[key]={"id":key,"status":"CONFLICT","readiness":"not_verified"}
                continue
            if d["package"] not in cache:
                try:
                    cache[d["package"]]=hashlib.sha256(read(root/d["package"],LIMIT)).hexdigest()
                except (OSError,ValueError):
                    cache[d["package"]]=None
            h=cache[d["package"]]
            status=("PACKAGE_VERIFIED" if h==d["sha256"] else
                    "PACKAGE_UNAVAILABLE" if h is None else "PACKAGE_HASH_MISMATCH")
            rows[key]=dict(d,status=status,readiness="requires_caller_environment_check")
        except (OSError,ValueError,TypeError,RecursionError):
            errors.append({"manifest":p.name,"status":"UNVERIFIED_MANIFEST"})
    output=[]
    for v in rows.values():
        if v["status"]=="CONFLICT" or (
            set(skills)<=set(v["capabilities"]) and (candidate or v["usage"]=="local_helper")
        ):
            output.append(v)
    return {"status":"INCOMPLETE" if errors or any(v["status"]!="PACKAGE_VERIFIED" for v in rows.values()) else "OK",
            "refresh":"read_current_manifests_on_every_query","tools":output,"errors":errors,
            "executed_any_tool":False,"registry_provenance_verified":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--registry",type=Path,required=True)
    p.add_argument("--capability",action="append",default=[])
    p.add_argument("--include-candidates",action="store_true")
    a=p.parse_args()
    try:
        if len(a.capability)>16 or not all(shape(NAME,x) for x in a.capability):
            raise ValueError("invalid_capability_query")
        answer=discover(a.registry,a.capability,a.include_candidates)
    except (ValueError,OSError) as e:
        print(json.dumps({"status":"REGISTRY_UNAVAILABLE","executed_any_tool":False}))
        return 2
    print(json.dumps(answer,indent=2))
    return 0

if __name__=="__main__":
    sys.exit(main())
