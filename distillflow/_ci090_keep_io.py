"""Private, opt-in CI090 synthetic result publication. No path operations.

Source ABI: Microsoft Learn NtCreateFile (winternl.h), NtSetInformationFile
(ntifs.h), FILE_RENAME_INFORMATION, GetFileInformationByHandleEx and
FILE_ID_BOTH_DIR_INFO. Local supported Windows filesystem only, as checked by
the caller's independent authority/target guard.
"""

import ctypes as C
from ctypes import wintypes as W
import hashlib
import os
import struct

STAGE_NAME = "_ci090-stage.tmp"
RESULT_NAME = "task-result.json"
_MAX_BYTES = 65536
_DWORD = W.DWORD
_HANDLE = W.HANDLE
_STATUS = C.c_int32


class KeepHold(RuntimeError):
    """Publication did not begin."""


class KeepUnknown(RuntimeError):
    """A result or stage effect cannot be ruled out. Preserve, do not retry."""


class _Unicode(C.Structure):
    _fields_ = [("length", W.USHORT), ("maximum", W.USHORT), ("buffer", C.c_void_p)]


class _Object(C.Structure):
    _fields_ = [
        ("length", _DWORD), ("root", _HANDLE), ("name", C.POINTER(_Unicode)),
        ("attrs", _DWORD), ("security", C.c_void_p), ("qos", C.c_void_p),
    ]


class _Io(C.Structure):
    _fields_ = [("status_or_pointer", C.c_void_p), ("information", C.c_size_t)]


class _Rename(C.Structure):
    _fields_ = [
        ("flags", _DWORD), ("root", _HANDLE), ("length", _DWORD),
        ("name", C.c_uint16 * len(RESULT_NAME)),
    ]


class _File(C.Structure):
    _fields_ = [
        ("attrs", _DWORD), ("creation", W.FILETIME), ("access", W.FILETIME),
        ("last_write", W.FILETIME), ("volume", _DWORD), ("size_hi", _DWORD),
        ("size_lo", _DWORD), ("links", _DWORD), ("index_hi", _DWORD),
        ("index_lo", _DWORD),
    ]


class _Id(C.Structure):
    _fields_ = [("volume", C.c_uint64), ("file", C.c_ubyte * 16)]


def _bind(lib, name, restype, *types):
    f = getattr(lib, name)
    f.restype = restype
    f.argtypes = types
    return f


def _windows():
    if os.name != "nt":
        raise KeepHold("KEEP_HOLD")
    return C.WinDLL("kernel32", use_last_error=True)


def inventory(handle):
    """Exact bounded tuple of existing logical children (no dot aliases)."""
    try:
        k = _windows()
        query = _bind(k, "GetFileInformationByHandleEx", W.BOOL,
                      _HANDLE, C.c_int, C.c_void_p, _DWORD)
        names = []
        # FILE_ID_BOTH_DIR_INFO offset to its UTF-16 FileName is 104.
        # The API requires 8-byte alignment. Buffers are freshly zeroed.
        for i in range(17):
            buf = (C.c_uint64 * 512)()
            if not query(handle, 11 if i == 0 else 10, C.byref(buf), C.sizeof(buf)):
                if C.get_last_error() == 18:  # ERROR_NO_MORE_FILES
                    return tuple(names)
                break
            data = C.string_at(C.byref(buf), C.sizeof(buf))
            pos = 0
            for _ in range(19):
                if pos + 104 > len(data):
                    raise ValueError
                next_entry = struct.unpack_from("<I", data, pos)[0]
                width = struct.unpack_from("<I", data, pos + 60)[0]
                limit = pos + next_entry if next_entry else len(data)
                if (not 0 < width <= 510 or width % 2
                        or pos + 104 + width > limit or limit > len(data)
                        or next_entry % 8):
                    raise ValueError
                name = data[pos + 104:pos + 104 + width].decode("utf-16-le")
                if name not in (".", ".."):
                    if name in names or len(names) >= 16 or "\x00" in name:
                        raise ValueError
                    names.append(name)
                if not next_entry:
                    break
                pos = limit
            else:
                raise ValueError
    except Exception:
        raise KeepHold("KEEP_HOLD") from None
    raise KeepHold("KEEP_HOLD")


class _IoApi:
    def __init__(self):
        k = _windows()
        n = C.WinDLL("ntdll", use_last_error=True)
        self.create = _bind(n, "NtCreateFile", _STATUS,
                            C.POINTER(_HANDLE), _DWORD, C.POINTER(_Object), C.POINTER(_Io),
                            C.c_void_p, _DWORD, _DWORD, _DWORD, _DWORD, C.c_void_p, _DWORD)
        self.set_info = _bind(n, "NtSetInformationFile", _STATUS,
                              _HANDLE, C.POINTER(_Io), C.c_void_p, _DWORD, C.c_int)
        self.close = _bind(k, "CloseHandle", W.BOOL, _HANDLE)
        self.flush = _bind(k, "FlushFileBuffers", W.BOOL, _HANDLE)
        self.get_info = _bind(k, "GetFileInformationByHandle", W.BOOL,
                              _HANDLE, C.POINTER(_File))
        self.get_id = _bind(k, "GetFileInformationByHandleEx", W.BOOL,
                            _HANDLE, C.c_int, C.c_void_p, _DWORD)
        self.write = _bind(k, "WriteFile", W.BOOL,
                           _HANDLE, C.c_void_p, _DWORD, C.POINTER(_DWORD), C.c_void_p)
        self.read = _bind(k, "ReadFile", W.BOOL,
                          _HANDLE, C.c_void_p, _DWORD, C.POINTER(_DWORD), C.c_void_p)
        self.seek = _bind(k, "SetFilePointerEx", W.BOOL,
                          _HANDLE, C.c_int64, C.c_void_p, _DWORD)
        self.file_type = _bind(k, "GetFileType", _DWORD, _HANDLE)

    def open(self, root, stage, out):
        # These are the only two names, with no separators, streams, or aliases.
        name = STAGE_NAME if stage else RESULT_NAME
        chars = C.create_unicode_buffer(name)
        s = _Unicode(len(name) * 2, (len(name) + 1) * 2, C.addressof(chars))
        obj = _Object(C.sizeof(_Object), root, C.pointer(s), 0x1040, None, None)
        block = _Io()
        # SYNCHRONIZE | FILE_READ_ATTRIBUTES | FILE_READ_DATA. Only the
        # fixed stage handle adds DELETE and documented GENERIC_WRITE for
        # FlushFileBuffers. Neither grants delete sharing.
        access = 0x100081 | (0x40010000 if stage else 0)
        status = self.create(C.byref(out), access, C.byref(obj), C.byref(block),
                             None, 0x80 if stage else 0, 1, 2 if stage else 1,
                             0x200060, None, 0) & 0xFFFFFFFF
        if status == 0 and out.value and block.information == (2 if stage else 1):
            return
        # Explicit pre-effect refusal statuses only, and no file handle returned.
        if stage and not out.value and status in (
                0xC000000D, 0xC0000022, 0xC0000035, 0xC0000043,
                0xC00000BB, 0xC000050B):
            raise KeepHold("KEEP_HOLD")
        raise KeepUnknown("KEEP_UNKNOWN")

    def file_identity(self, h, size):
        f = _File()
        i = _Id()
        if (self.file_type(h) != 1 or not self.get_info(h, C.byref(f))
                or f.attrs & 0x450 or f.links != 1 or (f.size_hi << 32 | f.size_lo) != size
                or not self.get_id(h, 18, C.byref(i), C.sizeof(i))
                or not any(i.file)):
            raise ValueError
        return i.volume, bytes(i.file), f.creation.dwHighDateTime, f.creation.dwLowDateTime

    def exact_bytes(self, h, raw):
        if not self.seek(h, 0, None, 0):
            raise ValueError
        buf = C.create_string_buffer(len(raw) + 1)
        count = _DWORD()
        if (not self.read(h, buf, len(buf), C.byref(count), None)
                or count.value != len(raw) or buf.raw[:count.value] != raw):
            raise ValueError

    def rename(self, h):
        name = RESULT_NAME.encode("utf-16-le")
        info = _Rename()
        info.root = None
        info.length = len(name)
        C.memmove(C.addressof(info) + _Rename.name.offset, name, len(name))
        block = _Io()
        # Same-directory, one relative leaf resolved from the actual staged
        # file's parent, which the caller still holds. ReplaceIfExists remains
        # FALSE. No current-directory lookup or absolute-path fallback.
        if self.set_info(h, C.byref(block), C.byref(info), C.sizeof(info), 10) != 0:
            raise ValueError


def publish(native, child_handle, child_path, raw, guard):
    """Return a SHA-256 of verified bytes only after explicit authorized keep.

    Caller must hold authority, original child/parent, and its one-shot lock.
    guard(phase) must raise on any mismatch; final audit is while final handle
    is held. Legacy interop arguments native/child_path are never dereferenced.
    No automatic cleanup: all uncertain post-create states are left untouched.
    """
    if type(raw) is not bytes or not (0 < len(raw) <= _MAX_BYTES) or not raw.endswith(b"\n"):
        raise KeepHold("KEEP_HOLD")

    def check(phase, names):
        if inventory(child_handle) != names or guard(phase) is False:
            raise ValueError

    try:
        io = _IoApi()
        check("empty", ())
    except Exception:
        raise KeepHold("KEEP_HOLD") from None

    stage, final = _HANDLE(), _HANDLE()
    try:
        io.open(child_handle, True, stage)
    except KeepHold:
        raise
    except Exception:
        if stage.value:
            io.close(stage)
        raise KeepUnknown("KEEP_UNKNOWN") from None

    try:
        identity = io.file_identity(stage, 0)
        buf = C.create_string_buffer(raw)
        count = _DWORD()
        if not io.write(stage, buf, len(raw), C.byref(count), None) or count.value != len(raw):
            raise ValueError
        if not io.flush(stage) or io.file_identity(stage, len(raw)) != identity:
            raise ValueError
        io.exact_bytes(stage, raw)
        check("stage", (STAGE_NAME,))
        io.rename(stage)
        if not io.flush(stage):
            raise ValueError
        closed = io.close(stage)
        stage = _HANDLE()
        if not closed:
            raise ValueError
        io.open(child_handle, False, final)
        if io.file_identity(final, len(raw)) != identity:
            raise ValueError
        io.exact_bytes(final, raw)
        check("result", (RESULT_NAME,))
        closed = io.close(final)
        final = _HANDLE()
        if not closed:
            raise ValueError
        return hashlib.sha256(raw).hexdigest()
    except Exception:
        raise KeepUnknown("KEEP_UNKNOWN") from None
    finally:
        for h in (stage, final):
            if h.value:
                io.close(h)
