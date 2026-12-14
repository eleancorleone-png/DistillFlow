"""Bind the existing Q01 D2 projection to disposable Win32 clock/file readings.

No raw clock values, file IDs, process or path names are published.
This is not the product VFS, enrollment, independent witness, or a terminal.
"""
from ctypes import Structure, byref, c_ubyte, c_uint64, c_int64, c_int, c_void_p, sizeof
import json
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory

if (__name__ != "__main__" or sys.platform != "win32" or sizeof(c_void_p) != 8
        or platform.machine().upper() not in {"AMD64", "X86_64"} or sys.argv[1:]):
    raise SystemExit("Windows x64 disposable fixture only; no inputs")

import ctypes
from ctypes.wintypes import BOOL, DWORD, HANDLE
from hashlib import sha256
import msvcrt

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terminal_observation import HEADER, Observation, PacketPin, compare_observations
from terminal_window import Cut
from test_terminal_window import Window

class FileId(Structure):
    _fields_ = [("volume", c_uint64), ("file", c_ubyte * 16)]

k32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)

def bind(name, result, *args):
    fn = getattr(k32, name)
    fn.argtypes, fn.restype = args, result
    return fn

get_file = bind("GetFileInformationByHandleEx", BOOL, HANDLE, c_int, c_void_p, DWORD)
qpc = bind("QueryPerformanceCounter", BOOL, c_void_p)
freq = bind("QueryPerformanceFrequency", BOOL, c_void_p)
ticks = bind("GetTickCount64", c_uint64)

class FixtureError(ValueError):
    pass

def need(ok, stage):
    if not ok:
        raise FixtureError(stage)

def counter(fn):
    value = c_int64()
    need(fn(byref(value)) and value.value > 0, "WIN32_CLOCK")
    return value.value

def file_id(fd):
    value = FileId()
    h = msvcrt.get_osfhandle(fd)
    need(get_file(h, 18, byref(value), sizeof(value)), "WIN32_FILE_ID")
    raw = bytes(value)  # preserve native FILE_ID_INFO layout
    need(value.volume and any(value.file), "MISSING_FILE_ID")
    return raw

def read_held(fd, n):
    fd.seek(0)
    raw = fd.read(n+1)
    need(len(raw) == n and fd.read(1) == b"", "HELD_BYTES")
    return raw

def main():
    fixture = Window()
    fixture.setUp()
    reference = fixture.args["first"]
    attempt = sha256(b"attempt-obj-r1").digest()[:16]
    keyset = sha256(b"keyset-obj-r1").digest()
    header = HEADER.pack(b"Q1WTEST1", attempt, reference.held.generation,
                         keyset, len(reference.sender_ack))
    packet = header + reference.terminal + reference.sender_ack
    result = {"scope":"Q01_DISPOSABLE_WINDOWS_CLOCK_AND_OBJECT_ONLY",
              "platform":sys.platform,"authority":False,"accepted":False,"linked":False}
    with TemporaryDirectory(prefix="df-q01-clock-") as tmp:
        path = Path(tmp)
        (path/"held.bin").write_bytes(packet)
        (path/"twin.bin").write_bytes(packet)
        with (path/"held.bin").open("rb", buffering=0) as original, (path/"twin.bin").open("rb", buffering=0) as twin:
            origin_id, twin_id = file_id(original.fileno()), file_id(twin.fileno())
            need(origin_id != twin_id, "DISTINCT_CONTROL")
            pin = PacketPin(attempt, keyset, origin_id, fixture.args["expected"])
            rate = counter(freq)
            n0,q0 = ticks(),counter(qpc)
            # Retain the fixture DB stamp: this terminal is not a database.
            stamp = fixture.open.frozen._replace(until_tick=n0+60_000, until_qpc=q0+60*rate)
            held = fixture.open._replace(frozen=stamp,frequency=rate)
            # The ledger label is fixture-only. D2 or any real ledger is not called.
            floor = Cut(held,n0,q0,"consumed_here")
            before = Cut(held,ticks(),counter(qpc),"consumed_here")
            def observe(fd):
                identity = file_id(fd.fileno())
                raw = read_held(fd, len(packet))
                need(file_id(fd.fileno()) == identity, "READ_OBJECT_CHANGED")
                return Observation(identity, raw, reference.controller)
            first = observe(original)
            control = observe(twin)
            last = observe(original)
            after = Cut(held,ticks(),counter(qpc),"consumed_here")
            need(control.packet == first.packet == packet, "DISTINCT_CONTROL_BYTES")
            need(file_id(original.fileno()) == origin_id and rate == counter(freq), "STABLE_CONTEXT")
            args=(held,reference.controller,pin,floor,before,after,first)
            yes=compare_observations(*args,last)
            no=compare_observations(*args,control)
            need(yes["reason"]=="window_and_pair_consistent_only" and not yes["authority"], "WINDOW")
            need(no["reason"]=="after_terminal_object" and not no["authority"], "TWIN")
            result.update(status=yes["status"],native_clock_window=True,held_object_verified=True,
                          same_bytes_distinct_object_rejected=True, envelope="Q1WTEST1",
                          db_object_observed=False, product_same_open_proven=False)
    need(not path.exists(), "FIXTURE_CLEANUP")
    return dict(result,cleanup=True)

try:
    print(json.dumps(main(),sort_keys=True))
except (OSError, ValueError) as exc:
    key = str(exc) if type(exc) is FixtureError else "WIN32_OR_IO"
    print(json.dumps({"stage":key,"status":"failed_synthetic_only","accepted":False}))
    raise SystemExit(1)
