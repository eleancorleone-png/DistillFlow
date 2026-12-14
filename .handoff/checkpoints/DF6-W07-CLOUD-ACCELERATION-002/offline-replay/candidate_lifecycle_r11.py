"""Reuse the fixed R10 foreground lifetime with the R11 source pins, not SCM."""
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
R10="daae82d0119e702f6a9d6d195bc06dd5c5f6aa6d1131c24ee39b7cff30a4f565"
MANIFEST="045110ecb9d8825c2fec86b97b82ef87dca93bc7c2cd7fd5f3385f78c76a305c"
REPLAY="072b52a74ff366d10dade670386d60dfea27ab6a672f9bb599b6e3e5eb4d9f44"

def load():
    path=HERE/"candidate_lifecycle_r10.py"
    if path.resolve()!=path or not path.is_file() or path.stat().st_size>1024*1024:
        raise ValueError("fixed predecessor absent")
    with path.open("rb") as f:
        body=f.read(1024*1024+1).replace(b"\r\n",b"\n")
    if sha256(body).hexdigest()!=R10:
        raise ValueError("fixed predecessor drift")
    m=importlib.util.module_from_spec(importlib.util.spec_from_file_location("r10_lifecycle",path))
    exec(compile(body,str(path),"exec"),m.__dict__)
    m.MANIFEST_SHA,m.LAUNCHER_SHA=MANIFEST,REPLAY
    m.MARKER=".w07-r11-isolated.json"
    return m

def main(action):
    m=load()
    if action=="--exercise":
        return m.exercise()
    root=HERE.parent/"r11-isolated-workspace"
    options={"--install":"install","--status":"status","--start":"start","--health":"source_health","--uninstall":"uninstall"}
    if action not in options:
        raise ValueError("fixed isolated action required")
    if action=="--install" and not os.path.lexists(root):
        root.mkdir()
        try:
            return m.CandidateSandbox(root).install()
        except BaseException:
            if not any(root.iterdir()):
                root.rmdir()
            raise
    if action in ("--status","--uninstall") and not os.path.lexists(root):
        return "ABSENT"
    if action=="--status":
        m.plain(root,directory=True)
        if (root/".candidate-operation").is_dir():
            return "BUSY"
    return getattr(m.CandidateSandbox(root),options[action])()

if __name__=="__main__":
    try:
        if len(sys.argv)!=2:
            raise ValueError("one action required")
        print(json.dumps(main(sys.argv[1]),sort_keys=True))
    except Exception as e:
        out={"scope":"synthetic_only","status":"held","accepted":False,"error":type(e).__name__}
        if isinstance(e,(subprocess.CalledProcessError,subprocess.TimeoutExpired)):
            out.update(code=getattr(e,"returncode",None),stderr_sha256=sha256(e.stderr or b"").hexdigest())
        print(json.dumps(out,sort_keys=True))
        raise SystemExit(1)
