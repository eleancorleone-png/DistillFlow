"""Post-W06 Q01 R2 request producer. No socket, model, provider or historical input."""
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path
import json, re, sys

ROOT = Path(__file__).resolve().parent
CONTRACT = '42f1d56ec7436effc4f62052362b2889389b5e240617273ab3b4306e09257153'
if sha256((ROOT/'contracts.py').read_bytes()).hexdigest() != CONTRACT:
    raise RuntimeError('W06 contract mismatch')
sys.path.insert(0, str(ROOT))
from contracts import SyntheticRequest

def serialize(req):
    if (type(req) is not SyntheticRequest or req.schema_version != "1"
            or req.fixture_id != "DF-PERSONAL-Q01-CANDIDATE-R2"
            or req.text != "\u539f\u6587\nQ01-R2"):
        raise ValueError("unbound synthetic request")
    obj = dict(request=asdict(req), model=None, provider=None, transport="loopback_only")
    return json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("ascii")

def envelope(attempt, req):
    if type(attempt) is not str or not re.fullmatch("[0-9a-f]{32}", attempt):
        raise ValueError("bad attempt")
    body = serialize(req)
    return b"DFQ01R2:" + attempt.encode("ascii") + b":" + sha256(body).hexdigest().encode("ascii") + b":" + body

if __name__ == "__main__":
    req = SyntheticRequest("1","DF-PERSONAL-Q01-CANDIDATE-R2","\u539f\u6587\nQ01-R2")
    frame = envelope(sys.argv[1], req)
    with (ROOT/"request.bin").open("xb") as f:
        f.write(frame)
    if (ROOT/"request.bin").read_bytes() != frame:
        raise RuntimeError("producer readback mismatch")
