"""Original-host ordinary-file tests; no system configuration or real evidence."""
import ctypes as C
from ctypes import wintypes as W
from dataclasses import replace
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
from held_acl_r20 import Hold, compare_held_boundary, sample_held_windows_object

def check(condition, reason):
    if not condition:
        raise AssertionError(reason)

def held(path, access):
    api = C.WinDLL("kernel32", use_last_error=True).CreateFileW
    api.restype = W.HANDLE
    api.argtypes = [W.LPCWSTR, W.DWORD, W.DWORD, C.c_void_p, W.DWORD, W.DWORD, W.HANDLE]
    h = api(str(path), access, 1, None, 3, 0x00200000, None)
    check(h and h != C.c_void_p(-1).value, "ordinary fixture open failed")
    return h

def close(h):
    api = C.WinDLL("kernel32", use_last_error=True).CloseHandle
    api.restype = W.BOOL
    api.argtypes = [W.HANDLE]
    check(api(h), "close failed")

def rejects(reason, fn, *args):
    try:
        fn(*args)
    except Hold as e:
        check(str(e) == reason, (str(e), reason))
    else:
        raise AssertionError("expected HOLD: " + reason)

def main():
    check(sys.platform == "win32", "windows required")
    with TemporaryDirectory(prefix="acl20_") as d:
        a, b = Path(d) / "a", Path(d) / "b"
        a.write_bytes(b"fixture\n")
        b.write_bytes(b"fixture\n")
        h, j, k = held(a, 0x20080), None, None
        try:
            j = held(b, 0x20080)
            k = held(a, 0x80)
            expected = sample_held_windows_object(h)
            check(compare_held_boundary(h, expected) == expected, "same retained object")
            rejects("OBJECT_PIN_MISMATCH", compare_held_boundary, j, expected)
            rejects("DESCRIPTOR_PIN_MISMATCH", compare_held_boundary, h,
                    replace(expected, descriptor_sha256="0" * 64))
            rejects("DESCRIPTOR_UNAVAILABLE", sample_held_windows_object, k)
            rejects("HANDLE_REQUIRED", sample_held_windows_object, 0)
        finally:
            for item in (k, j, h):
                if item:
                    close(item)
        check(a.read_bytes() == b.read_bytes() == b"fixture\n", "unexpected payload change")
    print(json.dumps({"status":"PASS","host":"ORIGINAL_WINDOWS","fixture":"ORDINARY_SYNTHETIC",
                      "passed":["same_held_sample","different_object_denied","different_pin_denied",
                                "missing_read_control_denied","invalid_handle_denied","unchanged_payload"],
                      "effective_access_proved":False,"role_independence_proved":False,"accepted":False},
                     sort_keys=True))

if __name__ == "__main__":
    main()
