"""Verify the ZIP's unpacked listed files; no network, subprocess, or host probe."""
import hashlib,json
from pathlib import Path,PurePosixPath

root=Path(__file__).parent.resolve()
manifest=root/"SHA256SUMS.json"
def read(path,maximum):
    with path.open("rb") as f:
        b=f.read(maximum+1)
    if len(b)>maximum:
        raise ValueError("oversize")
    return b

def main():
    m=json.loads(read(manifest,100_000))
    names=set()
    count=0
    for row in m["files"]:
        name=row["path"]
        p=PurePosixPath(name)
        if (not isinstance(name,str) or p.is_absolute() or ".." in p.parts or
                "\\" in name or ":" in name or p.as_posix()!=name or name in names or
                not 0<=row["bytes"]<=2_097_152):
            raise ValueError("bad manifest path")
        names.add(name)
        candidate=root.joinpath(*p.parts)
        if candidate.resolve(strict=True)!=candidate or not candidate.is_file():
            raise ValueError("not a plain packaged file")
        b=read(candidate,row["bytes"])
        if len(b)!=row["bytes"] or hashlib.sha256(b).hexdigest()!=row["sha256"]:
            raise ValueError("file mismatch")
        count+=1
    if count==0: raise ValueError("empty")
    print(json.dumps(dict(status="PACKAGE_BYTES_MATCH",files=count,
        source_commit=m["source_commit"],original_host_probed=False,
        dispatch_authorized=False,personal_acceptance=False),sort_keys=True))
    return 0
try:
    raise SystemExit(main())
except (ValueError,KeyError,TypeError,OSError,RuntimeError):
    print('{"status":"HOLD_PACKAGE_INTEGRITY","dispatch_authorized":false}')
    raise SystemExit(2)
