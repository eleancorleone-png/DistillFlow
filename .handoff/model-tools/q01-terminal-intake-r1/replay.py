from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import argparse, ctypes, subprocess, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import terminal_intake as D

PIN = "ab5686cf886e4126ff6d7a76ca9cf3233b43018fbf7f8f3024da1f25fc366543"
ARCHIVES = {
  "2485d59dc253c702a5f30f4b1c446f27a62f867f1e82cc3bdded282cdcae7960":"native-flat/backend_wire.h",
  "f0c11b307871969447bdb828ddd82e09231e4bde36177b93595313c90fe915a9":"staged/backend_wire.h",
}

def raw(ack=1,end=4,app=3,n=4):
    return (b"Q01END02"+b"N"*16+ack.to_bytes(8,"little")+end.to_bytes(8,"little")
            +b"X"*32+app.to_bytes(8,"little")+n.to_bytes(4,"little")+b"Y"*32)

def require(x,label):
    if not x: raise AssertionError(label)

def main():
    cmd=argparse.ArgumentParser()
    cmd.add_argument("archive",type=Path)
    p=cmd.parse_args().archive
    require(p.is_file() and p.stat().st_size<1024*1024,"archive bounds")
    data=p.read_bytes()
    name=ARCHIVES[sha256(data).hexdigest()]
    from io import BytesIO
    with ZipFile(BytesIO(data)) as z:
        require(z.getinfo(name).file_size==2207,"header length")
        h=z.read(name)
    require(sha256(h).hexdigest()==PIN,"header pin")
    valid=raw()
    cases=[valid,raw(app=4),raw(n=8192),raw(ack=0),raw(ack=3),raw(end=2),raw(n=0),raw(n=8193)]
    for a,b in ((0,8),(8,24),(40,72),(84,116)):
        cases.append(valid[:a]+b"\0"*(b-a)+valid[b:])
    cases+=[valid[:n] for n in (0,8,24,80,115)]+[valid+b"\0"]
    with TemporaryDirectory() as t:
        path=Path(t)
        (path/"backend_wire.h").write_bytes(h)
        (path/"shape.c").write_text('#include "backend_wire.h"\nint check(const unsigned char *p,size_t n){ return n==116 && q01b_terminal(p); }\n')
        subprocess.run(["cc","-std=c11","-shared","-fPIC","-Wall","-Werror","shape.c","-o","shape.so"],cwd=t,check=True)
        check=ctypes.CDLL(str(path/"shape.so")).check
        check.argtypes=(ctypes.c_char_p,ctypes.c_size_t)
        for b in cases:
            require(D.terminal_shape(b)==bool(check(b,len(b))),"C shape disagreement")
    ack=b"synthetic-only-original-sender-bytes"
    e=D.Expected(b"N"*16,sha256(valid).digest(),sha256(ack).digest())
    checks=[(valid,ack,e,"caller_pins_match_only_not_provenance"),
            (valid,ack,None,"missing_expected_pin"),
            (valid[:-1],ack,e,"terminal_shape"),
            (valid,ack,e._replace(attempt_nonce=b"Q"*16),"terminal_attempt_mismatch"),
            (raw(n=5),ack,e,"terminal_bytes_mismatch"),
            (valid,b"",e,"missing_or_oversized_raw_sender_ack"),
            (valid,b"X"*65537,e,"missing_or_oversized_raw_sender_ack"),
            (valid,b"synthetic control ACK only",e,"sender_ack_bytes_mismatch")]
    for a,b,c,want in checks:
        r=D.inspect(a,b,c)
        require(r==dict(reason=want,status="HOLD_NO_LINK",authority=False,linked=False,
                        dispatch=False,retry=False,cleanup_proven=False),want)
    print(f"{len(cases)} frozen C shape comparisons; {len(checks)} pin/HOLD cases; no production link")

if __name__=="__main__":
    main()
