"""Test-only transport for the two unchanged stock R58 Win32 programs.

Call only in the disposable GitHub-hosted credentialed ordinary-user worker.
No global input, redirection into the stock process, configuration changes,
historic artifacts, or recalculation of the independently supplied manifest pin.
"""
import ctypes
from ctypes import wintypes as W
from hashlib import sha256
import os
from pathlib import Path
import re
import subprocess
import time

if os.name != "nt":
    raise RuntimeError("This native console harness can only be imported on Windows.")

K = ctypes.WinDLL("kernel32", use_last_error=True)
U = ctypes.WinDLL("user32", use_last_error=True)
DWORD_P = ctypes.POINTER(W.DWORD)
BAD_HANDLE = ctypes.c_void_p(-1).value
LINE_INPUT = 0x0002
STD_IDS = tuple(W.DWORD(slot).value for slot in (-10, -11, -12))
STOCK_NAMES = ("DistillFlow-Q01-Review.exe", "DistillFlow-R51-Review.exe")
GOOD = "FILES_MATCHED_REVIEW_ONLY"
HOLD = "HOLD_NO_QUALIFICATION"


class Coord(ctypes.Structure):
    _fields_ = [("X", W.SHORT), ("Y", W.SHORT)]


class SmallRect(ctypes.Structure):
    _fields_ = [(s, W.SHORT) for s in ("Left", "Top", "Right", "Bottom")]


class ScreenInfo(ctypes.Structure):
    _fields_ = [
        ("size", Coord), ("cursor", Coord), ("attributes", W.WORD),
        ("window", SmallRect), ("maximum", Coord),
    ]


class Key(ctypes.Structure):
    _fields_ = [
        ("down", W.BOOL), ("repeat", W.WORD), ("vk", W.WORD),
        ("scan", W.WORD), ("character", W.WCHAR), ("state", W.DWORD),
    ]


class Event(ctypes.Union):
    _fields_ = [("key", Key), ("native_size", W.DWORD * 4)]


class Record(ctypes.Structure):
    _fields_ = [("kind", W.WORD), ("event", Event)]


def bind(dll, name, returns, *args):
    f = getattr(dll, name)
    f.argtypes = args
    f.restype = returns
    return f


free = bind(K, "FreeConsole", W.BOOL)
alloc = bind(K, "AllocConsole", W.BOOL)
open_console = bind(K, "CreateFileW", W.HANDLE, W.LPCWSTR, W.DWORD, W.DWORD,
                    W.LPVOID, W.DWORD, W.DWORD, W.HANDLE)
close = bind(K, "CloseHandle", W.BOOL, W.HANDLE)
mode_of = bind(K, "GetConsoleMode", W.BOOL, W.HANDLE, DWORD_P)
get_std = bind(K, "GetStdHandle", W.HANDLE, W.DWORD)
set_std = bind(K, "SetStdHandle", W.BOOL, W.DWORD, W.HANDLE)
console_pids = bind(K, "GetConsoleProcessList", W.DWORD, DWORD_P, W.DWORD)
screen_info = bind(K, "GetConsoleScreenBufferInfo", W.BOOL, W.HANDLE,
                   ctypes.POINTER(ScreenInfo))
read_screen = bind(K, "ReadConsoleOutputCharacterW", W.BOOL, W.HANDLE, W.LPWSTR,
                   W.DWORD, Coord, DWORD_P)
write_input = bind(K, "WriteConsoleInputW", W.BOOL, W.HANDLE, ctypes.POINTER(Record),
                   W.DWORD, DWORD_P)
vk_scan = bind(U, "VkKeyScanW", W.SHORT, W.WCHAR)
scan_code = bind(U, "MapVirtualKeyW", W.UINT, W.UINT, W.UINT)


class ConsoleBlocked(RuntimeError):
    """No genuine stock input/output semantics established for this case."""
    status = "BLOCKED_CONSOLE_OR_POLICY"

    def __init__(self, phase, *, transcript="", native_error=None, exit_code=None):
        super().__init__(phase)
        self.evidence = dict(status=self.status, phase=phase, native_error=native_error,
                             exit_code=exit_code, transcript=transcript)


class StockMismatch(RuntimeError):
    """Full genuine console interaction observed, but semantic result was wrong."""
    status = "STOCK_CONSOLE_RESULT_MISMATCH"

    def __init__(self, evidence):
        super().__init__(self.status)
        self.evidence = dict(evidence, status=self.status)


def must(ok, phase):
    if not ok:
        raise ConsoleBlocked(phase, native_error=ctypes.get_last_error())


def handle(name):
    result = open_console(name, 0xC0000000, 3, None, 3, 0, None)
    must(result not in (None, BAD_HANDLE), "open_" + name)
    return result


def mode(h, phase):
    flag = W.DWORD()
    must(mode_of(h, ctypes.byref(flag)), phase)
    return flag.value


def console_screen(h):
    info = ScreenInfo()
    must(screen_info(h, ctypes.byref(info)), "get_screen_geometry")
    width, y = info.size.X, info.cursor.Y
    if not (1 <= width <= 512 and 0 <= y < 100):
        raise ConsoleBlocked("screen_bounds_changed")
    size = width * (y + 1)
    buf = ctypes.create_unicode_buffer(size + 1)
    n = W.DWORD()
    must(read_screen(h, buf, size, Coord(0, 0), ctypes.byref(n)),
         "read_screen_buffer")
    if n.value != size:
        raise ConsoleBlocked("short_screen_read")
    return "\n".join("".join(buf[i:i + width]).rstrip(" \x00")
                     for i in range(0, size, width)).strip()


def send_line(h, line):
    # Only printable synthetic ASCII and the explicit final RETURN.
    chars = line + "\r"
    records = (Record * (2 * len(chars)))()
    for i, ch in enumerate(chars):
        vk = 0x0D if ch == "\r" else (vk_scan(ch) & 0xFF)
        if vk == 0xFF:   # still carry the printable character itself
            vk = 0
        scan = scan_code(vk, 0) if vk else 0
        records[2 * i].kind = records[2 * i + 1].kind = 1  # KEY_EVENT
        records[2 * i].event.key = Key(True, 1, vk, scan, ch, 0)
        records[2 * i + 1].event.key = Key(False, 1, vk, scan, ch, 0)
    n = W.DWORD()
    must(write_input(h, records, len(records), ctypes.byref(n)), "write_console_input")
    if n.value != len(records):
        raise ConsoleBlocked("short_console_input")
    return n.value


def wait_for(h, proc, deadline, prompt, phase):
    screen = ""
    while time.monotonic() < deadline:
        screen = console_screen(h)
        if prompt in screen:
            return screen
        if proc.poll() is not None:
            raise ConsoleBlocked(phase + "_early_exit", transcript=screen,
                                 exit_code=proc.returncode)
        time.sleep(0.03)
    raise ConsoleBlocked(phase + "_timeout", transcript=screen, exit_code=proc.poll())


def run_stock_console(pe, manifest, manifest_pin, cwd, expected_status, expected_hashes=None,
                      *, expected_pe_sha256, timeout=14):
    """Return screen/receipt; raise ConsoleBlocked for transport or StockMismatch for results.

    expected_hashes is exactly {'manifest': pin, 'first': sha, 'second': sha}
    on a positive case; omit for HOLD. The driver supplies only known synthetic fixtures.
    This helper verifies the PE bytes but never opens the fixture manifest or evidence.
    """
    pe, cwd = Path(pe).resolve(strict=True), Path(cwd).resolve(strict=True)
    manifest = str(manifest)
    if (pe.name not in STOCK_NAMES or sha256(pe.read_bytes()).hexdigest() != expected_pe_sha256
            or not re.fullmatch(r"[a-f0-9]{64}", expected_pe_sha256)):
        raise ValueError("Expected exact stock PE and SHA-256.")
    if (not re.fullmatch(r"[a-f0-9]{64}", manifest_pin)
            or not re.fullmatch(r"[A-Za-z]:\\[ -~]{1,247}", manifest)
            or not 2 <= timeout <= 30):
        raise ValueError("Expected bounded local synthetic inputs.")
    if (expected_status not in (GOOD, HOLD)
            or (expected_status == HOLD and expected_hashes is not None)
            or (expected_status == GOOD and (
                not isinstance(expected_hashes, dict)
                or set(expected_hashes) != {"manifest", "first", "second"}
                or expected_hashes["manifest"] != manifest_pin
                or not all(isinstance(v, str) and re.fullmatch(r"[a-f0-9]{64}", v)
                           for v in expected_hashes.values())))):
        raise ValueError("Expected pinned semantic assertion.")

    original = [get_std(slot) for slot in STD_IDS]
    handles = []
    started = None
    allocated = False
    evidence = None
    cleanup_failure = []
    try:
        must(free(), "detach_worker_only")
        must(alloc(), "allocate_private_console")
        allocated = True
        cin = handle("CONIN$")
        handles.append(cin)
        cout = handle("CONOUT$")
        handles.append(cout)
        mode_in = mode(cin, "read_input_mode")
        mode_out = mode(cout, "read_output_mode")
        if not mode_in & LINE_INPUT:
            raise ConsoleBlocked("enable_line_input_missing")

        for slot, h in zip(STD_IDS, (cin, cout, cout)):
            must(set_std(slot, h), "set_local_console_handles")
        try:
            # No shell, no PIPE, no pseudo console, no stock arguments, no
            # CREATE_NEW_CONSOLE: only this worker's real console attachment.
            started = subprocess.Popen([str(pe)], executable=str(pe), cwd=cwd,
                                       close_fds=True, creationflags=0)
        except OSError as err:
            raise ConsoleBlocked("start_exact_stock", native_error=err.winerror) from None
        end = time.monotonic() + timeout
        wait_for(cout, started, end, "Paste the full local manifest path", "stock_path_prompt")
        pids = (W.DWORD * 16)()
        count = console_pids(pids, len(pids))
        must(count, "list_console_processes")
        if count != 2 or set(pids[:count]) != {os.getpid(), started.pid}:
            raise ConsoleBlocked("stock_not_alone_in_worker_private_console")

        events = send_line(cin, manifest)
        wait_for(cout, started, end,
                 "Paste the independently supplied lowercase", "stock_pin_prompt")
        events += send_line(cin, manifest_pin)
        transcript = wait_for(cout, started, end, "Press Enter to close.", "stock_close_prompt")
        events += send_line(cin, "")
        try:
            exit_code = started.wait(timeout=max(0.05, end - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise ConsoleBlocked("stock_did_not_exit_after_return", transcript=transcript) from None

        evidence = {
            "status": "NATIVE_STOCK_CONSOLE_OBSERVED", "stock_file": pe.name,
            "pe_sha256": expected_pe_sha256, "argument_count": 0,
            "ordinary_worker_console_only": True, "input_mode": mode_in,
            "output_mode": mode_out, "line_input": True, "stock_in_private_console": True,
            "input_records_written": events, "exit_code": exit_code,
            "transcript": transcript, "expected_status": expected_status,
        }
    finally:
        if started is not None and started.poll() is None:
            try:
                started.kill()
                started.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                cleanup_failure.append("test_stock_process")
        if allocated:
            for slot, h in zip(STD_IDS, original):
                if not set_std(slot, h):
                    cleanup_failure.append("worker_std_handle_restore")
            for h in handles:
                if not close(h):
                    cleanup_failure.append("test_console_handle")
            if not free():
                cleanup_failure.append("private_console")
        if cleanup_failure:
            exc = ConsoleBlocked("console_cleanup_failed",
                                 transcript=(evidence or {}).get("transcript", ""),
                                 exit_code=(evidence or {}).get("exit_code"))
            exc.evidence["cleanup_failures"] = cleanup_failure
            raise exc

    lines = transcript.splitlines()
    results = [line for line in lines if line in (GOOD, HOLD)]
    raw = re.findall(r"(?m)^(manifest|first|second)=([a-f0-9]{64})$", transcript)
    evidence["displayed_status"] = results
    evidence["displayed_digests"] = dict(raw)
    evidence["cleanup_ok"] = True
    if (results != [expected_status] or exit_code != (0 if expected_status == GOOD else 2)
            or len(raw) != (3 if expected_status == GOOD else 0)
            or dict(raw) != (expected_hashes or {})):
        raise StockMismatch(evidence)
    return evidence
