"""R13 portable installation regression through the verified R12/R10 core."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
old=HERE/"candidate_lifecycle_r12.py"
PIN="3008fd068816753846d68cba64820639da52c69b3a720c31c1939caeecefe344"
MANIFEST="5f1f4f4330519682badbffb8affecf1d3dd874cb92f13f3cb3ad810c717bc408"
REPLAY="19e701d908d833eecd5365f27111f8e599c4d3d2e142f6799fdd34883cd03cbc"

def main():
    if sys.argv[1:]!=["--exercise"] or old.resolve()!=old or old.stat().st_size>1048576:
        raise ValueError("fixed exercise only")
    payload=old.read_bytes().replace(b"\r\n",b"\n")
    if sha256(payload).hexdigest()!=PIN:
        raise ValueError("predecessor drift")
    core=importlib.util.module_from_spec(importlib.util.spec_from_file_location("r12_lifecycle",old))
    exec(compile(payload,str(old),"exec"),core.__dict__)
    core.MANIFEST,core.REPLAY=MANIFEST,REPLAY
    return core.main("--exercise")

if __name__=="__main__":
    try:
        print(json.dumps(main(),sort_keys=True))
    except Exception as exc:
        print(json.dumps({"status":"held","type":type(exc).__name__,"accepted":False}))
        raise SystemExit(1)
