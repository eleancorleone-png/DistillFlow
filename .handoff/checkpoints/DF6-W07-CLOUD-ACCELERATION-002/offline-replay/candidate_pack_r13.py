"""R13 deterministic source bundle through the verified R12 exporter."""
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
OLD=HERE/"candidate_pack_r12.py"
PIN="d28079583baec23f4f6119dd414953f1c6fc57c9e393b1820457925acc6ffa96"
MANIFEST="5f1f4f4330519682badbffb8affecf1d3dd874cb92f13f3cb3ad810c717bc408"
REPLAY="19e701d908d833eecd5365f27111f8e599c4d3d2e142f6799fdd34883cd03cbc"
ARCHIVE="4aede86f789d2c65fee1ee12257952c50ed0c0326377937213fb4064a814d416"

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
    base.EXTRAS.update({"candidate_pack_r12.py":PIN,"candidate_lifecycle_r13.py":"ace886f264cc37b25f29807306d52c24675ff555e6f1a22bd52bd8e97b942d22"})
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
