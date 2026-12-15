"""R16 verified source-only pack using the existing R12 immutable exporter."""
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import json
import sys

HERE=Path(__file__).resolve().parent
HELPER=HERE/"candidate_pack_r12.py"
PIN="d28079583baec23f4f6119dd414953f1c6fc57c9e393b1820457925acc6ffa96"
MANIFEST="0fbcaecd1493ca8607aac83ed2d8f71bb36856be36ed853b21481ed0005b30c5"
REPLAY="c014960d2dc1a67aba8613729daf6a5d37ef3bdca041fbb543cecf813ec0fc15"
ARCHIVE="f631e9046819d94aebdc5dc4d22b42299cb635e34e5c6b2dc102be640be73872"

def core():
    if HELPER.resolve()!=HELPER or HELPER.stat().st_size>1048576:
        raise ValueError("fixed predecessor unavailable")
    body=HELPER.read_bytes().replace(b"\r\n",b"\n")
    if sha256(body).hexdigest()!=PIN:
        raise ValueError("fixed predecessor drift")
    spec=spec_from_file_location("fixed_r12_exporter",HELPER)
    base=module_from_spec(spec)
    exec(compile(body,str(HELPER),"exec"),base.__dict__)
    base.MANIFEST,base.REPLAY,base.ARCHIVE=MANIFEST,REPLAY,ARCHIVE
    base.DEST=HERE.parent/"w07-r16-candidate-sources.zip"
    base.EXTRAS={"candidate_pack_r12.py":PIN}
    return base

if __name__=="__main__":
    try:
        c=core()
        m,r,expected=c.inputs()
        if sys.argv[1:]==["--export"]:
            value=c.export(m,r,expected)
        elif sys.argv[1:]==["--check"]:
            value=c.verify(c.DEST,expected)
        else:
            raise ValueError("fixed export or check required")
        print(json.dumps(value,sort_keys=True))
    except Exception as exc:
        print(json.dumps({"status":"held","type":type(exc).__name__,"accepted":False}))
        raise SystemExit(1)
