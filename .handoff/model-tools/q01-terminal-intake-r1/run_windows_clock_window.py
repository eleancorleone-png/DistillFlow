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
from terminal_intake import SIZE
from terminal_pair import TerminalView
from terminal_window import Cut, compare_windowed_pair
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

def need(ok, stage):
    if not ok:
        raise ValueError(stage)

def counter(fn):
    value = c_int64()
    need(fn(byref(value)) and value.value > 0, "WIN32_CLOCK")
    return value.value

def file_id(fd):
    value = FileId()
    h = msvcrt.get_osfhandle(fd)
    need(get_file(h, 18, byref(value), sizeof(value)), "WIN32_FILE_ID")
    raw = value.volume.to_bytes(8, "big") + bytes(value.file)
    need(value.volume and any(value.file), "MISSING_FILE_ID")
    return raw

def read_held(fd, expected):
    fd.seek(0)
    raw = fd.read(len(expected)+1)
    need(raw == expected and fd.read(1) == b"", "HELD_BYTES")
    return raw

def main():
    fixture = Window()
    fixture.setUp()
    reference = fixture.args["first"]
    packet = reference.terminal + reference.sender_ack
    result = {"scope":"Q01_DISPOSABLE_WINDOWS_CLOCK_AND_OBJECT_ONLY",
              "platform":sys.platform,"authority":False,"accepted":False,"linked":False}
    with TemporaryDirectory(prefix="df-q01-clock-") as tmp:
        path = Path(tmp)
        (path/"held.bin").write_bytes(packet)
        (path/"twin.bin").write_bytes(packet)
        with (path/"held.bin").open("rb", buffering=0) as original, (path/"twin.bin").open("rb", buffering=0) as twin:
            origin_id, twin_id = file_id(original.fileno()), file_id(twin.fileno())
            need(origin_id != twin_id and read_held(twin, packet)==packet, "DISTINCT_CONTROL")
            rate = counter(freq)
            n0,q0 = ticks(),counter(qpc)
            stamp = fixture.open.frozen._replace(db_file=sha256(origin_id).digest(),
                                                 until_tick=n0+60_000, until_qpc=q0+60*rate)
            held = fixture.open._replace(frozen=stamp,frequency=rate)
            # The ledger label is fixture-only. D2 or any real ledger is not called.
            floor = Cut(held,n0,q0,"consumed_here")
            before = Cut(held,ticks(),counter(qpc),"consumed_here")
            data = read_held(original,packet)
            f = TerminalView(stamp,reference.controller,data[:SIZE],data[SIZE:])
            data = read_held(original,packet)
            after = Cut(held,ticks(),counter(qpc),"consumed_here")
            last = TerminalView(stamp,reference.controller,data[:SIZE],data[SIZE:])
            need(file_id(original.fileno()) == origin_id and rate == counter(freq), "STABLE_CONTEXT")
            args=(held,reference.controller,fixture.args["expected"],floor,before)
            yes=compare_windowed_pair(*args,after,f,last)
            other=held._replace(frozen=stamp._replace(db_file=sha256(twin_id).digest()))
            no=compare_windowed_pair(*args,after._replace(held=other),f,last)
            need(yes["reason"]=="window_and_pair_consistent_only" and not yes["authority"], "WINDOW")
            need(no["reason"]=="after_open_changed" and not no["authority"], "TWIN")
            result.update(status=yes["status"],native_clock_window=True,held_object_verified=True,
                          same_bytes_distinct_object_rejected=True)
    need(not path.exists(), "FIXTURE_CLEANUP")
    return dict(result,cleanup=True)

try:
    print(json.dumps(main(),sort_keys=True))
except (OSError, ValueError) as exc:
    key = str(exc) if isinstance(exc, ValueError) else "WIN32_OR_IO"
    print(json.dumps({"stage":key,"status":"failed_synthetic_only","accepted":False}))
    raise SystemExit(1)
