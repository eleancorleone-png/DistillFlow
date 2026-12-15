"""Q02 Personal candidate 0.1. A bounded app-read experiment only.
No ETW, production broker, original evidence, entitlement, or retry channel.
Requires trusted scratch; power-loss/ancestor/policy protection is not supplied.
"""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from time import monotonic_ns

PROFILE = "Q02.PERSONAL.APP-READ.0.1-DRAFT"
REQUEST_LIMIT = 8192
RECORD_LIMIT = 768
MAX_AGE_NS = 10_000_000_000
MARKER = "owned-fixture.bin"
ID = re.compile(r"[a-f0-9]{48}")
NONCE = re.compile(r"[a-f0-9]{32}")
HEX = re.compile(r"[a-f0-9]{64}")


class Refuse(ValueError):
    pass


def need(v, reason):
    if not v:
        raise Refuse(reason)


def wire(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode("ascii")


def digest(b):
    return sha256(b).hexdigest()


@dataclass(frozen=True)
class Plan:
    nonce: str
    object_id: str
    offset: int
    requested: int
    ceiling: int
    until_ns: int

    def check(self):
        need(type(self.nonce) is str and NONCE.fullmatch(self.nonce) and int(self.nonce, 16) != 0, "NONCE")
        need(type(self.object_id) is str and ID.fullmatch(self.object_id) and int(self.object_id, 16) != 0, "OBJECT_PIN")
        need(all(type(x) is int for x in (self.offset, self.requested, self.ceiling, self.until_ns)), "INTEGER")
        need(0 <= self.offset < 2**32 and 0 < self.requested <= REQUEST_LIMIT and
             self.offset + self.requested <= 2**32, "REQUEST_RANGE")
        need(self.requested + 2 * RECORD_LIMIT <= self.ceiling <= REQUEST_LIMIT + 2 * RECORD_LIMIT, "PAYLOAD_BUDGET")
        need(0 < self.until_ns < 2**64, "DEADLINE")
        b = wire({"profile": PROFILE, "plan": asdict(self)})
        need(len(b) <= RECORD_LIMIT, "INTENT_RECORD_BOUND")
        return b


def gate_time(plan, floor):
    t = monotonic_ns()
    need(floor <= t < plan.until_ns and plan.until_ns - t <= MAX_AGE_NS, "OUTSIDE_WINDOW")
    return t


def never(status, **rest):
    return dict(status=status, profile=PROFILE, synthetic=True, accepted=False, dispatch_production=False,
                authority=False, etw_started=False, retry=False, **rest)


class _Id(C.Structure):
    _fields_ = [("volume", C.c_uint64), ("identifier", C.c_ubyte * 16)]


class _Tag(C.Structure):
    _fields_ = [("attrs", W.DWORD), ("tag", W.DWORD)]


class NativeRead:
    """Single synchronous ReadFile on a retained ordinary, non-reparse handle."""

    def __init__(self, path):
        need(sys.platform == "win32", "WINDOWS_ONLY")
        k = C.WinDLL("kernel32", use_last_error=True)
        self.k = k
        handles = (W.HANDLE,)
        def bind(name, result, *args):
            f = getattr(k, name)
            f.restype, f.argtypes = result, args
            return f
        cf = bind("CreateFileW", W.HANDLE, W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p,
                  W.DWORD, W.DWORD, W.HANDLE)
        self.close = bind("CloseHandle", W.BOOL, *handles)
        self.info = bind("GetFileInformationByHandleEx", W.BOOL, W.HANDLE, C.c_int, C.c_void_p, W.DWORD)
        self.seek = bind("SetFilePointerEx", W.BOOL, W.HANDLE, C.c_longlong, C.c_void_p, W.DWORD)
        self.read = bind("ReadFile", W.BOOL, W.HANDLE, C.c_void_p, W.DWORD, C.POINTER(W.DWORD), C.c_void_p)
        self.filetype = bind("GetFileType", W.DWORD, *handles)
        # GENERIC_READ; share-read only; OPEN_EXISTING; OPEN_REPARSE_POINT.
        h = cf(str(path), 0x80000000, 1, None, 3, 0x00200000, None)
        need(h and h != C.c_void_p(-1).value, "OPEN_DENIED")
        self.h = h
        try:
            tag = _Tag()
            need(self.filetype(h) == 1 and self.info(h, 9, C.byref(tag), C.sizeof(tag)) and
                 not tag.attrs & 0x410, "NON_ORDINARY_OBJECT")
        except BaseException:
            self.close(h)
            self.h = None
            raise
        self.spent = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        h, self.h = self.h, None
        need(h and self.close(h), "CLOSE_UNKNOWN")

    def identity(self):
        p = _Id()
        need(self.h and self.info(self.h, 18, C.byref(p), C.sizeof(p)) and any(p.identifier), "FILE_ID")
        return (p.volume.to_bytes(8, "big") + bytes(p.identifier)).hex()

    def one_read(self, offset, requested):
        need(self.h and not self.spent, "READ_ALREADY_SPENT")
        self.spent = True
        need(type(requested) is int and 0 < requested <= REQUEST_LIMIT and
             type(offset) is int and 0 <= offset < 2**32, "NATIVE_READ_BOUND")
        need(self.seek(self.h, offset, None, 0), "POSITION_UNKNOWN")
        dst, n = C.create_string_buffer(requested), W.DWORD()
        need(self.read(self.h, dst, requested, C.byref(n), None) and n.value <= requested, "READ_UNCERTAIN")
        return dst.raw[:n.value]


def append_once(path, obj):
    raw = wire(obj)
    need(0 < len(raw) <= RECORD_LIMIT, "RECORD_BOUND")
    with path.open("xb", buffering=0) as f:
        need(f.write(raw) == len(raw), "RECORD_WRITE_UNCERTAIN")
        os.fsync(f.fileno())


def scoped_directory(path):
    s = path.lstat()
    need(stat.S_ISDIR(s.st_mode) and not getattr(s, "st_file_attributes", 0) & 0x400, "DIRECTORY_ALIAS")
    return path


def read_record(path):
    # Trusted fixture directory; refuse leaf aliases and torn/unbounded rows.
    s = path.lstat()
    need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_ino and
         not getattr(s, "st_file_attributes", 0) & 0x400 and
         0 < s.st_size <= RECORD_LIMIT, "RECORD_TYPE")
    with path.open("rb", buffering=0) as f:
        opened = os.fstat(f.fileno())
        need((opened.st_dev, opened.st_ino, opened.st_size) ==
             (s.st_dev, s.st_ino, s.st_size), "RECORD_REPLACED")
        raw = f.read(RECORD_LIMIT + 1)
        after = os.fstat(f.fileno())
        need(len(raw) == s.st_size and (after.st_dev, after.st_ino, after.st_size) ==
             (s.st_dev, s.st_ino, s.st_size), "RECORD_CHANGED_DURING_READ")
    need(0 < len(raw) <= RECORD_LIMIT, "RECORD_BOUND")
    obj = json.loads(raw)
    need(type(obj) is dict and wire(obj) == raw, "NON_CANONICAL_RECORD")
    return obj


def run_isolated(workspace, plan, *, test_cut=lambda _: None):
    """Never a production start. One ordinary test object and one sync read."""
    try:
        need(type(plan) is Plan, "PLAN_TYPE")
        ib = plan.check()
        started = gate_time(plan, 0)
        workspace = scoped_directory(Path(workspace))
    except (Refuse, OSError) as exc:
        return never("HOLD_BEFORE_INTENT", reason=str(exc))
    box = Path(workspace) / plan.nonce
    try:
        box.mkdir(exist_ok=False)
    except OSError:
        return never("HOLD_EXISTS_OR_INACCESSIBLE")
    # From here absence/incomplete terminal does not authorize doing it again.
    try:
        test_cut("reserved")
        append_once(box / "intent.json", json.loads(ib))
        test_cut("intent")
        with NativeRead(Path(workspace) / MARKER) as source:
            need(source.identity() == plan.object_id, "OBJECT_DRIFT")
            before = gate_time(plan, started)
            data = source.one_read(plan.offset, plan.requested)
            test_cut("after_read")
            after = gate_time(plan, before)
            need(source.identity() == plan.object_id, "AFTER_ID_DRIFT")
        closed = gate_time(plan, after)
        result = {"intent_sha256": digest(ib), "object_id": plan.object_id, "offset": plan.offset,
                  "requested": plan.requested, "returned": len(data), "bytes_sha256": digest(data),
                  "before_ns": before, "after_ns": after, "closed_ns": closed}
        append_once(box / "terminal.json", result)
        test_cut("terminal")
        return never("HELD_CANDIDATE_TERMINAL", returned=len(data), bytes_sha256=digest(data))
    except (Refuse, OSError, ValueError) as exc:
        return never("HOLD_RECONCILE_ONLY", reason=str(exc))


def inspect_isolated(workspace, plan, expected_returned, expected_digest):
    """Read-only fixture comparison after owner exit; not a trust verifier."""
    try:
        need(type(plan) is Plan, "PLAN_TYPE")
        ib = plan.check()
        need(type(expected_returned) is int and 0 <= expected_returned <= plan.requested and
             type(expected_digest) is str and HEX.fullmatch(expected_digest), "INDEPENDENT_EXPECTATION_REQUIRED")
        box = scoped_directory(scoped_directory(Path(workspace)) / plan.nonce)
        intent = read_record(box / "intent.json")
        need(wire(intent) == ib, "INTENT_SCOPE")
        x = read_record(box / "terminal.json")
        target = {"intent_sha256": digest(ib), "object_id": plan.object_id, "offset": plan.offset,
                  "requested": plan.requested, "returned": expected_returned, "bytes_sha256": expected_digest}
        times = ("before_ns", "after_ns", "closed_ns")
        need(set(x) == set(target) | set(times) and all(
            type(x[k]) is type(v) and x[k] == v for k, v in target.items()), "TERMINAL_SCOPE_OR_CONTENT")
        before, after, closed = (x[k] for k in times)
        need(all(type(t) is int for t in (before, after, closed)) and
             0 < before <= after <= closed < plan.until_ns and plan.until_ns - before <= MAX_AGE_NS,
             "TERMINAL_WINDOW")
        return never("MATCHED_ISOLATED_ONLY", returned=x["returned"])
    except (Refuse, OSError, ValueError):
        return never("HOLD_UNVERIFIED_TERMINAL")
