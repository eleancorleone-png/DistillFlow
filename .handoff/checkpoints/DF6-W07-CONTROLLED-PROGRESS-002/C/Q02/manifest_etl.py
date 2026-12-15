"""Q02: manifest EVENT_HEADER compatibility on fixed, uncompressed ETL blocks.

One observed circular/independent-session transport profile. Physical order
is NOT delivery order. No claim that the original trace was complete, never
wrapped, or has a trusted session/STOP. GC diagnostics and the Kernel-File
projection share transport checks, NEVER a provider, decoder or trust path.
https://learn.microsoft.com/windows/win32/etw/logging-mode-constants
https://github.com/dotnet/runtime/blob/main/src/coreclr/vm/ClrEtwAll.man
https://learn.microsoft.com/dotnet/framework/performance/garbage-collection-etw-events
"""
from struct import Struct
from uuid import UUID

from etl_container import _join, _SYS, _TRACE64
from public_etl import header, need
from q02_intake import MAX_BYTES, digest
from source_join import _BUFFER, _HEADER

_MODE = 0x08000002
_CLR = UUID("E13C0D23-CCBC-4E12-931B-D9CC2EEE27E4").bytes_le
_START = Struct("<II8xH8x")  # GCStart_V2 Count, Depth, [Reason/Type], Instance, [ClientSequence]
_END = Struct("<IIH")        # GCEnd_V1 Count, Depth, Instance
# Other records: explicit envelope allowlist for this fixture only. Their
# payloads (including text and runtime details) are neither parsed nor copied
# into any output. Tuple: Version, Level, Opcode, Task, Keyword, observed sizes.
_AUX = {
    3:(1,4,132,1,1,(82,)), 4:(2,4,133,1,1,(190,)), 5:(1,4,134,1,1,(102,)),
    7:(1,4,136,1,1,(82,)), 8:(1,4,137,1,1,(82,)), 9:(1,4,10,1,1,(90,)),
    10:(4,5,11,1,1,(154,158,178,208)), 13:(1,4,15,1,1,(86,)),
    14:(1,4,19,1,1,(82,)), 29:(0,5,32,1,1,(98,)), 33:(0,5,36,1,1,(134,)),
    35:(0,4,35,1,1,(86,)), 187:(0,4,1,19,0,(283,)), 202:(0,4,202,1,1,(98,)),
    204:(3,4,204,1,1,(566,)), 205:(4,4,205,1,1,(162,)),
    208:(0,4,208,1,1,(116,)), 209:(0,5,209,1,1,(238,)),
}


def _transport(raw):
    need(type(raw) is bytes and _BUFFER.size <= len(raw) <= MAX_BYTES,"SIZE")
    stride, _, logger, filled, flags, kind = _BUFFER.unpack_from(raw)
    need((flags,kind)==(0x21,4) and logger and 4096 <= stride <= len(raw)
         and not stride%8 and not len(raw)%stride and 2 <= len(raw)//stride <= 256,
         "CONTAINER")
    origin, freq, duration = header(raw,filled,stride,expected_mode=_MODE)
    blocks = []
    for base in range(stride,len(raw),stride):
        n, _, tag, used, flags, kind = _BUFFER.unpack_from(raw,base)
        expected = 0x21 if base+stride==len(raw) else 0x20
        need((n,tag,flags,kind)==(stride,logger,expected,0)
             and _BUFFER.size < used <= stride and not used%8,"GENERIC")
        blocks.append((base,used))
    return stride, logger, origin, freq, duration, blocks


def _project(raw, plan, scope):
    stride, logger, origin, freq, duration, blocks = _transport(raw)
    need(logger == plan.logger and len(scope.expanded)==len(blocks)
         and all(entry is None for entry in scope.expanded),"BUFFER_SCOPE")
    base = _BUFFER.size+_SYS.size
    start, = Struct("<Q").unpack_from(raw,base+264)
    need((origin,start,freq)==(scope.origin_tick,scope.start_filetime,scope.frequency)
         and origin <= plan.first_tick <= plan.last_tick
         and (plan.last_tick-origin)*10_000_000 <= duration*freq,"CLOCK_SCOPE")
    size = _SYS.unpack_from(raw,_BUFFER.size)[2]
    try:
        name = raw[base+_TRACE64:_BUFFER.size+size].decode("utf-16-le").split("\0")[0]
    except UnicodeError:
        raise ValueError("LOGGER_ENCODING") from None
    need(name and digest(name.encode("utf-16-le")) == scope.logger_name_sha256,"LOGGER_SCOPE")
    # R7 commitments cover normalized generic buffers. Full raw bytes including
    # transport flags and header were pinned and independently compared in _join.
    return [raw[p:p+52]+b"\0\0"+raw[p+54:p+stride] for p,_ in blocks]


def join_manifest_projection(plan, read, **inputs):
    """Opt-in only. R8/9/10 signed-source entry points remain unchanged."""
    # Only the full, opt-in circular manifest transport can supply the
    # linked-item profile. Keys must still match both event windows.
    result = _join(_project,plan,read,_manifest_chain=True,**inputs)
    if result["reason"] == "SYNTHETIC_READ_PAIR_ONLY":
        result.update(container="bounded_circular_manifest",wrap_history_proven=False)
    return result


def inspect_gc(raw, expected_sha256):
    """Correlate GCStart_V2/GCEnd_V1 by PID, CLR instance, count and depth.

    Compare each pair's own QPC. No cross-buffer sort, elapsed estimate,
    provider callback, or inference of session completeness. Narrow profile:
    one PID and one CLR instance across the pairs. No identity claim.
    """
    out = dict(gate="HOLD_NOT_ARMABLE",accepted=False,qualified=False,arm=False,
               source_proven=False,original_host=False,kernel_file=False,etw_started=False,
               stopEffect="UNVERIFIED",matched=False)
    try:
        need(type(raw) is bytes and _BUFFER.size <= len(raw) <= MAX_BYTES,"SIZE")
        need(type(expected_sha256) is str and digest(raw)==expected_sha256,"FILE_PIN")
        _, _, origin, freq, duration, blocks = _transport(raw)
        count = 0
        starts, ends = {}, {}
        process = instance = None
        last = None
        interleaved = False
        for base,used in blocks:
            prev = None
            p,end = base+_BUFFER.size,base+used
            while p < end:
                need(count < 256 and p+_HEADER.size <= end,"RECORD_EXTENT")
                size,marker,flags,prop,pid,tick,provider,eid,v,ch,lv,op,task,key = _HEADER.unpack_from(raw,p)
                need((marker,flags,prop,ch,provider)==(0xC013,0,0,0,_CLR) and pid
                     and _HEADER.size < size <= end-p,"RECORD_HEADER")
                need(origin <= tick and (tick-origin)*10_000_000 <= duration*freq
                     and (prev is None or tick>=prev),"CLOCK")
                interleaved |= last is not None and tick < last
                prev = last = tick
                if process is None:
                    process = pid
                need(pid == process, "PROCESS")
                if eid in (1,2):
                    version, layout, target = (2,_START,starts) if eid==1 else (1,_END,ends)
                    need((v,lv,op,task,key,size)==(version,4,eid,1,1,_HEADER.size+layout.size),
                         "DESCRIPTOR")
                    n,depth,clr = layout.unpack_from(raw,p+_HEADER.size)
                    if instance is None:
                        instance = clr
                    need(clr and instance==clr and n and depth <= 2 and n not in target,"PAIR_KEY")
                    target[n] = (depth,tick)
                else:
                    aux = _AUX.get(eid)
                    need(aux and aux[:5]==(v,lv,op,task,key) and size in aux[5],"AUXILIARY")
                count += 1
                p += (size+7)&~7
        need(starts and starts.keys()==ends.keys(),"PAIR_COVERAGE")
        for n,(depth,tick) in starts.items():
            need(ends[n][0]==depth and ends[n][1]>tick,"PAIR_MISMATCH")
        out.update(matched=True,reason="MANIFEST_PAIRS_ONLY",buffers=len(blocks)+1,
                   system_records=2,event_count=count,gc_pairs=len(starts),
                   opaque_auxiliary=count-2*len(starts),cross_buffer_tick_reversal=interleaved)
    except ValueError as exc:
        out.update(reason=str(exc))
    return out
