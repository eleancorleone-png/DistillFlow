"""Offline fixture only; compares emitted bytes to original Python digest."""
import ctypes as C
from hashlib import sha256
from pathlib import Path
import random
import json
import nc05_consume as original

api = C.CDLL(str(Path(__file__).with_name("codec.so"))).nc05_binding_fixture_bytes
api.argtypes = [C.c_uint, C.c_void_p, C.c_size_t, C.c_uint64, C.c_uint64, C.c_uint64, C.c_void_p, C.c_size_t]
api.restype = C.c_size_t
p = [bytes.fromhex(original.PROFILE), bytes.fromhex(original.SCHEDULE)]
p += [bytes([i])*32 for i in range(3,15)]
M = 2**63-1
def emit(pins,g,s,e,abi=1,cap=1019):
    data = b''.join(pins)
    out = C.create_string_buffer(b'?'*1020, 1020)
    size = api(abi,data,len(data),g,s,e,out,cap)
    assert out.raw[size:] == b'?'*(1020-size)
    return out.raw[:size]
def check(pins,g,s,e):
    value=emit(pins,g,s,e)
    expected=original._binding(original.Pins(1,*pins,g,s,e))
    assert sha256(value).digest()==expected
    assert json.loads(value)==["NC05.consume.v1",1,*[v.hex() for v in pins],g,s,e]
    return value
fixed=[
 ((1,1,2),965,"c9bb1cdf6136c02e0b26c6963ffcd648b13fc2aff0a725744afa99c1810bd5d4"),
 ((M-1,M-1,M),1019,"8b2966dc93668103309fdd88c47dffb6f34cc6b16b4b2ff2f270765afacf2a81"),
 ((1,9,10),966,"7f4ec1b52b9bbc66f83610aa66e949f8437cfe318201e3fc1f7a7bc48d7c89c5"),
]
for ints,n,ref in fixed:
    actual=check(p,*ints)
    assert len(actual)==n and sha256(actual).hexdigest()==ref
rng=random.Random(17)
for i in range(192):
    pins=p[:2]+[bytes(rng.randrange(256) for _ in range(32)) for _ in range(12)]
    if i==0:
        pins[8]=pins[10]
    if i==1:
        pins[2]=b"\x00"+pins[2][1:]
    start=rng.randint(1,M-1)
    check(pins,rng.randint(1,M-1),start,rng.randint(start+1,M))
reject=[]
for i in range(14):
    bad=p.copy()
    bad[i]=bytes(32)
    reject.append((bad,1,1,2,1))
for i in range(9,13):
    for j in range(i+1,13):
        bad=p.copy()
        bad[j]=bad[i]
        reject.append((bad,1,1,2,1))
for i in range(2):
    bad=p.copy()
    bad[i]=b"X"*32
    reject.append((bad,1,1,2,1))
reject.extend((p,g,s,e,a) for g,s,e,a in [(0,1,2,1),(M,1,2,1),(1,0,2,1),(1,2,2,1),(1,3,2,1),(1,1,M+1,1),(1,1,2,2)])
reject.append((p[:-1],1,1,2,1))
for pins,g,s,e,a in reject:
    assert emit(pins,g,s,e,a)==b""
    try:
        original._binding(original.Pins(a,*pins,g,s,e))
    except (ValueError,TypeError):
        pass
    else:
        raise AssertionError("reference unexpectedly accepted")
assert emit(p,1,1,2,cap=1018)==b""
print(json.dumps(dict(fixed=len(fixed),generated=192,paired_reject=len(reject),capacity_reject=1,
    os="Linux",scope="offline_codec_only",production_binding=False,windows_run=False)))
