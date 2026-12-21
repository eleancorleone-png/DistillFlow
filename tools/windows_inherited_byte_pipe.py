"""Single-owner Win32 inherited byte-pipe primitive; not a server or permission grant."""
from contextlib import contextmanager
import ctypes
from ctypes import wintypes as w
from enum import Enum
import sys
from threading import get_ident

PIPE_NOWAIT, PIPE_READMODE_MESSAGE, PIPE_TYPE_MESSAGE = 1, 2, 4
PIPE_SERVER_END, FILE_TYPE_PIPE = 1, 3
ERROR_HANDLE_EOF, ERROR_BROKEN_PIPE, ERROR_NO_DATA, ERROR_PIPE_NOT_CONNECTED = 38, 109, 232, 233
INVALID_HANDLE = ctypes.c_void_p(-1).value
MAX_FRAME = 16384  # Application bound, not an atomicity claim or a pipe-capacity test.
P_DWORD = ctypes.POINTER(w.DWORD)


class Code(str, Enum):
    DATA = "DATA"
    EMPTY = "EMPTY"  # ERROR_NO_DATA (232) can mean nonblocking empty, not proven EOF.
    EOF = "EOF"
    WRITTEN = "WRITTEN"
    NOT_WRITTEN = "NOT_WRITTEN"
    SHORT_UNKNOWN = "SHORT_UNKNOWN"
    UNKNOWN = "UNKNOWN"


def classify_read(ok, count, error):
    if ok and count > 0:
        return Code.DATA
    if not ok and count == 0:
        if error == ERROR_NO_DATA:
            return Code.EMPTY
        if error in (ERROR_HANDLE_EOF, ERROR_BROKEN_PIPE, ERROR_PIPE_NOT_CONNECTED):
            return Code.EOF
    # Do not infer EOF from a successful zero-byte read or an arbitrary error.
    return Code.UNKNOWN


def classify_write(ok, count, size):
    if ok and count == size:
        return Code.WRITTEN
    if ok and count == 0:
        return Code.NOT_WRITTEN
    if 0 < count < size:
        return Code.SHORT_UNKNOWN
    return Code.UNKNOWN


def _win_api():
    if sys.platform != "win32":
        raise RuntimeError("WIN32_ONLY")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)

    def spec(name, restype, *args):
        fn = getattr(kernel, name)
        fn.restype, fn.argtypes = restype, args
        return fn

    handle, dword, boolean, ptr = w.HANDLE, w.DWORD, w.BOOL, ctypes.c_void_p
    return (
        spec("GetStdHandle", handle, dword),
        spec("GetFileType", dword, handle),
        spec("GetNamedPipeInfo", boolean, handle, P_DWORD, P_DWORD, P_DWORD, P_DWORD),
        spec("GetNamedPipeHandleStateW", boolean, handle, P_DWORD, P_DWORD, P_DWORD, P_DWORD, w.LPWSTR, dword),
        spec("SetNamedPipeHandleState", boolean, handle, P_DWORD, P_DWORD, P_DWORD),
        spec("ReadFile", boolean, handle, ptr, dword, P_DWORD, ptr),
        spec("WriteFile", boolean, handle, ptr, dword, P_DWORD, ptr),
    )


def _check(ok, label):
    if not ok:
        raise RuntimeError(label, ctypes.get_last_error())


class _OwnerPair:
    def __init__(self, handles, read, write):
        self._input, self._output = handles
        self._read, self._write = read, write
        self._owner = get_ident()
        self._ended = False
        self._native_eof = False
        self._buf = ctypes.create_string_buffer(4096)

    def _check_owner(self):
        if self._owner != get_ident() or self._ended:
            raise RuntimeError("TRANSPORT_OWNER_REQUIRED")

    def read_some(self):
        self._check_owner()
        n = w.DWORD()
        ok = self._read(self._input, self._buf, len(self._buf), ctypes.byref(n), None)
        error = 0 if ok else ctypes.get_last_error()
        result = classify_read(bool(ok), n.value, error)
        if result in (Code.UNKNOWN, Code.EOF):
            self._ended = True
            self._native_eof = result is Code.EOF
        return result, self._buf.raw[:n.value] if result is Code.DATA else b"", error

    def write_once(self, frame):
        self._check_owner()
        if type(frame) is not bytes or not 0 < len(frame) <= MAX_FRAME:
            self._ended = True
            raise ValueError("FRAME_BOUND_REQUIRED")
        n = w.DWORD()
        ok = self._write(self._output, ctypes.c_char_p(frame), len(frame), ctypes.byref(n), None)
        error = 0 if ok else ctypes.get_last_error()
        result = classify_write(bool(ok), n.value, len(frame))
        if result is not Code.WRITTEN:
            self._ended = True  # No suffix, follow-up control frame, flushing, or automatic retry.
        return result, n.value, error


@contextmanager
def inherited_nowait_client_pair(*, retire_on_native_eof=False):
    """Exclusive owner. Only the disposable terminal witness may retire on EOF."""
    get_std, file_type, info, state, set_state, read, write = _win_api()
    handles = tuple(get_std(w.DWORD(number).value) for number in (-10, -11))
    if len(set(handles)) != 2 or any(h in (None, 0, INVALID_HANDLE) for h in handles):
        raise RuntimeError("DISTINCT_STD_HANDLES_REQUIRED")

    def get_mode(h):
        mode = w.DWORD()
        _check(state(h, ctypes.byref(mode), None, None, None, None, 0), "PIPE_STATE_UNAVAILABLE")
        return mode.value & (PIPE_NOWAIT | PIPE_READMODE_MESSAGE)

    def set_mode(h, value):
        mode = w.DWORD(value)
        _check(set_state(h, ctypes.byref(mode), None, None), "PIPE_MODE_UNAVAILABLE")
        _check(get_mode(h) == value, "PIPE_MODE_READBACK_MISMATCH")

    for h in handles:
        if file_type(h) != FILE_TYPE_PIPE:
            raise RuntimeError("HANDLE_IS_NOT_PIPE")
        flags = w.DWORD()
        _check(info(h, ctypes.byref(flags), None, None, None), "PIPE_INFO_UNAVAILABLE")
        if flags.value & (PIPE_TYPE_MESSAGE | PIPE_SERVER_END) or get_mode(h) != 0:
            raise RuntimeError("EXPECTED_WAIT_BYTE_CLIENT_PIPE")

    touched = []
    pair = None
    try:
        for h in handles:
            touched.append(h)  # Set may succeed even if subsequent readback fails.
            set_mode(h, PIPE_NOWAIT)
        pair = _OwnerPair(handles, read, write)
        yield pair
    finally:
        if pair is not None:
            pair._ended = True
        # The mode-only probe restores before the existing SDK ever starts.
        # A published session must exit rather than hand a tainted stream back.
        failed = False
        retired = retire_on_native_eof is True and pair is not None and pair._native_eof
        for h in reversed(() if retired else touched):
            try:
                set_mode(h, 0)
            except Exception:
                failed = True
        if failed:
            raise RuntimeError("PIPE_MODE_RESTORE_FAILED")


def probe_inherited_modes():
    """No reads, writes, private fields, or success receipt before restoration."""
    with inherited_nowait_client_pair():
        pass
    return {"win32_byte_client": True, "nowait_readback_both": True, "wait_restored_both": True}
