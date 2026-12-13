"""Q02: compare the returned range of the pinned private user-provider short read.
No ETL parser, path selector, kernel event, source authorization or qualified output.
"""
from hashlib import sha256
from struct import Struct
from typing import NamedTuple
import json, re

CAPTURE="c9cfb0250d3f7e8f77928989f6b4d2a12c282d5b"
RUN="49149590512"
JOB=151193174731
WORKFLOW="1d534fb834b6e0268f70503b473b550ba3e6b1affcdad3b1d58ae8cef5d49468"
RECEIPT="4aea3c5d7a535d41b36fb2a4d99e4645fdcc6fd7a3a103dc6c210bdcc712badb"
SOURCE="2994002E23A1E8FC7B7AB26B3EC36623242971BEC87C0CED5484BFD3FD1B5E04"
FIXTURE=bytes((i*13+(i>>8))&255 for i in range(4096))
MARKER=Struct("<16s24sIIII32s")  # native LE nonce, FILE_ID_INFO, fields, read digest
HOLD=dict(gate="HOLD_SOURCE_SCOPE",qualified=False,authenticated=False,
          kernel_capture=False,actual_consumer_handle_verified=False,
          raw_etl_replayed=False,qualified_bytes=None,arm=False,retry=False)

def need(ok,why):
    if not ok: raise ValueError(why)

def bind_range(source,returned_data,offset,requested,returned,digest):
    """All offsets are byte offsets; result interval is half open and diagnostic."""
    need(type(source) is bytes and source==FIXTURE,"fixture")
    need(all(type(x) is int for x in (offset,requested,returned)) and
         (offset,requested,returned)==(3072,8192,1024),"shape")
    end=offset+returned
    need(returned<requested and end==len(source),"not_short_eof")
    need(type(returned_data) is bytes and len(returned_data)==returned and
         source[offset:end]==returned_data,"read_range")
    need(type(digest) is bytes and sha256(returned_data).digest()==digest,"digest")
    return dict(returned_interval=[offset,end],observed_bytes=returned,
                unreturned_requested_bytes=requested-returned,returned_sha256=digest.hex())

def archive(receipt,workflow):
    """Byte-exact historical projection. No raw sample can be appended after the fact."""
    need(type(receipt) is bytes and type(workflow) is bytes and len(receipt)<8192 and
         len(workflow)<32768 and sha256(receipt).hexdigest()==RECEIPT and
         sha256(workflow).hexdigest()==WORKFLOW,"archive_pin")
    b=json.loads(receipt)
    r=b["receipt"]
    cpp=workflow.rsplit(b"            @'\n",1)[1].split(b"\n          '@ | Set-Content probe.cpp -Encoding ascii",1)[0]
    text=b"".join(l[10:]+b"\r\n" for l in cpp.split(b"\n"))
    need(b["job_id"]==JOB and b["run_id"]==int(RUN) and r["run"]==RUN and
         b["tested_commit"]==r["sha"]==CAPTURE and
         sha256(text).hexdigest().upper()==r["source_sha256"]==SOURCE,"source_pin")
    line=r["diagnostics"][3]
    m=re.fullmatch(r"offset=(\d+) requested=(\d+) returned=(\d+) calls=1 sha256=([a-f0-9]{64})",line)
    need(m and [int(x) for x in m.groups()[:3]]==
         [r["offset"],r["requested"],r["returned"]] and
         r["code"]==0 and r["same_held_input"] is True and r["distinct_etl"] is True and
         r["event_matches"]==r["fixture_readfile_calls"]==1,"read_claim")
    v=bind_range(FIXTURE,FIXTURE[r["offset"]:],r["offset"],r["requested"],r["returned"],bytes.fromhex(m[4]))
    return dict(HOLD,**v,scope="offline_recompute_fixture_slice_from_pinned_report",
                capture_commit=CAPTURE,run=RUN,job=JOB,source_sha256=SOURCE,
                fixture_regenerated=True,real_raw_bytes_supplied=False,
                missing_originals=["raw_marker_88","nonce","input_FILE_ID_INFO","etl_FILE_ID_INFO",
                                   "etl_sha256","raw_etl","independent_attempt_pin"],
                retroactive_join_allowed=False)

class LabPin(NamedTuple):
    attempt:bytes
    generation:int
    provider:bytes
    nonce:bytes
    input_id:bytes
    etl_id:bytes
    pid:int
    tid:int
    etl_sha256:bytes
    etl_size:int

class LabEvent(NamedTuple):
    attempt:bytes
    generation:int
    provider:bytes
    pid:int
    tid:int
    event_id:int
    version:int
    payload:bytes

def lab(pin,event,input_id,etl_id,source,data,sealed,reread):
    """Synthetic sidecar consistency only; a caller controls both pins and reports.
    No run ID is accepted here. ETL-side test bytes are opaque and never decoded.
    """
    out=dict(HOLD,scope="synthetic_sidecar_only",fixture_match=False)
    def raw(b,n):
        return type(b) is bytes and len(b)==n and any(b)
    try:
        need(type(pin) is LabPin and type(event) is LabEvent,"types")
        need(all(raw(x,16) for x in (pin.attempt,pin.provider,pin.nonce,event.attempt,event.provider))
             and len({pin.attempt,pin.provider,pin.nonce})==3,"attempt")
        for obj in (pin.input_id,pin.etl_id,input_id,etl_id):
            need(raw(obj,24) and any(obj[:8]) and any(obj[8:]),"file_id")
        need(input_id==pin.input_id and etl_id==pin.etl_id and input_id!=etl_id,"object")
        for obj in (event,pin):
            need(type(obj.generation) is int and 0<obj.generation<2**64 and
                 all(type(x) is int and 0<x<2**32 for x in (obj.pid,obj.tid)),"numbers")
        need(event[:5]==(pin.attempt,pin.generation,pin.provider,pin.pid,pin.tid) and
             all(type(x) is int and x==1 for x in (event.event_id,event.version)),"event")
        need(raw(event.payload,MARKER.size),"sample")
        nonce,obj,n,off,req,got,dig=MARKER.unpack(event.payload)
        need((nonce,obj,n)==(pin.nonce,input_id,len(FIXTURE)),"marker")
        v=bind_range(source,data,off,req,got,dig)
        need(type(pin.etl_size) is int and 0<pin.etl_size<=2097152 and raw(pin.etl_sha256,32)
             and type(sealed) is bytes and type(reread) is bytes and
             len(sealed)==len(reread)==pin.etl_size and sealed==reread and
             sha256(sealed).digest()==pin.etl_sha256,"opaque_seal")
        out.update(v,fixture_match=True)
    except ValueError as exc:
        out["reason"]=str(exc)
    return out
