"""Q01 bounded hosted Windows companion. Fixture only; no external inputs."""
import ctypes as C
from ctypes import wintypes as W
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import types
intake=types.ModuleType("terminal_intake")
parser=Path("terminal_intake.py").read_bytes()
if hashlib.sha256(parser).hexdigest()!="2389db6d4391bb79a7d97916153e4f0911acb8fe26d6780fe95472d37ae39efa":
    raise ValueError("parser drift")
exec(compile(parser,"terminal_intake.py","exec"),intake.__dict__)


def must(ok,label):
    if not ok:
        raise ValueError(label)


def api(name, ret, *args):
    fn=getattr(win,name)
    fn.argtypes=args
    fn.restype=ret
    return fn


must(sys.platform=="win32" and C.sizeof(C.c_void_p)==8,"windows x64 only")
win=C.WinDLL("kernel32.dll",use_last_error=True)
P=C.c_void_p
D=W.DWORD
H=W.HANDLE
S=W.LPCWSTR
create=api("CreateFileW",H,S,D,D,P,D,D,H)
link=api("CreateHardLinkW",W.BOOL,S,S,P)
info=api("GetFileInformationByHandleEx",W.BOOL,H,C.c_int,P,D)
flush=api("FlushFileBuffers",W.BOOL,H)
read=api("ReadFile",W.BOOL,H,P,D,C.POINTER(D),P)
write=api("WriteFile",W.BOOL,H,P,D,C.POINTER(D),P)
close=api("CloseHandle",W.BOOL,H)
BAD=H(-1).value
READ,WRITE,ATTR=0x80000000,0x40000000,0x80
SHARE_READ,SHARE_ALL=1,7
NEW,EXISTING=1,3
NO_FOLLOW=0x00200000
ROOT=Path.cwd()
NAMES=("anchor.bin","published.bin","twin.bin","twin-link.bin")


def ok(value):
    if not value:
        raise C.WinError(C.get_last_error())


def path(name):
    must(name in NAMES,"fixed names")
    return str(ROOT/name)


@contextmanager
def held(name,access=READ,share=SHARE_READ,mode=EXISTING):
    handle=create(path(name),access,share,None,mode,NO_FOLLOW,None)
    if handle==BAD:
        raise C.WinError(C.get_last_error())
    try:
        yield handle
    finally:
        ok(close(handle))


def query(handle,kind,n):
    buf=C.create_string_buffer(n)
    ok(info(handle,kind,buf,n))
    return buf.raw


def fid(handle):
    attrs,_=struct.unpack("<II",query(handle,9,8))
    must(not attrs & (0x400|0x10),"not a plain file")
    value=query(handle,18,24)
    must(any(value[8:]),"zero file id")
    return value


def status(handle):
    _,size,links,pending,folder=struct.unpack("<qqIBB2x",query(handle,1,24))
    must(not pending and not folder,"invalid object")
    return (size,links)


def sha(data):
    return hashlib.sha256(data).digest()


def frame(handle,n):
    data=C.create_string_buffer(n+1)
    got=D()
    ok(read(handle,data,n+1,C.byref(got),None))
    must(got.value==n,"read length")
    eof=C.create_string_buffer(1)
    ok(read(handle,eof,1,C.byref(got),None))
    must(got.value==0,"file EOF")
    return data.raw[:n]


def test():
    must(ROOT.name.startswith("df-q01-obj-") and not any((ROOT/n).exists() for n in NAMES),
         "fresh workspace")
    nonce=sha(b"Q01-cloud-synthetic-terminal-only")[:16]
    raw=struct.pack("<8s16sQQ32sQI32s",b"Q01END02",nonce,10,20,
                    sha(b"test-a"),15,1,sha(b"test-b"))
    ack=b"fixture only: not a sender transmission"
    expected=intake.Expected(nonce,sha(raw),sha(ack))
    # New diagnostics envelope, not an official W07 wire format.
    header=struct.pack(">8s16sQ32sI",b"Q1WTEST1",sha(b"attempt-obj-r1")[:16],
                       1,sha(b"keyset-obj-r1"),len(ack))
    packet=header+raw+ack
    must(len(raw)==116 and len(packet)<1024,"fixture")
    def parse(data):
        must(data[:len(header)]==header,"binding")
        body=data[len(header):]
        result=intake.inspect(body[:116],body[116:],expected)
        must(result["reason"]=="caller_pins_match_only_not_provenance" and
             result["authority"] is False and result["status"]=="HOLD_NO_LINK","intake")
    parse(packet)

    @contextmanager
    def pair(anchor,second):
        # Keep a metadata handle to the object during a change of share modes.
        # The bridge allows rename/write; this is NOT continuous write exclusion.
        with held(anchor,READ|WRITE,SHARE_READ,NEW) as wr:
            pin=fid(wr)
            must(status(wr)==(0,1),"new file")
            n=D()
            buf=C.create_string_buffer(packet)
            ok(write(wr,buf,len(packet),C.byref(n),None))
            must(n.value==len(packet),"write length")
            ok(flush(wr))
            must(status(wr)==(len(packet),1) and fid(wr)==pin,"writer")
            bridge_cm=held(anchor,ATTR,SHARE_ALL)
            # Enter bridge in the outer lifetime, before writer close.
            bridge=pins.enter_context(bridge_cm)
            must(fid(bridge)==pin,"initial bridge")
        ok(link(path(second),path(anchor),None))
        with held(anchor) as left,held(second) as right:
            def check():
                for fd in (left,right,bridge):
                    must(fid(fd)==pin and status(fd)==(len(packet),2),"held identity")
            check()
            first,second_data=frame(left,len(packet)),frame(right,len(packet))
            must(first==second_data==packet,"byte equality")
            parse(first)
            parse(second_data)
            yield pin,sha(first)
            check()

    def classify(expected_id,expected_hash,other_id,other_hash):
        if other_id!=expected_id:
            return "HOLD_OBJECT"
        if other_hash!=expected_hash:
            return "HOLD_BYTES"
        return "MATCH_FIXTURE_ONLY"

    from contextlib import ExitStack
    with ExitStack() as pins:
        with pair(*NAMES[:2]) as original,pair(*NAMES[2:]) as twin:
            must(original[0]!=twin[0] and original[1]==twin[1],"negative control")
            must(classify(*original,*twin)=="HOLD_OBJECT","twin accepted")
            must(classify(*original,original[0],sha(packet+b"!"))=="HOLD_BYTES","digest accepted")
            must(classify(*original,*original)=="MATCH_FIXTURE_ONLY","positive")
        try:
            with held(NAMES[0],READ|WRITE,SHARE_READ,NEW):
                raise ValueError("duplicate creation")
        except OSError as e:
            must(e.winerror==80,"not ERROR_FILE_EXISTS")
        with held(NAMES[1]) as readback:
            must(fid(readback)==original[0] and frame(readback,len(packet))==packet
                 and status(readback)==(len(packet),2),"post-denial readback")
    return dict(result="HELD_HARDLINK_FIXTURE_ONLY",file_id_info_bytes=24,
                anchors=2,links_each=2,opaque_ack_bytes=len(ack),terminal_bytes=len(raw),
                envelope_sha256=sha(packet).hex(),parse_checks=5,exact_eof_reads=5,
                duplicate_create_win32=80,final_readback=True,
                same_digest_different_object="HOLD_OBJECT",changed_digest="HOLD_BYTES")


if __name__=="__main__":
    print("DF_Q01_OBJECT_INNER "+json.dumps(test(),sort_keys=True))
