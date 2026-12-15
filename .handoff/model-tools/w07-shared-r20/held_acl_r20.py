"""Read-only Win32 owner/group/DACL snapshot on a caller-owned held object.

A match is an evidence input, not effective access, independence, continuity
between samples, authorization, or deployment. Never opens paths or changes ACLs.
"""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
from hashlib import sha256
import sys

OWNER_GROUP_DACL = 0x7
SELF_RELATIVE = 0x8000
DACL_PRESENT = 0x0004
MAX_SD = 64 * 1024


class Hold(ValueError):
    pass


def require(ok, reason):
    if not ok:
        raise Hold(reason)


class FileId(C.Structure):
    _fields_ = [("volume", C.c_uint64), ("identifier", C.c_ubyte * 16)]


@dataclass(frozen=True)
class Sample:
    object_id: str
    descriptor_sha256: str


def sample_held_windows_object(handle):
    """Borrow synchronously; caller must retain this exact handle until return."""
    require(sys.platform == "win32", "WINDOWS_REQUIRED")
    require(type(handle) is int and 0 < handle < C.c_void_p(-1).value, "HANDLE_REQUIRED")
    kernel = C.WinDLL("kernel32", use_last_error=True)
    advapi = C.WinDLL("advapi32", use_last_error=True)

    def api(lib, name, result, *args):
        f = getattr(lib, name)
        f.restype, f.argtypes = result, args
        return f

    info = api(kernel, "GetFileInformationByHandleEx", W.BOOL, W.HANDLE, C.c_int, C.c_void_p, W.DWORD)
    filetype = api(kernel, "GetFileType", W.DWORD, W.HANDLE)
    local_free = api(kernel, "LocalFree", C.c_void_p, C.c_void_p)
    get_sd = api(advapi, "GetSecurityInfo", W.DWORD, W.HANDLE, C.c_int, W.DWORD, C.POINTER(C.c_void_p),
                 C.POINTER(C.c_void_p), C.c_void_p, C.c_void_p, C.POINTER(C.c_void_p))
    valid_sid = api(advapi, "IsValidSid", W.BOOL, C.c_void_p)
    length = api(advapi, "GetSecurityDescriptorLength", W.DWORD, C.c_void_p)
    valid = api(advapi, "IsValidSecurityDescriptor", W.BOOL, C.c_void_p)
    ctl = api(advapi, "GetSecurityDescriptorControl", W.BOOL, C.c_void_p, C.POINTER(W.WORD), C.POINTER(W.DWORD))
    dacl = api(advapi, "GetSecurityDescriptorDacl", W.BOOL, C.c_void_p, C.POINTER(W.BOOL),
               C.POINTER(C.c_void_p), C.POINTER(W.BOOL))

    def identity():
        out = FileId()
        require(info(handle, 18, C.byref(out), C.sizeof(out)) and any(out.identifier), "FILE_ID_UNAVAILABLE")
        return (out.volume.to_bytes(8, "big") + bytes(out.identifier)).hex()

    require(filetype(handle) == 1, "NOT_DISK_OBJECT")
    before = identity()
    sd, owner, group = C.c_void_p(), C.c_void_p(), C.c_void_p()
    status = get_sd(handle, 1, OWNER_GROUP_DACL, C.byref(owner), C.byref(group), None, None, C.byref(sd))
    try:
        require(status == 0 and sd.value and valid(sd), "DESCRIPTOR_UNAVAILABLE")
        control, revision = W.WORD(), W.DWORD()
        require(ctl(sd, C.byref(control), C.byref(revision)) and revision.value == 1 and
                control.value & SELF_RELATIVE and control.value & DACL_PRESENT, "DESCRIPTOR_SHAPE")
        present, defaulted, acl = W.BOOL(), W.BOOL(), C.c_void_p()
        require(dacl(sd, C.byref(present), C.byref(acl), C.byref(defaulted)) and present.value and acl.value,
                "DACL_ABSENT_OR_NULL")
        require(owner.value and group.value and valid_sid(owner) and valid_sid(group), "OWNER_OR_GROUP_UNAVAILABLE")
        n = length(sd)
        require(20 <= n <= MAX_SD, "DESCRIPTOR_SIZE")
        fingerprint = sha256(C.string_at(sd, n)).hexdigest()
    finally:
        if sd.value:
            require(not local_free(sd), "DESCRIPTOR_RELEASE_UNKNOWN")
    require(identity() == before, "OBJECT_CHANGED")
    return Sample(before, fingerprint)


def compare_held_boundary(handle, expected):
    """Return a new sample only if exactly pinned; never issue an authorization."""
    require(type(expected) is Sample, "SAMPLE_REQUIRED")
    got = sample_held_windows_object(handle)
    require(got.object_id == expected.object_id, "OBJECT_PIN_MISMATCH")
    require(got.descriptor_sha256 == expected.descriptor_sha256, "DESCRIPTOR_PIN_MISMATCH")
    return got
