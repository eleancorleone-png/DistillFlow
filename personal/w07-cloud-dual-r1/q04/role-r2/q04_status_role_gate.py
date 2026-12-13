"""Q04 role R2: a fixed Windows primary-token/pipe gate for one R1 W status."""
from contextlib import contextmanager
import ctypes as ct
from ctypes import wintypes as w
from dataclasses import dataclass
import hashlib
import hmac
import os
from pathlib import Path
import re
import secrets
import sys
from threading import Lock
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from q04_authority import Authority, canonical, hex64, HOLD

MAGIC = b"Q04WSTAT1"
FRAME_SIZE = len(MAGIC) + 3 * 32
FRAME_LIMIT = FRAME_SIZE + 1
NO_EFFECT = "NONE"
PIPE_PREFIX = "\\\\.\\pipe\\df-w07-q04-role-r2-"
SID = re.compile(r"S-1-[0-9]{1,15}(?:-[0-9]{1,10}){1,15}\Z")
NAME = re.compile(re.escape(PIPE_PREFIX) + r"[0-9a-f]{32}\Z")

class GateError(Exception):
    pass

def guard(condition):
    if not condition:
        raise GateError()

def wire(nonce, scope_sha256, head):
    guard(all(hex64(x) for x in (nonce, scope_sha256, head)))
    return MAGIC + bytes.fromhex(nonce + scope_sha256 + head)

def fixed_frame_matches(raw, nonce, scope_sha256, head):
    return (type(raw) is bytes and len(raw) == FRAME_SIZE
            and hmac.compare_digest(raw, wire(nonce, scope_sha256, head)))

def scope_hash(authority):
    return hashlib.sha256(canonical(authority.scope)).hexdigest()

class LUID(ct.Structure):
    _fields_ = [("lo", w.DWORD), ("hi", w.LONG)]

class TokenStatistics(ct.Structure):
    _fields_ = [("token", LUID), ("authentication", LUID), ("expires", ct.c_longlong),
                ("kind", w.DWORD), ("level", w.DWORD), ("dynamic_charged", w.DWORD),
                ("dynamic_available", w.DWORD), ("groups", w.DWORD),
                ("privileges", w.DWORD), ("modified", LUID)]

class SecurityAttributes(ct.Structure):
    _fields_ = [("length", w.DWORD), ("descriptor", ct.c_void_p), ("inherit", w.BOOL)]

if os.name == "nt":
    k = ct.WinDLL("kernel32", use_last_error=True)
    a = ct.WinDLL("advapi32", use_last_error=True)

    def signature(dll, name, result, *arguments):
        fn = getattr(dll, name)
        fn.restype, fn.argtypes = result, arguments
        return fn

    ULONG = ct.POINTER(w.DWORD)
    HANDLE_PTR = ct.POINTER(w.HANDLE)
    PVOID = ct.c_void_p
    invalid = ct.c_void_p(-1).value
    CloseHandle = signature(k, "CloseHandle", w.BOOL, w.HANDLE)
    LocalFree = signature(k, "LocalFree", PVOID, PVOID)
    GetCurrentProcess = signature(k, "GetCurrentProcess", w.HANDLE)
    GetProcessId = signature(k, "GetProcessId", w.DWORD, w.HANDLE)
    GetProcessTimes = signature(k, "GetProcessTimes", w.BOOL, w.HANDLE,
                                *([ct.POINTER(w.FILETIME)] * 4))
    WaitForSingleObject = signature(k, "WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)
    GetTickCount64 = signature(k, "GetTickCount64", ct.c_ulonglong)
    CompareObjectHandles = signature(ct.WinDLL("kernelbase.dll", use_last_error=True, winmode=0x800),
                                     "CompareObjectHandles", w.BOOL, w.HANDLE, w.HANDLE)
    OpenProcessToken = signature(a, "OpenProcessToken", w.BOOL, w.HANDLE, w.DWORD, HANDLE_PTR)
    GetTokenInformation = signature(a, "GetTokenInformation", w.BOOL, w.HANDLE, ct.c_int,
                                    PVOID, w.DWORD, ULONG)
    IsValidSid = signature(a, "IsValidSid", w.BOOL, PVOID)
    GetLengthSid = signature(a, "GetLengthSid", w.DWORD, PVOID)
    SidString = signature(a, "ConvertSidToStringSidW", w.BOOL, PVOID, ct.POINTER(PVOID))
    ConvertSecurity = signature(a, "ConvertStringSecurityDescriptorToSecurityDescriptorW",
                                w.BOOL, w.LPCWSTR, w.DWORD, ct.POINTER(PVOID), ULONG)
    CreateNamedPipe = signature(k, "CreateNamedPipeW", w.HANDLE, w.LPCWSTR, w.DWORD,
                                w.DWORD, w.DWORD, w.DWORD, w.DWORD, w.DWORD,
                                ct.POINTER(SecurityAttributes))
    ConnectNamedPipe = signature(k, "ConnectNamedPipe", w.BOOL, w.HANDLE, PVOID)
    GetNamedPipeClientProcessId = signature(k, "GetNamedPipeClientProcessId", w.BOOL,
                                            w.HANDLE, ULONG)
    ReadFile = signature(k, "ReadFile", w.BOOL, w.HANDLE, PVOID, w.DWORD, ULONG, PVOID)

def good_handle(h):
    return type(h) is int and 0 < h < ct.c_void_p(-16).value

@contextmanager
def own(handle):
    guard(good_handle(handle))
    try:
        yield handle
    finally:
        guard(bool(CloseHandle(handle)))

@contextmanager
def open_primary(process, desired=0x0008):
    guard(desired in (0x0008, 0x000A))
    out = w.HANDLE()
    guard(bool(OpenProcessToken(process, desired, ct.byref(out))))
    with own(out.value) as handle:
        yield handle

def process_stamp(process):
    guard(good_handle(process) and WaitForSingleObject(process, 0) == 258)
    pid = int(GetProcessId(process))
    four = [w.FILETIME() for _ in range(4)]
    guard(pid > 0 and bool(GetProcessTimes(process, *(ct.byref(t) for t in four))))
    birth = (int(four[0].dwHighDateTime) << 32) | int(four[0].dwLowDateTime)
    guard(birth > 0)
    return pid, birth

def _token_struct(handle, kind, record):
    got = w.DWORD()
    size = ct.sizeof(record)
    guard(bool(GetTokenInformation(handle, kind, ct.byref(record), size, ct.byref(got)))
          and got.value == size)
    return record

def _token_sid(handle, kind):
    buf = ct.create_string_buffer(256)
    got = w.DWORD()
    guard(bool(GetTokenInformation(handle, kind, buf, ct.sizeof(buf), ct.byref(got))))
    base = ct.addressof(buf)
    guard(ct.sizeof(ct.c_void_p) <= got.value <= ct.sizeof(buf))
    p = ct.c_void_p.from_buffer(buf).value
    guard(p is not None and base <= p <= base + got.value - 8)
    # A SID has an 8-byte header followed by up to 15 DWORD subauthorities.
    # Validate the reported shape and range before calling SID functions.
    nb = ct.c_ubyte.from_address(p + 1).value
    guard(nb <= 15 and p + 8 + 4 * nb <= base + got.value and bool(IsValidSid(p)))
    guard(GetLengthSid(p) == 8 + 4 * nb)
    result = ct.c_void_p()
    guard(bool(SidString(p, ct.byref(result))) and bool(result.value))
    try:
        s = ct.wstring_at(result)
        guard(SID.fullmatch(s) is not None)
        return s
    finally:
        guard(not LocalFree(result))

@dataclass(frozen=True)
class TokenStamp:
    sid: str
    integrity_sid: str
    elevation: int
    session: int
    token_id: tuple
    auth_id: tuple
    modified_id: tuple

def token_stamp(handle):
    guard(good_handle(handle))
    stats = _token_struct(handle, 10, TokenStatistics())
    guard(stats.kind == 1)   # TokenPrimary, not an impersonation token
    sid = _token_sid(handle, 1)
    integrity = _token_sid(handle, 25)
    elevation = int(_token_struct(handle, 20, w.DWORD()).value)
    session = int(_token_struct(handle, 12, w.DWORD()).value)
    guard(elevation in (0, 1))
    def luid(v):
        return int(v.lo), int(v.hi)
    return TokenStamp(sid, integrity, elevation, session, luid(stats.token),
                      luid(stats.authentication), luid(stats.modified))

@dataclass(frozen=True)
class RolePin:
    # Trusted local native registrar supplies these held inputs. No pin
    # construction/handle payload is accepted from a client.
    process: int
    primary_token: int
    pid: int
    creation: int
    token: TokenStamp
    role: str
    scope_sha256: str
    head: str
    nonce: str
    deadline_ms: int

def new_name():
    return PIPE_PREFIX + secrets.token_hex(16)

@contextmanager
def local_endpoint(name, broker_sid, observer_sid):
    guard(os.name == "nt" and NAME.fullmatch(name) is not None
          and all(type(s) is str and SID.fullmatch(s) for s in (broker_sid, observer_sid)))
    # A protected DACL: SYSTEM and trusted broker full rights, the enrolled W
    # only FILE_WRITE_DATA | SYNCHRONIZE. No generic write/instance creation
    # in the observer ACE. A same-SID fixture intentionally has no ACL-role
    # separation; production commissioning has to verify effective rights.
    sddl = f"D:P(A;;GA;;;SY)(A;;GA;;;{broker_sid})(A;;0x00100002;;;{observer_sid})"
    desc = ct.c_void_p()
    guard(bool(ConvertSecurity(sddl, 1, ct.byref(desc), None)) and bool(desc.value))
    try:
        sa = SecurityAttributes(ct.sizeof(SecurityAttributes), desc, False)
        # Inbound, first instance only, message/read-message, nonwaiting,
        # remote rejected, 1 instance. One read-only request then close.
        handle = CreateNamedPipe(name, 0x00080001, 0xF, 1, 0, 512, 0, ct.byref(sa))
        with own(handle) as pipe:
            yield pipe
    finally:
        guard(not LocalFree(desc))

def _fresh(pin):
    guard(GetTickCount64() < pin.deadline_ms)

def _peer(pipe, pin):
    _fresh(pin)
    got = w.DWORD()
    guard(bool(GetNamedPipeClientProcessId(pipe, ct.byref(got))) and got.value == pin.pid)
    guard(process_stamp(pin.process) == (pin.pid, pin.creation))
    guard(good_handle(pin.primary_token) and pin.primary_token != pin.process)
    with open_primary(pin.process) as live:
        guard(bool(CompareObjectHandles(live, pin.primary_token)))
        guard(token_stamp(live) == pin.token and token_stamp(pin.primary_token) == pin.token)
    guard(process_stamp(pin.process) == (pin.pid, pin.creation))
    second = w.DWORD()
    guard(bool(GetNamedPipeClientProcessId(pipe, ct.byref(second))) and second.value == pin.pid)
    _fresh(pin)

def _read_one(pipe, pin):
    while True:
        _fresh(pin)
        if ConnectNamedPipe(pipe, None):
            break
        err = ct.get_last_error()
        if err == 535:   # ERROR_PIPE_CONNECTED, same first instance
            break
        guard(err == 536)  # ERROR_PIPE_LISTENING; stop for all other states
        time.sleep(0.01)
    _peer(pipe, pin)
    while True:
        _fresh(pin)
        raw = ct.create_string_buffer(FRAME_LIMIT)
        got = w.DWORD()
        if ReadFile(pipe, raw, FRAME_LIMIT, ct.byref(got), None):
            guard(got.value == FRAME_SIZE)
            return raw.raw[:got.value]
        # ERROR_NO_DATA before a message; no writes, reconnects, or attempts
        # against the database on these polling steps.
        guard(ct.get_last_error() == 232 and got.value == 0)
        _peer(pipe, pin)
        time.sleep(0.01)

class StatusGate:
    def __init__(self, authority, pin, pipe):
        guard(os.name == "nt" and type(authority) is Authority and type(pin) is RolePin
              and good_handle(pipe) and good_handle(pin.process) and good_handle(pin.primary_token)
              and len({pipe, pin.process, pin.primary_token}) == 3
              and pin.role == "W" and type(pin.token) is TokenStamp
              and type(pin.deadline_ms) is int
              and 0 < pin.deadline_ms - GetTickCount64() <= 10_000
              and pin.scope_sha256 == scope_hash(authority))
        wire(pin.nonce, pin.scope_sha256, pin.head)
        self._authority, self._pin, self._pipe = authority, pin, pipe
        self._taken = False
        self._lock = Lock()

    def run_once(self):
        stop = {"status": HOLD, "effect": NO_EFFECT, "dispatch_authorized": False}
        with self._lock:
            if self._taken:
                return stop
            self._taken = True
        try:
            p = self._pin
            raw = _read_one(self._pipe, p)
            guard(fixed_frame_matches(raw, p.nonce, p.scope_sha256, p.head))
            _peer(self._pipe, p)
            guard(p.scope_sha256 == scope_hash(self._authority))
            # Request is manufactured in the already-trusted broker. No
            # caller-supplied role, credential, arbitrary action, path or PID.
            answer = self._authority.request({"op": "status", "role": "W",
                                             "credential": self._authority.creds["W"],
                                             "head": p.head})
            _peer(self._pipe, p)
            guard(answer.get("status") != HOLD and answer.get("dispatch_authorized") is False
                  and answer.get("head") == p.head and p.scope_sha256 == scope_hash(self._authority))
            return {"status": "BOUND_W_STATUS_READ_ONLY", "authority_phase": answer["status"],
                    "effect": NO_EFFECT, "dispatch_authorized": False}
        except (GateError, OSError, ValueError, KeyError):
            return stop
