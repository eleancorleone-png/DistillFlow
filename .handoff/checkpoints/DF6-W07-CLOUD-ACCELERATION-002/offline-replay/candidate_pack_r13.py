"""R13 deterministic source bundle through the verified R12 exporter."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OLD=HERE/"candidate_pack_r12.py"
PIN="d28079583baec23f4f6119dd414953f1c6fc57c9e393b1820457925acc6ffa96"
MANIFEST="958508b8d3db73df62fbc61ffb659870c1fed527a0a91189ad9f9f05f9978fd0"
REPLAY="19e701d908d833eecd5365f27111f8e599c4d3d2e142f6799fdd34883cd03cbc"
ARCHIVE="92fcbea87a3327711f6014b7fae28d4174b617925641052e040f588cbff799b3"

def core():
    if OLD.resolve()!=OLD or OLD.stat().st_size>1048576:
        raise ValueError("fixed predecessor absent")
    payload=OLD.read_bytes().replace(b"\r\n",b"\n")
    if sha256(payload).hexdigest()!=PIN:
        raise ValueError("fixed predecessor drift")
    base=importlib.util.module_from_spec(importlib.util.spec_from_file_location("r12_pack",OLD))
    exec(compile(payload,str(OLD),"exec"),base.__dict__)
    base.MANIFEST,base.REPLAY,base.ARCHIVE=MANIFEST,REPLAY,ARCHIVE
    base.DEST=HERE.parent/"w07-r13-candidate-sources.zip"
    base.EXTRAS.update({"candidate_pack_r12.py":PIN,"candidate_lifecycle_r13.py":"b6ad482f3a2cb01abe0dc9b3cde333f1710652f2cc99446377f6948dab352ba1"})
    return base

def main():
    base=core()
    m,r,expected=base.inputs()
    if sys.argv[1:]==["--export"]:
        return base.export(m,r,expected)
    if sys.argv[1:]==["--check"]:
        return base.verify(base.DEST,expected)
    raise ValueError("fixed --export or --check required")

if __name__=="__main__":
    try:
        print(json.dumps(main(),sort_keys=True))
    except Exception as exc:
        print(json.dumps({"status":"held","type":type(exc).__name__,"accepted":False}))
        raise SystemExit(1)
