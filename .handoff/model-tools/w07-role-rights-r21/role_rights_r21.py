"""Instance-bound non-mutating Windows rights observations for role installation.

An installer supplies the already retained object and independent runtime pins.
This checks the current primary process token, exact file, allowed opens and
specific denied opens. It does not enroll a role, issue a grant, change ACLs,
or prove isolation of ancestors, inherited handles, other processes or recovery.
"""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from types import ModuleType
import sys
from held_acl_r20 import Hold, Sample, compare_held_boundary, require

TOKEN_QUERY = 8
ERROR_ACCESS_DENIED = 5
ERROR_NO_TOKEN = 1008
INVALID = C.c_void_p(-1).value
READ_RIGHTS = {"read_data": 0x1, "read_control": 0x20000}
MUTATION_RIGHTS = {"write_data":0x2, "append_data":0x4, "write_ea":0x10,
                   "write_attributes":0x100, "delete":0x10000,
                   "write_dacl":0x40000, "write_owner":0x80000}

@dataclass(frozen=True)
class TokenPin:
    sid: str
    elevated: bool
    token_id: tuple
    authentication_id: tuple
    modified_id: tuple
    session: int
    integrity: int

def apis():
    require(sys.platform == "win32", "WINDOWS_REQUIRED")
    return C.WinDLL("kernel32.dll", winmode=0x800, use_last_error=True), C.WinDLL("advapi32.dll", winmode=0x800, use_last_error=True)

def bind(lib, name, out, *args):
    call = getattr(lib, name)
    call.restype, call.argtypes = out, args
    return call

@lru_cache(maxsize=1)
def _fixed_token_probe():
    # Reuse the existing FILE/NC05 native sampler, not its lane admission rule.
    p = Path(__file__).resolve().with_name("q04_held_primary_probe.py")
    try:
        with p.open("rb") as f:
            raw = f.read(16385)
    except OSError as e:
        raise Hold("TOKEN_PROBE_UNAVAILABLE") from e
    require(len(raw) <= 16384 and sha256(raw).hexdigest() ==
            "95d033965afd3fddfd5ac0d9c49c57a0e8b9c4da7f747cd8b9569e6da8c01b10", "TOKEN_PROBE_PIN")
    m = ModuleType("w07_fixed_primary_probe")
    exec(compile(raw, str(p), "exec"), m.__dict__)
    return m

def current_token_pin():
    k, a = apis()
    get_process = bind(k,"GetCurrentProcess",W.HANDLE)
    get_thread = bind(k,"GetCurrentThread",W.HANDLE)
    close = bind(k,"CloseHandle",W.BOOL,W.HANDLE)
    free = bind(k,"LocalFree",C.c_void_p,C.c_void_p)
    thread = bind(a,"OpenThreadToken",W.BOOL,W.HANDLE,W.DWORD,W.BOOL,C.POINTER(W.HANDLE))
    convert = bind(a,"ConvertSidToStringSidW",W.BOOL,C.c_void_p,C.POINTER(C.c_void_p))

    def no_impersonation():
        h = W.HANDLE()
        if thread(get_thread(), TOKEN_QUERY, True, C.byref(h)):
            require(close(h), "TOKEN_CLOSE_UNKNOWN")
            raise Hold("IMPERSONATION_NOT_QUALIFIED")
        require(C.get_last_error() == ERROR_NO_TOKEN, "THREAD_TOKEN_UNKNOWN")

    no_impersonation()
    m = _fixed_token_probe()
    try:
        api = m._Windows()
        h = api.open(get_process(), TOKEN_QUERY)
        try:
            key, sid, session, elevated, integrity = api.sample(h)
            require(key[0] == 1, "PRIMARY_TOKEN_REQUIRED")
        finally:
            api.close(h)
    except m._Hold as e:
        raise Hold("PRIMARY_TOKEN_UNKNOWN") from e
    s, t = C.create_string_buffer(sid), C.c_void_p()
    require(convert(s,C.byref(t)) and t.value, "SID_UNAVAILABLE")
    try:
        sid_text = C.wstring_at(t)
    finally:
        require(not free(t), "SID_RELEASE_UNKNOWN")
    no_impersonation()
    return TokenPin(sid_text, bool(elevated), key[1], key[2], key[3], session, integrity)

class AttributeTag(C.Structure):
    _fields_ = [('attributes', W.DWORD), ('tag', W.DWORD)]


def measure_filesystem_rights(held_handle, pin, expected_token):
    """Return per-right open observations; do not serialize a grant or SID."""
    require(type(pin) is Sample and type(expected_token) is TokenPin, "ROLE_PINS_REQUIRED")
    require(current_token_pin() == expected_token, "ACTUAL_TOKEN_MISMATCH")
    compare_held_boundary(held_handle,pin)
    k, _ = apis()
    fileinfo = bind(k,"GetFileInformationByHandleEx",W.BOOL,W.HANDLE,C.c_int,C.c_void_p,W.DWORD)
    tag = AttributeTag()
    require(fileinfo(held_handle,9,C.byref(tag),C.sizeof(tag)) and not tag.attributes & 0x410,
            "ORDINARY_FILE_REQUIRED")
    reopen = bind(k,"ReOpenFile",W.HANDLE,W.HANDLE,W.DWORD,W.DWORD,W.DWORD)
    close = bind(k,"CloseHandle",W.BOOL,W.HANDLE)
    observed = {}
    for right, access in (READ_RIGHTS | MUTATION_RIGHTS).items():
        # Explicit individual rights, no data I/O, delete-on-close, or backup intent.
        h = reopen(held_handle,access,7,0)
        if not h or h == INVALID:
            code = C.get_last_error()
            observed[right] = "ACCESS_DENIED" if code == ERROR_ACCESS_DENIED else "UNKNOWN"
        else:
            require(close(h), "OBSERVATION_CLOSE_UNKNOWN")
            observed[right] = "OPENED"
    compare_held_boundary(held_handle,pin)
    require(current_token_pin() == expected_token,"ACTUAL_TOKEN_CHANGED")
    return observed

def readonly_observer_object(held_handle, pin, expected_token):
    observed = measure_filesystem_rights(held_handle,pin,expected_token)
    require(all(observed[k]=="OPENED" for k in READ_RIGHTS), "EXPECTED_READ_RIGHT_NOT_OBSERVED")
    require(all(observed[k]=="ACCESS_DENIED" for k in MUTATION_RIGHTS),
            "MUTATION_DENIAL_NOT_OBSERVED")
    return observed
