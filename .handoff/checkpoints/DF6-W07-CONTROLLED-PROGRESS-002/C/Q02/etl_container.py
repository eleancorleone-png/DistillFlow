"""Bounded Q02 container port, NOT general ETL support.

Only a single plain System64 trace-header record and fixed-stride generic
data buffers. No trace API, path access, session trust, STOP or loss claim.
Raw containers have their own pin. R7 refs, offsets and commitments describe
the normalized data buffers *without* the file header, never the original file.
The caller supplies the independent association and exact XPRESS block sizes;
the association is checked for consistency, NOT authenticated here.

References:
https://learn.microsoft.com/windows/win32/api/evntrace/ns-evntrace-trace_logfile_header
https://github.com/microsoft/win32metadata/blob/main/generation/WinSDK/RecompiledIdlHeaders/shared/evntrace.h
https://github.com/fox-it/dissect.etl/blob/main/dissect/etl/{c_etl,etl,headers/logfile,headers/system}.py
https://learn.microsoft.com/windows/win32/api/compressapi/nf-compressapi-decompress
"""
import struct
import sys
from typing import NamedTuple

from buffer_stream import _chunks, join_buffer_streams
import kernel_decoder_r1 as kernel
from q02_intake import MAX_BYTES, digest
from source_join import _BUFFER, Expectation

_SYS = struct.Struct("<HHHH8xQ8x")  # version, marker, size, hook id, timestamp
_TRACE64 = 280
_COMPRESSED_MODE = 0x04000000
_RAW_XPRESS = 3 | (1 << 29)


class Scope(NamedTuple):
    file_sha256: str
    projected_refs_sha256: str
    binding: kernel.Binding
    logger_name_sha256: str  # UTF-16LE, no terminating NUL
    origin_tick: int
    start_filetime: int
    frequency: int
    expanded: tuple  # one (uncompressed payload length, SHA256) or None per data buffer


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _read(chunks):
    data = bytearray()
    for chunk in _chunks(chunks):
        _require(type(chunk) is bytes and chunk, "CHUNK")
        _require(len(chunk) <= MAX_BYTES - len(data), "BYTE_LIMIT")
        data.extend(chunk)
    return bytes(data)


def _expand(payload, expected):
    """Windows Compression API block mode requires EXACT original length."""
    _require(sys.platform == "win32" and sys.maxsize == 2**63-1, "XPRESS_UNAVAILABLE")
    import ctypes as c
    handle, count = c.c_void_p(), c.c_size_t()
    try:
        dll = c.WinDLL("cabinet.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
        create, run, close = dll.CreateDecompressor, dll.Decompress, dll.CloseDecompressor
        create.argtypes = [c.c_uint32, c.c_void_p, c.POINTER(c.c_void_p)]
        run.argtypes = [c.c_void_p, c.c_void_p, c.c_size_t, c.c_void_p,
                        c.c_size_t, c.POINTER(c.c_size_t)]
        close.argtypes = [c.c_void_p]
        out = c.create_string_buffer(expected)
        _require(create(_RAW_XPRESS, None, c.byref(handle)), "XPRESS_CREATE")
        try:
            ok = run(handle, payload, len(payload), out, expected, c.byref(count))
            _require(ok and count.value == expected, "XPRESS_DECODE")
        finally:
            _require(close(handle), "XPRESS_CLOSE")
        return out.raw
    except (AttributeError, OSError, c.ArgumentError):
        raise ValueError("XPRESS_API") from None


def _header(raw, plan, scope):
    _require(len(raw) >= _BUFFER.size, "TRUNCATED_HEADER")
    stride, _, logger, filled, flags, kind = _BUFFER.unpack_from(raw)
    _require(kind == 4 and flags == 0 and logger == plan.logger, "HEADER_TYPE")
    _require(4096 <= stride <= len(raw) and stride % 8 == 0 and len(raw) % stride == 0
             and 2 <= len(raw)//stride <= 256, "FILE_EXTENT")
    _require(_BUFFER.size + _SYS.size + _TRACE64 + 4 <= filled <= stride, "HEADER_EXTENT")
    version, marker, size, hook, tick = _SYS.unpack_from(raw, _BUFFER.size)
    _require((version, marker, hook) == (2, 0xC002, 0), "UNSUPPORTED_SYSTEM")
    _require(_SYS.size + _TRACE64 + 4 <= size and not size % 2
             and _BUFFER.size + ((size + 7) & ~7) == filled, "SYSTEM_EXTENT")
    p = _BUFFER.size + _SYS.size
    nominal, = struct.unpack_from("<I", raw, p)
    end, = struct.unpack_from("<Q", raw, p+16)
    mode, written, _, ptr, lost = struct.unpack_from("<5I", raw, p+32)
    freq, start, clock, dropped = struct.unpack_from("<QQII", raw, p+256)
    _require(mode in (1, 1 | _COMPRESSED_MODE) and ptr == 8, "FILE_MODE")
    _require(nominal == stride and written == len(raw)//stride
             and written == 1 + len(scope.expanded), "BUFFER_COUNT")
    _require(not lost and not dropped, "HEADER_LOSS")
    _require(clock == 1 and (tick, start, freq) ==
             (scope.origin_tick, scope.start_filetime, scope.frequency)
             and end >= start and tick <= plan.first_tick <= plan.last_tick
             and (plan.last_tick-tick)*10_000_000 <= (end-start)*freq, "CLOCK_SCOPE")
    try:
        names = raw[p+_TRACE64:_BUFFER.size+size].decode("utf-16-le").split("\0")
    except UnicodeError:
        raise ValueError("LOGGER_ENCODING") from None
    _require(len(names) == 3 and names[0] and not names[2]
             and digest(names[0].encode("utf-16-le")) == scope.logger_name_sha256, "LOGGER_SCOPE")
    return stride, mode


def _normalize(raw, plan, scope):
    stride, mode = _header(raw, plan, scope)
    pieces = []
    for idx, spec in enumerate(scope.expanded, 1):
        block = raw[idx*stride:(idx+1)*stride]
        n, _, logger, filled, flags, kind = _BUFFER.unpack_from(block)
        _require(n == stride and _BUFFER.size <= filled <= n, "DATA_EXTENT")
        _require(kind == 0 and flags in (0, 0x40) and logger == plan.logger, "DATA_TYPE")
        if not flags:
            _require(spec is None, "UNEXPECTED_EXPANSION")
            pieces.append(block)
            continue
        _require(mode & _COMPRESSED_MODE and type(spec) is tuple and len(spec) == 2,
                 "XPRESS_SCOPE")
        length, pin = spec
        _require(type(length) is int and 0 < length <= stride-_BUFFER.size and length % 8 == 0
                 and filled > _BUFFER.size and type(pin) is str and len(pin) == 64, "XPRESS_BOUNDS")
        decoded = _expand(block[_BUFFER.size:filled], length)
        _require(digest(decoded) == pin, "XPRESS_DIGEST")
        # Reconstitute only the projected region. Keep original bytes and
        # transport SHA separate; do not present a decoded offset as on disk.
        normalized = bytearray(stride)
        normalized[:_BUFFER.size] = block[:_BUFFER.size]
        struct.pack_into("<IH", normalized, 48, _BUFFER.size+length, 0)
        normalized[_BUFFER.size:_BUFFER.size+length] = decoded
        pieces.append(bytes(normalized))
    return pieces


def join_container(plan, read, *, scope, manifest, pin, sealed_chunks, readback_chunks,
                   seal_witness, read_witness, lifetime=None):
    return _join(_normalize,plan,read,scope=scope,manifest=manifest,pin=pin,
                 sealed_chunks=sealed_chunks,readback_chunks=readback_chunks,
                 seal_witness=seal_witness,read_witness=read_witness,lifetime=lifetime)


def _join(normalize, plan, read, *, scope, manifest, pin, sealed_chunks, readback_chunks,
          seal_witness, read_witness, lifetime=None, _manifest_chain=False):
    side = "SCOPE"
    try:
        _require(type(scope) is Scope and type(plan) is Expectation
                 and type(plan.request) is kernel.Pin and type(scope.expanded) is tuple
                 and 1 <= len(scope.expanded) <= 255 and kernel.uint(plan.logger,16)
                 and kernel.uint(plan.first_tick,64,0) and kernel.uint(plan.last_tick,64,0)
                 and all(kernel.uint(v,64) for v in (scope.frequency,scope.origin_tick,scope.start_filetime))
                 and all(type(v) is str and len(v) == 64 for v in (scope.file_sha256,
                    scope.logger_name_sha256, scope.projected_refs_sha256, plan.refs_sha256)),
                 "SCOPE")
        kernel.binding(scope.binding)
        kernel.binding(plan.request.binding)
        _require(scope.binding == plan.request.binding and type(pin) is bytes and 0 < len(pin) <= 16384
                 and scope.projected_refs_sha256 == plan.refs_sha256 == digest(pin), "BINDING")
        side = "SEAL"
        a = _read(sealed_chunks)
        _require(digest(a) == scope.file_sha256, "FILE_DIGEST")
        side = "READBACK"
        b = _read(readback_chunks)
        _require(a == b, "FILE_MISMATCH")
        side = "SEAL"
        left = normalize(a, plan, scope)
        side = "READBACK"
        right = normalize(b, plan, scope)
    except ValueError as exc:
        return dict(reason=str(exc), side=side, gate="HOLD_NOT_ARMABLE", accepted=False,
                    stopEffect="UNVERIFIED", authenticated=False, retry=False, arm=False,
                    kernel_capture=False, actual_etl_read=False, source_proven=False,
                    qualified=False, qualified_bytes=None)
    result = join_buffer_streams(plan, read, manifest=manifest, pin=pin,
                                 sealed_chunks=left, readback_chunks=right,
                                 seal_witness=seal_witness, read_witness=read_witness, lifetime=lifetime,
                                 _manifest_chain=_manifest_chain)
    if result["reason"] == "SYNTHETIC_READ_PAIR_ONLY":
        result.update(container="bounded_system64_generic", file_bytes=len(a),
                      compressed_blocks=sum(x is not None for x in scope.expanded),
                      clock_source_proven=False, container_binding_authenticated=False)
    return result
