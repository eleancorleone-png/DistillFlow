"""Q02 offline-only adapter. Single trusted caller, empty retained private root.

The native sink prepays every producer control, raw byte, and peer projection
before bp.produce can claim an attempt. Two Linux OpenSSL DER scratch pairs
are charged conservatively; Windows uses in-memory CNG. No limit here covers
filesystem metadata, device writes, unrelated process I/O, tooling, an
external provider or elapsed time. Callbacks in this profile are inert
in-memory projections; they receive no writer. A live ETW producer is not
interposable by this API and is always refused. No actual STOP or release.
"""
import ctypes as c
from hashlib import sha256
import os
from pathlib import Path
import stat
from struct import pack
import sys

import bounded_producer as bp
from signed_source import _valid
from source_join import Observation

SIDE = "q02-peer-projection-r16.bin"
_NAMES = ("intent", "opened", "capture.bin", "stop-intent", "closed", "terminal", SIDE)
# signed_source._openssl: one 27+64 byte public DER and one <=72 byte
# signature DER per call. bp.produce verifies at most twice. No preflight
# credential files in the native Windows backend.
SCRATCH = 0 if sys.platform == "win32" else 2 * (91 + 72)


def _u(n, maximum=2**64-1):
    bp._check(type(n) is int and 0 <= n <= maximum)
    return n


def configure(lib):
    """Trusted, already pinned and loaded local library; no path resolution."""
    ptr, u64, u32 = c.c_void_p, c.c_uint64, c.c_uint32
    lib.q02_reserve.argtypes = (u64, u64, u64, u32)
    lib.q02_reserve.restype = ptr
    lib.q02_emit.argtypes = (ptr, c.c_ssize_t, u32, c.c_char_p, u64)
    lib.q02_emit.restype = c.c_int
    lib.q02_finish.argtypes = (ptr,)
    lib.q02_finish.restype = c.c_int
    lib.q02_live_deficit.argtypes = (u32, u32, u32)
    lib.q02_live_deficit.restype = u32
    return lib


class NativeWriter:
    """One synchronous owner. Never pass this object to a peer or run concurrently."""
    __slots__ = ("lib", "handle")

    def __init__(self, lib, total, raw, side, recovery):
        self.lib = lib
        bp._check(type(recovery) is bool and _u(total) >= SCRATCH)
        self.handle = lib.q02_reserve(total-SCRATCH, _u(raw), _u(side), recovery)
        bp._check(self.handle)

    def write(self, stream, data):
        bp._check(self.handle and type(data) is bytes and data)
        slot = _NAMES.index(Path(stream.name).name)
        handle = stream.fileno()
        if sys.platform == "win32":
            import msvcrt
            handle = msvcrt.get_osfhandle(handle)
        bp._check(self.lib.q02_emit(self.handle, handle, slot, data, len(data)) == 1)
        return len(data)

    def finish(self):
        token, self.handle = self.handle, None
        return bool(token and self.lib.q02_finish(token) == 1)


def _plan(total, recovery, index, read, proof, sealed_chunks):
    # This is an untrusted shape until v3 + both R15 comparisons succeed.
    bp._check(type(recovery) is bool and type(read) is Observation
              and type(read.returned_data) is bytes and 0 < len(read.returned_data) <= bp.MAX_BYTES
              and type(index) is tuple and len(index) == 2
              and all(type(row) is bp.Row and type(row.sha256) is str
                      and len(row.sha256) == 64 for row in index)
              and type(proof.signature_rs) is bytes and len(proof.signature_rs) == 64
              and type(sealed_chunks) is tuple and 0 < len(sealed_chunks) <= bp.MAX_BYTES
              and all(type(p) is bytes and p for p in sealed_chunks))
    raw = sum(map(len, sealed_chunks))
    bp._check(0 < raw <= bp.MAX_BYTES)
    primary = raw + (173 if recovery else 99)
    # Observation projection, not an independent authority. Includes the
    # exact signed generation and return bytes (NOT the requested length),
    # physical index and signature commitment; no second copy of the trace.
    side = (b"Q02.TEST.PEER.16\0" +
            pack("<B6Q", recovery, _u(total), primary, _u(read.binding.generation),
                 _u(read.offset), _u(read.requested), len(read.returned_data)) +
            sha256(proof.signature_rs).digest() +
            b"".join(pack("<5Q", *(_u(v) for v in row[:5])) + bytes.fromhex(row.sha256)
                     for row in index) + read.returned_data)
    return raw, primary, side


def produce(root, lib, *, total, recovery, observe_read, index, current, proof,
            live_properties=None, **packet):
    """Offline candidate only. Never dispatch if a native session is requested.

    The actual controlled write path uses one serial token. No fallback to
    Python writes after native refusal. A failed/incomplete attempt retains
    its namespace; it is never rolled back into a new claim.
    """
    try:
        if live_properties is not None:
            bp._check(type(live_properties) is tuple and len(live_properties) == 3)
            mask = lib.q02_live_deficit(*(_u(x, 2**32-1) for x in live_properties))
            return bp._hold("UNCONTROLLED_NATIVE_ROUTE", deficit=mask)
        root = Path(root)
        info = root.lstat()
        bp._check(stat.S_ISDIR(info.st_mode) and not
                  (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)
                  and not any(root.iterdir()))
        raw, primary, side = _plan(total, recovery, index, packet["read"], proof,
                                   packet["sealed_chunks"])
        sink = NativeWriter(lib, total, raw, len(side), recovery)
    except Exception:
        return bp._hold("OUTPUT_PREFLIGHT_REFUSED")
    last = None

    def sample():
        nonlocal last
        now = current()
        bp._check(_valid(now, proof) and
                  (last is None or (now[:3] == last[:3] and now.now >= last.now)))
        last = now
        return now

    try:
        result = bp.produce(root, limit=primary, index=index, current=sample, proof=proof,
                            observe_read=observe_read, recovery=recovery,
                            native_writer=sink, **packet)
        if result["reason"] != "CLOSED_SYNTHETIC":
            return result
        bp._check(result["reserved_bytes"] == primary)
        sample()
        with (root/SIDE).open("xb", buffering=0) as fp:
            bp._once(fp, side, sink)
            os.fsync(fp.fileno())
        sample()
    except Exception:
        return bp._hold("OUTPUT_INCOMPLETE_RETAIN")
    finally:
        complete = sink.finish()
    if not complete:
        return bp._hold("OUTPUT_INCOMPLETE_RETAIN")
    return bp._hold("CONTROLLED_OUTPUT_ONLY", reserved_bytes=primary+len(side)+SCRATCH,
                    controlled_bytes=primary+len(side), scratch_ceiling=SCRATCH,
                    peer_sha256=bp.digest(side), producer_budget=primary)
