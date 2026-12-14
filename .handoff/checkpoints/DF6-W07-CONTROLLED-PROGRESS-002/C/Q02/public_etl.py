"""Read-only, SHA-pinned System64 / TraceLogging structural compatibility.

A *separate* route from the Kernel-File Read/OpEnd decoder. Validating a
public TraceLogging file is not source qualification. Only counts leave this
port. No access to paths, network, ETW, callback identities or payload values.
Field widths: Windows SDK TraceLoggingProvider.h, enum TlgIn_t.
https://github.com/microsoft/win32metadata/blob/main/generation/WinSDK/RecompiledIdlHeaders/shared/TraceLoggingProvider.h
Wire overlays: the same project structs as etl_container and source_join.
https://github.com/fox-it/dissect.etl/blob/447821bb0431dcd6d637cf514ac8ee0c40741970/dissect/etl/c_etl.py
"""
from struct import Struct

from etl_container import _SYS, _TRACE64
from q02_intake import MAX_BYTES, digest
from source_join import _BUFFER, _HEADER, _ITEM

_U16 = Struct("<H")
_TRACE = Struct("<I12xQ8xII4xII204xQQII")
_WIDTH = {4:1, 5:2, 6:2, 7:4, 8:4, 10:8, 15:16, 17:8, 18:16}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def label(data, pos, end):
    stop = data.find(b"\0", pos, end)
    need(stop > pos and stop-pos <= 255, "METADATA_NAME")
    return stop+1


def schema(data):
    # No event tags, structs, arrays or chained OutType tags.
    need(len(data) >= 4 and data[2] == 0, "SCHEMA")
    at = label(data,3,len(data))
    fields = []
    while at < len(data):
        need(len(fields) < 64, "FIELD_COUNT")
        at = label(data,at,len(data))
        need(at < len(data), "FIELD_TYPE")
        kind = data[at]
        at += 1
        if kind & 128:
            need(kind == 132 and at < len(data) and data[at] in (2,3), "OUTTYPE")
            at += 1
            kind &= 127
        need(kind == 2 or kind in _WIDTH, "FIELD_TYPE")
        fields.append(kind)
    need(fields, "NO_FIELDS")
    return fields


def metadata(raw, pos, end):
    parts = []
    # Exactly these two on-disk items, not EVENT_RECORD pointers.
    for kind, link in ((12,1),(11,0)):  # PROVIDER_TRAITS, EVENT_SCHEMA_TL
        need(pos+_ITEM.size <= end, "ITEM_TRUNCATED")
        size, code, linkage, n = _ITEM.unpack_from(raw,pos)
        need((code,linkage) == (kind,link) and 2 <= n <= 4096 and
             size == (n+_ITEM.size+7)&~7 and pos+size <= end, "ITEM")
        start = pos+_ITEM.size
        need(_U16.unpack_from(raw,start)[0] == n, "ITEM_LENGTH")
        parts.append(raw[start:start+n])
        pos += size
    traits, info = parts
    need(label(traits,2,len(traits)) == len(traits), "PROVIDER_TRAITS")
    return pos, (traits,info)


def header(raw, filled, stride, *, expected_mode=0):
    p = _BUFFER.size
    need(p+_SYS.size <= filled <= stride, "HEADER_EXTENT")
    version, marker, size, hook, origin = _SYS.unpack_from(raw,p)
    need((version,marker,hook)==(2,0xC002,0) and not size%2
         and _SYS.size+_TRACE64+4 <= size <= filled-p, "SYSTEM_HEADER")
    base = p+_SYS.size
    nominal,end,mode,written,ptr,lost,freq,start,clock,dropped = _TRACE.unpack_from(raw,base)
    need((nominal,mode,written,ptr,clock)==(stride,expected_mode,len(raw)//stride,8,1)
         and not lost and not dropped and freq and start <= end, "TRACE_HEADER")
    # Validate the two terminated wide strings without decoding names or paths.
    names = 0
    for i in range(base+_TRACE64,p+size,2):
        if raw[i:i+2] == b"\0\0":
            names += 1
    need(names == 2 and raw[p+size-2:p+size] == b"\0\0", "NAMES")
    p += (size+7)&~7
    # The fixture carries one more System64 record. Only its envelope is
    # recognized; do not interpret its body as an event, timestamp or STOP.
    need(filled-p == 80 and _SYS.unpack_from(raw,p)[:4] == (2,0xC002,80,0x50), "SYSTEM_TAIL")
    return origin, freq, end-start


def inspect_tracelogging(raw, expected_sha256):
    out = dict(gate="HOLD_NOT_ARMABLE",accepted=False,qualified=False,arm=False,
               source_proven=False,original_host=False,kernel_file=False,etw_started=False,
               stopEffect="UNVERIFIED",matched=False)
    try:
        need(type(raw) is bytes and _BUFFER.size <= len(raw) <= MAX_BYTES,"SIZE")
        need(type(expected_sha256) is str and digest(raw) == expected_sha256,"FILE_PIN")
        stride, _, logger, filled, flags, kind = _BUFFER.unpack_from(raw)
        need((flags,kind)==(0x21,4) and logger and 4096 <= stride <= len(raw)
             and not stride%8 and not len(raw)%stride and 2 <= len(raw)//stride <= 256,
             "CONTAINER")
        origin, freq, duration = header(raw,filled,stride)
        signature = None
        count = 0
        for base in range(stride,len(raw),stride):
            n, _, tag, used, flags, kind = _BUFFER.unpack_from(raw,base)
            need((n,tag,flags,kind)==(stride,logger,0x21,0)
                 and _BUFFER.size <= used <= stride and not used%8, "GENERIC")
            p, end = base+_BUFFER.size, base+used
            while p < end:
                need(count < 256 and p+_HEADER.size <= end,"RECORD_EXTENT")
                size,marker,flags,prop,_,tick,provider,*desc = _HEADER.unpack_from(raw,p)
                need((marker,flags,prop)==(0xC013,1,0) and any(provider)
                     and tuple(desc)==(0,0,11,5,0,0,0)
                     and _HEADER.size < size <= end-p,"RECORD_HEADER")
                need(tick >= origin and (tick-origin)*10_000_000 <= duration*freq,"CLOCK")
                stop = p+size
                at, meta = metadata(raw,p+_HEADER.size,stop)
                if signature is None:
                    signature = (provider,meta)
                    fields = schema(meta[1])
                need(signature == (provider,meta),"SCHEMA_DRIFT")
                for t in fields:
                    if t == 2:
                        nul = raw.find(b"\0",at,stop)
                        need(nul >= 0,"ANSI")
                        at = nul+1
                    else:
                        at += _WIDTH[t]
                    need(at <= stop,"PAYLOAD_SHORT")
                need(at == stop,"PAYLOAD_SUFFIX")
                count += 1
                p += (size+7)&~7
        need(count,"EMPTY")
        out.update(matched=True,buffers=len(raw)//stride,system_records=2,
                   event_count=count,field_count=len(fields),field_extents=count*len(fields),
                   extension_count=count*2,reason="STRUCTURE_ONLY")
    except ValueError as exc:
        out.update(reason=str(exc))
    return out
