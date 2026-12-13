"""Inactive NC05 read-only Windows sampler; no launch, rights grant or gate decision.

Trust boundary: the caller owns and keeps the direct process handle alive and
unreassigned throughout. No handle source, custody or authorization is proved
here. A result covers samples, not uninterrupted token continuity. Do not
pass a numeric value supplied by a worker or treat any result as acceptance.
"""
import ctypes as C
import sys
from dataclasses import dataclass

TOKEN_QUERY = 0x0008
D = C.c_uint32
H = C.c_void_p
I = C.c_int32
MAX = 0xffffffffffffffff


class _FT(C.Structure):
    _fields_ = [("lo", D), ("hi", D)]

    def value(self):
        return self.lo | (self.hi << 32)


class _LUID(C.Structure):
    _fields_ = [("lo", D), ("hi", I)]

    def value(self):
        return (self.lo, self.hi)


class _Stats(C.Structure):
    _fields_ = [("token", _LUID), ("auth", _LUID), ("expiry", C.c_int64),
                ("kind", D), ("level", D), ("charged", D), ("available", D),
                ("groups", D), ("privileges", D), ("modified", _LUID)]


class _SidAttr(C.Structure):
    _fields_ = [("pointer", H), ("attrs", D)]


@dataclass(frozen=True)
class Pin:
    pid: int
    birth_filetime: int
    session: int
    user_sid: bytes


@dataclass(frozen=True)
class Result:
    status: str
    stage: str = ""
    os_error: int = 0
    prior_status: str = ""


class _Hold(Exception):
    def __init__(self, stage, error=0):
        super().__init__(stage, error)
        self.stage = stage
        self.error = error


def _sid_valid(raw):
    return (
        type(raw) is bytes and 8 <= len(raw) <= 68 and raw[0] == 1
        and raw[1] <= 15 and len(raw) == 8 + 4 * raw[1]
    )


def _sid_in_buffer(buf, written):
    base = C.addressof(buf)
    if not C.sizeof(_SidAttr) <= written <= C.sizeof(buf):
        raise _Hold("token_sid_buffer")
    address = _SidAttr.from_buffer_copy(buf).pointer
    if address is None:
        raise _Hold("token_sid_pointer")
    delta = address - base
    if not C.sizeof(_SidAttr) <= delta <= written - 8:
        raise _Hold("token_sid_pointer")
    header = bytes(buf[delta:delta + 8])
    end = delta + 8 + 4 * header[1]
    if end > written:
        raise _Hold("token_sid_size")
    raw = bytes(buf[delta:end])
    if not _sid_valid(raw):
        raise _Hold("token_sid_shape")
    return raw


def _u(v, low, high):
    return type(v) is int and low <= v <= high


class _Windows:
    def __init__(self):
        if sys.platform != "win32" or C.sizeof(H) != 8:
            raise _Hold("windows_x64_only")
        k = C.WinDLL("kernel32", use_last_error=True)
        a = C.WinDLL("advapi32", use_last_error=True)
        b = C.WinDLL("KernelBase", use_last_error=True)
        def bind(dll, name, result, *args):
            f = getattr(dll, name)
            f.restype = result
            f.argtypes = args
            return f
        self.pid = bind(k, "GetProcessId", D, H)
        self.times = bind(k, "GetProcessTimes", I, H, *([C.POINTER(_FT)] * 4))
        self.wait = bind(k, "WaitForSingleObject", D, H, D)
        self.open_token = bind(a, "OpenProcessToken", I, H, D, C.POINTER(H))
        self.query = bind(a, "GetTokenInformation", I, H, I, H, D, C.POINTER(D))
        self.same_ref = bind(b, "CompareObjectHandles", I, H, H)
        self.close_ref = bind(k, "CloseHandle", I, H)

    @staticmethod
    def _fail(stage):
        raise _Hold(stage, C.get_last_error())

    def process(self, h):
        w = self.wait(h, 0)
        if w == 0:
            return None
        if w == 0xffffffff:
            self._fail("wait_process")
        if w != 258:
            raise _Hold("wait_process_unexpected")
        pid = self.pid(h)
        if not pid:
            self._fail("process_id")
        fields = [_FT() for _ in range(4)]
        if not self.times(h, *(C.byref(v) for v in fields)):
            self._fail("process_times")
        return pid, fields[0].value()

    def open(self, h, access):
        out = H()
        if not self.open_token(h, access, C.byref(out)):
            self._fail("open_token")
        if not out.value or out.value >= MAX - 15:
            raise _Hold("unsafe_token_handle")
        return out.value

    def info(self, h, kind, structure):
        out = structure()
        n = D()
        if not self.query(h, kind, C.byref(out), C.sizeof(out), C.byref(n)):
            self._fail("token_information")
        if structure is _SID_BUFFER:
            return _sid_in_buffer(out.raw, n.value)
        if n.value != C.sizeof(out):
            raise _Hold("token_information_size")
        return out

    def sample(self, h):
        # Windows SDK TOKEN_INFORMATION_CLASS: User=1, Statistics=10,
        # SessionId=12, Elevation=20, IntegrityLevel=25.
        before = self.info(h, 10, _Stats)
        user = self.info(h, 1, _SID_BUFFER)
        session = self.info(h, 12, D).value
        elevation = self.info(h, 20, D).value
        integrity = self.info(h, 25, _SID_BUFFER)
        after = self.info(h, 10, _Stats)
        def key(v):
            return (v.kind, v.token.value(), v.auth.value(), v.modified.value())
        if key(before) != key(after):
            raise _Hold("token_state_changed")
        if (len(integrity) != 12 or integrity[1] != 1
                or integrity[2:8] != bytes((0, 0, 0, 0, 0, 16))):
            raise _Hold("integrity_sid_shape")
        if elevation not in (0, 1):
            raise _Hold("elevation_shape")
        return key(after), user, session, elevation, int.from_bytes(integrity[8:], "little")

    def same(self, h1, h2):
        return bool(self.same_ref(h1, h2))

    def close(self, h):
        if not self.close_ref(h):
            self._fail("close_token")


class _SID_BUFFER(C.Union):
    _fields_ = [("head", _SidAttr), ("raw", C.c_ubyte * 256)]


def _observe(h, pin, api):
    if (not _u(h, 1, MAX - 16) or type(pin) is not Pin
            or not _u(pin.pid, 1, 0xffffffff)
            or not _u(pin.birth_filetime, 1, MAX)
            or not _u(pin.session, 1, 0xfffffffe)
            or not _sid_valid(pin.user_sid)):
        return Result("bad_input")
    held = []
    expected = pin.pid, pin.birth_filetime
    result = Result("unknown")
    def check_process():
        proc = api.process(h)
        if proc is None:
            return Result("process_not_live")
        if proc != expected:
            return Result("process_pin_mismatch")
        return None
    def inspect():
        first = check_process()
        if first is not None:
            return first
        previous = None
        for cut in range(2):
            th = api.open(h, TOKEN_QUERY)
            if th in held:
                return Result("token_handle_reused")
            held.append(th)
            current = api.sample(th)
            key, sid, session, elevation, integrity = current
            if key[0] != 1:
                return Result("not_primary")
            if sid != pin.user_sid:
                return Result("user_sid_mismatch")
            if session != pin.session:
                return Result("session_mismatch")
            if elevation != 0 or integrity != 0x2000:
                return Result("elevation_or_integrity_mismatch")
            if cut and not api.same(held[0], th):
                return Result("token_object_not_confirmed")
            if cut and current != previous:
                return Result("token_state_changed")
            previous = current
            process_result = check_process()
            if process_result is not None:
                return process_result
        return Result("sampled_association_match")
    try:
        result = inspect()
    except _Hold as e:
        if e.error == 5:
            status = "access_denied"
        elif e.stage == "token_state_changed":
            status = e.stage
        else:
            status = "read_unknown"
        result = Result(status, e.stage, e.error)
    finally:
        cleanup = None
        for th in reversed(held):
            try:
                api.close(th)
            except _Hold as e:
                if cleanup is None:
                    cleanup = e
        if cleanup:
            result = Result("cleanup_unknown", cleanup.stage, cleanup.error, result.status)
    return result


def observe_held_process(handle_value, pin):
    """Sample current primary association twice; never close the input handle."""
    try:
        api = _Windows()
    except (_Hold, AttributeError, OSError):
        return Result("platform_unavailable")
    return _observe(handle_value, pin, api)
