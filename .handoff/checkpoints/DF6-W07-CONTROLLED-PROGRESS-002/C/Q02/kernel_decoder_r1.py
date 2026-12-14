"""Bounded synthetic x64 EVENT_RECORD projection. Never parse ETL, attach or authorize."""
import struct
from typing import NamedTuple

MANIFEST_RECEIPT = "bf1b7268bdfe83d06c9bf85ba746a52808beb11bf7a737284097ab631130244e"
GUID = "EDD08927-9CC4-4E65-B970-C2560FB5C289"
# (Id, Version, Channel, Level, Opcode, Task, Keyword) from TDH probe.
READ0 = (15,0,0,4,0,15,0x120)
READ1 = (15,1,0,4,0,15,0x120)
END0 = (24,0,0,4,0,24,0x60)
LAYOUT = {
    READ0: ("ByteOffset Irp ThreadId FileObject FileKey IOSize IOFlags", (10,16,16,16,16,8,8)),
    READ1: ("ByteOffset Irp FileObject FileKey IssuingThreadId IOSize IOFlags ExtraFlags", (10,16,16,16,8,8,8,8)),
    END0: ("Irp ExtraInformation Status", (16,16,8)),
}
WIDTH64 = {8:4, 10:8, 16:8}


class Binding(NamedTuple):
    # Supplied by fixture only; not fields supplied by the ETW provider.
    attempt: bytes
    generation: int
    source_session: bytes
    volume_file_id: bytes


class Record(NamedTuple):
    sidecar: Binding
    ordinal: int
    provider: str
    descriptor: tuple
    header_flags: int
    pid: int
    user_data_length: int
    user_data: bytes


class Pin(NamedTuple):
    binding: Binding
    read_version: int
    pid: int
    irp: int
    file_object: int
    file_key: int
    thread_field: int   # opaque V0 pointer; issuing TID in V1
    offset: int
    io_size: int
    extra_information: int   # raw fixture value, not a transferred byte claim


def require(ok):
    if not ok:
        raise ValueError("OUTSIDE_FIXED_CONTRACT")


def uint(x,bits,minimum=1):
    return type(x) is int and minimum<=x<1<<bits


def binding(b):
    require(type(b) is Binding and uint(b.generation,64))
    for raw,n in ((b.attempt,16),(b.source_session,16),(b.volume_file_id,24)):
        require(type(raw) is bytes and len(raw)==n and any(raw))
    require(any(b.volume_file_id[8:]))


def decode(r):
    require(type(r) is Record and type(r.provider) is str and r.provider==GUID)
    binding(r.sidecar)
    require(uint(r.ordinal,64) and uint(r.pid,32))
    require(type(r.descriptor) is tuple and len(r.descriptor)==7 and
            all(type(v) is int for v in r.descriptor) and r.descriptor in LAYOUT)
    # Only the synthetic 64_BIT_HEADER projection, no alternate header interpretations.
    require(type(r.header_flags) is int and r.header_flags==0x40)
    require(type(r.user_data) is bytes and uint(r.user_data_length,16) and
            len(r.user_data)==r.user_data_length)
    names,kinds=LAYOUT[r.descriptor]
    values={}
    pos=0
    for name,kind in zip(names.split(),kinds,strict=True):
        width=WIDTH64[kind]
        require(pos+width<=r.user_data_length)
        values[name]=struct.unpack_from("<Q" if width==8 else "<I",r.user_data,pos)[0]
        pos+=width
    require(pos==r.user_data_length)
    return values


def check(pin,records):
    out=dict(scope="synthetic_projection_only",gate="HOLD_SOURCE_SCOPE",
             authority=False,qualified=False,dispatch=False,acceptance=False,
             actual_kernel_capture=False,source_proven=False,fixture_match=False)
    try:
        require(type(pin) is Pin and type(records) is tuple and len(records)==2)
        binding(pin.binding)
        require(uint(pin.read_version,8,0) and pin.read_version<=1 and uint(pin.pid,32))
        require(all(uint(x,64) for x in (pin.irp,pin.file_object,pin.file_key)))
        require(uint(pin.thread_field,32 if pin.read_version else 64))
        require(uint(pin.offset,64,0) and uint(pin.io_size,32) and
                pin.io_size<=8192 and pin.offset+pin.io_size<=1<<64 and
                uint(pin.extra_information,64,0))
        a,b=records
        x,y=decode(a),decode(b)
        require(a.descriptor==(READ0,READ1)[pin.read_version] and b.descriptor==END0)
        require(a.ordinal==1 and b.ordinal==2 and a.pid==b.pid==pin.pid and
                a.sidecar==b.sidecar==pin.binding)
        require(x["Irp"]==y["Irp"]==pin.irp and x["FileObject"]==pin.file_object and
                x["FileKey"]==pin.file_key and x["ByteOffset"]==pin.offset and
                x["IOSize"]==pin.io_size and x["IOFlags"]==0 and
                x.get("ExtraFlags",0)==0 and y["Status"]==0 and
                y["ExtraInformation"]==pin.extra_information)
        require(x["IssuingThreadId" if pin.read_version else "ThreadId"]==pin.thread_field)
        out["fixture_match"]=True
    except ValueError:
        pass
    return out
