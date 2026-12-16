"""Credentialed ordinary-worker boundary for the pinned R58 native console proof."""
import ctypes as c
from ctypes import wintypes as w
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import re
import sys

BASE = Path(__file__).resolve().parent
# Exact absolute module load: the worker has no permission to list this input
# directory, and a normal import's FileFinder depends on directory listing.
spec = spec_from_file_location("r58_stock_console", BASE / "r58_stock_console.py")
if spec is None or spec.loader is None:
    raise SystemExit(1)
console_module = module_from_spec(spec)
sys.modules[spec.name] = console_module
spec.loader.exec_module(console_module)
ConsoleBlocked = console_module.ConsoleBlocked
StockMismatch = console_module.StockMismatch
run_stock_console = console_module.run_stock_console


def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def api(dll, name, result, *args):
    f = getattr(dll, name)
    f.restype, f.argtypes = result, args
    return f


K = c.WinDLL("kernel32", use_last_error=True)
A = c.WinDLL("advapi32", use_last_error=True)
close = api(K, "CloseHandle", w.BOOL, w.HANDLE)
open_file = api(K, "CreateFileW", w.HANDLE, w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID,
                w.DWORD, w.DWORD, w.HANDLE)
INVALID = w.HANDLE(-1).value
OPEN_EXISTING = 3
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
DELETE = 0x10000
FILE_READ_ATTRIBUTES = 0x80
FILE_ADD_FILE = 2
FILE_DELETE_CHILD = 0x40
ACCESS_DENIED = 5


def actual_token(expected):
    current = api(K, "GetCurrentProcess", w.HANDLE)
    thread = api(K, "GetCurrentThread", w.HANDLE)
    open_process = api(A, "OpenProcessToken", w.BOOL, w.HANDLE, w.DWORD,
                       c.POINTER(w.HANDLE))
    open_thread = api(A, "OpenThreadToken", w.BOOL, w.HANDLE, w.DWORD, w.BOOL,
                      c.POINTER(w.HANDLE))
    inspect = api(A, "GetTokenInformation", w.BOOL, w.HANDLE, c.c_int, w.LPVOID, w.DWORD,
                  c.POINTER(w.DWORD))
    to_text = api(A, "ConvertSidToStringSidW", w.BOOL, w.LPVOID, c.POINTER(w.LPWSTR))
    to_sid = api(A, "ConvertStringSidToSidW", w.BOOL, w.LPCWSTR, c.POINTER(w.LPVOID))
    release = api(K, "LocalFree", w.HANDLE, w.HANDLE)
    member = api(A, "CheckTokenMembership", w.BOOL, w.HANDLE, w.LPVOID, c.POINTER(w.BOOL))

    out = w.HANDLE()
    if open_thread(thread(), 8, True, c.byref(out)):
        close(out)
        raise RuntimeError("IMPERSONATING")
    need(c.get_last_error() == 1008, "THREAD_TOKEN_UNVERIFIED")
    need(open_process(current(), 8, c.byref(out)), "PROCESS_TOKEN_MISSING")

    def info(kind):
        n = w.DWORD()
        c.set_last_error(0)
        ok = inspect(out, kind, None, 0, c.byref(n))
        err = c.get_last_error()
        need(not ok and err == 122 and c.sizeof(w.LPVOID) <= n.value <= 2048,
             f"TOKEN_SIZE_KIND_{kind}_WINERROR_{err}_BYTES_{n.value}")
        blob = c.create_string_buffer(n.value)
        c.set_last_error(0)
        ok = inspect(out, kind, blob, len(blob), c.byref(n))
        need(ok and c.sizeof(w.LPVOID) <= n.value <= len(blob),
             f"TOKEN_QUERY_KIND_{kind}_WINERROR_{c.get_last_error()}_BYTES_{n.value}")
        return blob

    def numeric(kind):
        value, n = w.DWORD(), w.DWORD()
        c.set_last_error(0)
        ok = inspect(out, kind, c.byref(value), c.sizeof(value), c.byref(n))
        need(ok and n.value == c.sizeof(value),
             f"TOKEN_QUERY_KIND_{kind}_WINERROR_{c.get_last_error()}_BYTES_{n.value}")
        return value.value

    def label(kind):
        blob = info(kind)
        ptr = c.cast(blob, c.POINTER(w.LPVOID))[0]
        string = w.LPWSTR()
        need(to_text(ptr, c.byref(string)), "TOKEN_SID_TEXT_FAILED")
        try:
            return string.value
        finally:
            release(c.cast(string, w.HANDLE))

    def enabled(sid_string):
        sid = w.LPVOID()
        need(to_sid(sid_string, c.byref(sid)), "SID_CONVERSION_FAILED")
        try:
            flag = w.BOOL()
            need(member(None, sid, c.byref(flag)), "MEMBERSHIP_QUERY_FAILED")
            return bool(flag.value)
        finally:
            release(sid)

    try:
        result = {"process_sid": label(1), "integrity_sid": label(25),
                  "elevation_type": numeric(18), "elevated": bool(numeric(20)),
                  "thread_token_absent": True, "builtin_users_enabled": enabled("S-1-5-32-545"),
                  "builtin_administrators_enabled": enabled("S-1-5-32-544")}
        need(result == {"process_sid": expected, "integrity_sid": "S-1-16-8192",
                        "elevation_type": 1, "elevated": False, "thread_token_absent": True,
                        "builtin_users_enabled": True, "builtin_administrators_enabled": False},
             "ORDINARY_TOKEN_UNVERIFIED")
        return result
    finally:
        close(out)


def probe(path, desired, directory):
    # Request a capability without changing anything. OPEN_EXISTING, never
    # creation/truncation/delete-on-close; always close any unexpected handle.
    flags = 0x00200000 | (0x02000000 if directory else 0)
    handle = open_file(str(path), desired, 7, None, OPEN_EXISTING, flags, None)
    if handle == INVALID:
        return c.get_last_error()
    need(close(handle), "PROBE_HANDLE_CLOSE_FAILED")
    return 0


def check_acl(entries, report):
    seen = set()
    for entry in entries:
        path, directory = Path(entry["path"]), entry["directory"]
        need(path.is_absolute() and entry["id"] not in seen and type(directory) is bool,
             "PROBE_SCOPE")
        seen.add(entry["id"])
        initial = probe(path, FILE_READ_ATTRIBUTES if directory else GENERIC_READ, directory)
        results = {"id": entry["id"], "read_open_winerror": initial,
                   "write_open_winerror": probe(path, FILE_ADD_FILE if directory
                                                else GENERIC_WRITE, directory),
                   "delete_open_winerror": probe(path, DELETE, directory)}
        if directory:
            results["delete_child_open_winerror"] = probe(path, FILE_DELETE_CHILD, True)
        report.append(results)
        need(initial == 0 and all(v == ACCESS_DENIED for k, v in results.items()
                                  if k not in ("id", "read_open_winerror")), "ACL_PROBE_FAILED")


def main(report, expected_sid, plan_path, plan_pin, scratch):
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
         "ISOLATED_WINDOWS_REQUIRED")
    need(re.fullmatch(r"S-1-5-21(?:-\d+){4}", expected_sid)
         and re.fullmatch(r"[0-9a-f]{64}", plan_pin), "HANDOFF_SYNTAX")
    report["phase"] = "token"
    report["token"] = actual_token(expected_sid)
    report["phase"] = "readonly_plan"
    with plan_path.open("rb") as stream:
        raw = stream.read(16385)
    need(len(raw) <= 16384 and sha256(raw).hexdigest() == plan_pin, "PLAN_PIN_MISMATCH")
    plan = json.loads(raw)
    need(plan["expected_sid"] == expected_sid and plan["profile"] == "DF-R58-CLOUD-004/1",
         "PLAN_SCOPE")
    report["plan_sha256"] = plan_pin
    ids = ("q01-exact", "q01-wrong-sid", "q01-wrong-external-sha",
           "q01-wrong-evidence-sha", "q01-wrong-path",
           "r51-archived-pins-missing-evidence", "r51-synthetic-pins")
    need(tuple(x["id"] for x in plan["cases"]) == ids, "CASE_SCOPE")

    report["phase"] = "acl_probes"
    report["access_probes"] = []
    check_acl(plan["access_probes"], report["access_probes"])
    report["phase"] = "stock_console"
    report["cases"] = []
    for case in plan["cases"]:
        pkg = plan["stock"][case["profile"]]
        pe = plan_path.parent / pkg["filename"]
        positive = case["expected_status"] == "FILES_MATCHED_REVIEW_ONLY"
        hashes = ({"manifest": case["pin"], "first": plan["evidence"]["first_sha256"],
                   "second": plan["evidence"]["second_sha256"]} if positive else None)
        try:
            result = run_stock_console(pe, case["path_for_input"], case["pin"], scratch,
                                       case["expected_status"], hashes,
                                       expected_pe_sha256=pkg["sha256"])
        except (ConsoleBlocked, StockMismatch) as exc:
            report["cases"].append({"id": case["id"], **exc.evidence})
            report["status"] = ("BLOCKED_CONSOLE_OR_POLICY" if isinstance(exc, ConsoleBlocked)
                                else "NATIVE_R58_STOCK_MISMATCH")
            return
        need(result["exit_code"] == case["expected_exit"], "STOCK_EXIT_CODE")
        report["cases"].append({"id": case["id"], **result})
    report["status"] = "NATIVE_R58_ORDINARY_REVIEW_ONLY_PASS"
    report["phase"] = "complete"


if __name__ == "__main__":
    result = {"status": "NATIVE_R58_ORDINARY_HOLD", "phase": "arguments"}
    try:
        _, sid, config, config_sha, scratch = sys.argv
        main(result, sid, Path(config), config_sha, Path(scratch))
    except Exception as exc:
        result["error_kind"] = type(exc).__name__
        if type(exc) is RuntimeError:
            result["reason"] = str(exc)
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))
    raise SystemExit(0 if result["status"] == "NATIVE_R58_ORDINARY_REVIEW_ONLY_PASS" else 1)
