"""Fixed ordinary-file comparison for the disposable Windows service harness.

The caller owns the isolated install and scratch directory. This entry never
registers services, changes tokens, grants trust, starts a writer or handles
production inputs. LocalService parent and child are the SAME principal.
"""
import ctypes as c
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_file_supervisor_r10 import run_once
from file_role_identity import _probe, _win_measure
from file_workflow_r1 import Hold

# Binary well-known SID S-1-5-19 (NT AUTHORITY\LocalService).
_LOCAL = sha256(bytes.fromhex("010100000000000513000000")).digest()


def _not_impersonating(api):
    k = c.WinDLL("kernel32.dll", use_last_error=True, winmode=0x800)
    a = c.WinDLL("advapi32.dll", use_last_error=True, winmode=0x800)
    thread = k.GetCurrentThread
    thread.restype, thread.argtypes = c.c_void_p, []
    query = a.OpenThreadToken
    query.restype = c.c_int32
    query.argtypes = [c.c_void_p, c.c_uint32, c.c_int32, c.POINTER(c.c_void_p)]
    token = c.c_void_p()
    if query(thread(), 8, True, c.byref(token)):  # TOKEN_QUERY only
        api.close(token.value)
        raise Hold("FILE_THREAD_TOKEN")
    if c.get_last_error() != 1008:  # ERROR_NO_TOKEN
        raise Hold("FILE_THREAD_UNKNOWN")


def _require_service(owner):
    if owner.subject != _LOCAL or owner.instance[2] != 0:
        raise Hold("FILE_NOT_LOCALSERVICE")
    return owner


def current_owner():
    if sys.platform != "win32" or c.sizeof(c.c_void_p) != 8:
        raise Hold("FILE_SERVICE_WIN64_ONLY")
    primary = _probe()
    api = primary._Windows()
    _not_impersonating(api)
    return _require_service(_win_measure(api, primary.H(-1).value, os.getpid(),
                                         primary.TOKEN_QUERY))


def _scratch():
    work = Path.cwd().resolve(strict=True)
    if work.is_relative_to(HERE.parents[1]):
        raise Hold("FILE_SERVICE_SCRATCH")
    for name in ("TMP", "TEMP", "TMPDIR"):
        if name == "TMPDIR" and not os.environ.get(name):
            continue
        path = Path(os.environ.get(name, ""))
        if not path.is_absolute() or path.resolve(strict=True) != work:
            raise Hold("FILE_SERVICE_SCRATCH")
    # Disallow tempfile's implicit fallback to a different location.
    tempfile.tempdir = str(work)


def execute():
    owner = current_owner()
    _scratch()
    result = run_once(expected_owner=owner)
    if (current_owner() != owner or result["identity_backend"] != "win32_token_user"
            or result["same_principal"] is not True or result["identity_checks"] != 4
            or result["compare_requests"] != 1):
        raise Hold("FILE_SERVICE_ASSOCIATION")
    return dict(result, localservice=True)


if __name__ == "__main__":
    if (sys.argv[1:] or not sys.flags.isolated or not sys.flags.no_site
            or not sys.flags.dont_write_bytecode):
        raise SystemExit(2)
    try:
        report = execute()
    except Exception:
        # Never publish a partial role receipt, SID, token or file path.
        raise SystemExit(3) from None
    print(json.dumps(report, separators=(",",":"), sort_keys=True))
