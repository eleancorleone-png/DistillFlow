"""Held-object file identity for the Q04 private authority candidate."""
from contextlib import contextmanager
import os
import stat

REPARSE = 0x400
FILE_ID_INFO = 18

def _regular(s):
    return (stat.S_ISREG(s.st_mode) and s.st_nlink == 1
            and not getattr(s, "st_file_attributes", 0) & REPARSE)

if os.name == "nt":
    import ctypes as ct
    from ctypes import wintypes as w
    import msvcrt

    class FileIdInfo(ct.Structure):
        _fields_ = [("volume", ct.c_ulonglong), ("identity", ct.c_ubyte * 16)]

    k = ct.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.argtypes = (w.LPCWSTR, w.DWORD, w.DWORD, ct.c_void_p,
                              w.DWORD, w.DWORD, w.HANDLE)
    k.CreateFileW.restype = w.HANDLE
    k.GetFileInformationByHandleEx.argtypes = (w.HANDLE, ct.c_int,
                                               ct.c_void_p, w.DWORD)
    k.GetFileInformationByHandleEx.restype = w.BOOL
    k.CloseHandle.argtypes = (w.HANDLE,)
    k.CloseHandle.restype = w.BOOL

    def _open(path, freeze):
        # OPEN_EXISTING, OPEN_REPARSE_POINT. No delete sharing; the sealed raw
        # read also denies write sharing for the life of its held handle.
        native = k.CreateFileW(str(path), 0x80000000, 1 if freeze else 3,
                               None, 3, 0x00200000, None)
        if native == ct.c_void_p(-1).value:
            raise OSError("Windows held object unavailable")
        try:
            return msvcrt.open_osfhandle(native, os.O_RDONLY | os.O_BINARY)
        except BaseException:
            k.CloseHandle(native)
            raise

    def _identity(fd):
        data = FileIdInfo()
        native = msvcrt.get_osfhandle(fd)
        if (not k.GetFileInformationByHandleEx(native, FILE_ID_INFO,
                                              ct.byref(data), ct.sizeof(data))
                or not any(data.identity)):
            raise OSError("FILE_ID_INFO unavailable")
        return f"win:{data.volume:016x}:{bytes(data.identity).hex()}"
else:
    def _open(path, freeze):
        return os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)

    def _identity(fd):
        s = os.fstat(fd)
        if not s.st_ino:
            raise OSError("inode unavailable")
        return f"posix:{s.st_dev:x}:{s.st_ino:x}"

@contextmanager
def held(path, freeze=True):
    if not _regular(path.lstat()):
        raise OSError("not a single-link regular file")
    fd = _open(path, freeze)
    try:
        before = os.fstat(fd)
        by_name = path.lstat()
        if not _regular(before) or not _regular(by_name):
            raise OSError("not a held single-link regular file")
        if (before.st_dev, before.st_ino) != (by_name.st_dev, by_name.st_ino):
            raise OSError("object changed while opening")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            yield stream, _identity(fd)
    finally:
        os.close(fd)
