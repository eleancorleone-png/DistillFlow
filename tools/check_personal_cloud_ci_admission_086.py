"""Unshipped Windows CI launch witness for 086. No product effect authority."""
import copy
import ctypes as C
from ctypes import wintypes as W
from contextlib import ExitStack, contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sys

MARKER = "DF_CI_ADMISSION_WITNESS_086"
NAMES = ("original.py", "proposal.json", "cases.json")
KEYS = ("sid", "run_id", "run_attempt", "commit", "nonce", "bundle_sha256")
BAD = C.c_void_p(-1).value
LIMIT = 262144


class Reject(Exception):
    pass


def need(condition, reason):
    if not condition:
        raise Reject(reason)


def api(dll, name, result, *args):
    fun = getattr(dll, name)
    fun.restype, fun.argtypes = result, args
    return fun


class Info(C.Structure):
    _fields_ = [("attributes", W.DWORD), ("created", W.FILETIME),
                ("accessed", W.FILETIME), ("written", W.FILETIME),
                ("volume", W.DWORD), ("size_hi", W.DWORD), ("size_lo", W.DWORD),
                ("links", W.DWORD), ("index_hi", W.DWORD), ("index_lo", W.DWORD)]


def bind():
    k = C.WinDLL("kernel32", use_last_error=True)
    a = C.WinDLL("advapi32", use_last_error=True)
    H, D, B, P = W.HANDLE, W.DWORD, W.BOOL, C.c_void_p
    f = {}
    signatures = [
        (k, "CreateFileW", H, W.LPCWSTR, D, D, P, D, D, H),
        (k, "CloseHandle", B, H),
        (k, "GetFileInformationByHandle", B, H, C.POINTER(Info)),
        (k, "GetFinalPathNameByHandleW", D, H, W.LPWSTR, D, D),
        (k, "ReadFile", B, H, P, D, C.POINTER(D), P),
        (k, "GetCurrentProcess", H),
        (k, "LocalFree", H, H),
        (a, "OpenProcessToken", B, H, D, C.POINTER(H)),
        (a, "GetTokenInformation", B, H, D, P, D, C.POINTER(D)),
        (a, "ConvertSidToStringSidW", B, P, C.POINTER(W.LPWSTR)),
    ]
    for dll, name, result, *args in signatures:
        f[name] = api(dll, name, result, *args)
    return f


def wincheck(ok):
    if not ok:
        raise C.WinError(C.get_last_error())


def token(f):
    h = W.HANDLE()
    wincheck(f["OpenProcessToken"](f["GetCurrentProcess"](), 8, C.byref(h)))
    try:
        needed = W.DWORD()
        f["GetTokenInformation"](h, 1, None, 0, C.byref(needed))
        need(0 < needed.value < 4096, "TOKEN_SIZE")
        value = C.create_string_buffer(needed.value)
        wincheck(f["GetTokenInformation"](h, 1, value, needed.value, C.byref(needed)))
        label = W.LPWSTR()
        sid = C.cast(value, C.POINTER(C.c_void_p))[0]
        wincheck(f["ConvertSidToStringSidW"](sid, C.byref(label)))
        try:
            user = label.value
        finally:
            f["LocalFree"](C.cast(label, W.HANDLE))
        values = []
        for kind in (18, 20):
            result = W.DWORD()
            wincheck(f["GetTokenInformation"](h, kind, C.byref(result), 4, C.byref(needed)))
            values.append(result.value)
        need(values == [1, 0], "NOT_ORDINARY_TOKEN")
        return dict(sid=user, elevation_type=values[0], elevated=values[1])
    finally:
        f["CloseHandle"](h)


@contextmanager
def opened(f, path, *, access=0x80000000, share=1):
    # OPEN_EXISTING, BACKUP_SEMANTICS, OPEN_REPARSE_POINT; no create or writes.
    h = f["CreateFileW"](str(path), access, share, None, 3, 0x02200000, None)
    wincheck(h not in (None, BAD))
    try:
        yield h
    finally:
        f["CloseHandle"](h)


def identity(f, path, h, *, directory):
    info = Info()
    wincheck(f["GetFileInformationByHandle"](h, C.byref(info)))
    need(not info.attributes & 0x400, "REPARSE")
    need(bool(info.attributes & 0x10) == directory, "TYPE")
    need(directory or info.links == 1, "LINK_COUNT")
    final = C.create_unicode_buffer(32768)
    n = f["GetFinalPathNameByHandleW"](h, final, len(final), 0)
    need(0 < n < len(final), "FINAL_PATH")
    expected = "\\\\?\\" + str(path)
    need(final.value.casefold() == expected.casefold(), "REDIRECT")
    return [info.volume, (info.index_hi << 32) | info.index_lo]


def read(f, h):
    output = bytearray()
    buff, size = C.create_string_buffer(16384), W.DWORD()
    while True:
        wincheck(f["ReadFile"](h, buff, len(buff), C.byref(size), None))
        if size.value == 0:
            return bytes(output)
        output.extend(buff.raw[:size.value])
        need(len(output) <= LIMIT, "TOO_LARGE")


def nodup(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "DUP_KEY")
        result[key] = value
    return result


def document(f, stack, path):
    h = stack.enter_context(opened(f, path))
    identity(f, path, h, directory=False)
    raw = read(f, h)
    return json.loads(raw.decode("utf-8"), object_pairs_hook=nodup), hashlib.sha256(raw).hexdigest()


def prohibited_open(f, path, access):
    try:
        with opened(f, path, access=access, share=7):
            raise Reject("MUTATION_ACCESS_GRANTED")
    except OSError as exc:
        need(exc.winerror == 5, "DENIAL_NOT_ACCESS_DENIED")


def validate(plan, launch, observed):
    need(set(launch) == set(KEYS), "LAUNCH_KEYS")
    need(plan["schema"] == "DF.CI.ADMISSION.086/1", "SCHEMA")
    for key in KEYS:
        need(type(plan[key]) is str and plan[key] == launch[key], "LAUNCH_" + key.upper())
    need(re.fullmatch(r"[1-9][0-9]*", launch["run_id"]) is not None and
         re.fullmatch(r"[1-9][0-9]*", launch["run_attempt"]) is not None and
         re.fullmatch(r"[0-9a-f]{40}", launch["commit"]) is not None and
         re.fullmatch(r"[0-9a-f]{64}", launch["bundle_sha256"]) is not None and
         len(launch["nonce"]) >= 16, "LAUNCH_FORMAT")
    need(plan["sid"] == observed["token"]["sid"], "TOKEN_SID")
    need(plan["anchor_id"] == observed["anchor_id"], "ANCHOR")
    need(plan["sets"] == observed["sets"], "ORDER_ROOT_INPUT")


def verdict(f, anchor, stack):
    protected = [anchor.parent, anchor, anchor / "tools", Path(__file__), anchor / "launch-086.json",
                 anchor / "admission-086.json", anchor / "admission-086"]
    for name in ("a", "b"):
        group = anchor / "admission-086" / name
        protected.extend([group, *(group / leaf for leaf in NAMES)])
    for path in protected:
        # Actual non-mutating access attempts. No test while read handles are held.
        for access in (2, 4, 0x10000, 0x40000, 0x80000):
            prohibited_open(f, path, access)
    prohibited_open(f, anchor / "admission-086" / "unreadable.txt", 0x80000000)
    for parent in (anchor.parent, anchor.parent / "scratch"):
        identity(f, parent, stack.enter_context(opened(f, parent)), directory=True)
    anchor_h = stack.enter_context(opened(f, anchor))
    native_anchor = identity(f, anchor, anchor_h, directory=True)
    # Keep independently opened ancestor handles, reject redirects, block replacement.
    for path in (anchor / "tools", anchor / "admission-086"):
        identity(f, path, stack.enter_context(opened(f, path)), directory=True)
    self_path = Path(__file__)
    identity(f, self_path, stack.enter_context(opened(f, self_path)), directory=False)
    plan, plan_sha = document(f, stack, anchor / "admission-086.json")
    launch, launch_sha = document(f, stack, anchor / "launch-086.json")
    observed = {"token": token(f), "anchor_id": native_anchor, "sets": []}
    need([s["name"] for s in plan["sets"]] == ["a", "b"], "GROUP_ORDER")
    for name, entry in zip(("a", "b"), plan["sets"], strict=True):
        group = anchor / "admission-086" / name
        identity(f, group, stack.enter_context(opened(f, group)), directory=True)
        root = Path(entry["root_path"])
        need(root == anchor.parent / "scratch" / ("admit-086-" + name), "ROOT_PATH")
        root_h = stack.enter_context(opened(f, root))
        root_id = identity(f, root, root_h, directory=True)
        need(not any(root.iterdir()), "NONEMPTY_ROOT")
        item = dict(name=name, root_path=str(root), root_id=root_id, inputs=[])
        for leaf in NAMES:
            path = group / leaf
            h = stack.enter_context(opened(f, path))
            item["inputs"].append(dict(name=leaf, id=identity(f, path, h, directory=False),
                                       sha256=hashlib.sha256(read(f, h)).hexdigest()))
        observed["sets"].append(item)
    need(observed["sets"][0]["root_id"] != observed["sets"][1]["root_id"], "DUP_ROOT")
    for i in range(len(NAMES)):
        need(observed["sets"][0]["inputs"][i]["sha256"] !=
             observed["sets"][1]["inputs"][i]["sha256"], "DUP_INPUT")
    validate(plan, launch, observed)
    cases = (
        ("WRONG_SID", lambda p: p.update(sid=p["sid"] + "-0")),
        ("PRIOR_RUN", lambda p: p.update(run_id="0")),
        ("PRIOR_ATTEMPT", lambda p: p.update(run_attempt="0")),
        ("WRONG_NONCE", lambda p: p.update(nonce="0" * 64)),
        ("WRONG_ANCHOR", lambda p: p.update(anchor_id=[0, 0])),
        ("WRONG_ROOT", lambda p: p["sets"][0].update(root_id=p["sets"][1]["root_id"])),
        ("WRONG_ORDER", lambda p: p["sets"][0]["inputs"].reverse()),
        ("WRONG_DIGEST", lambda p: p["sets"][0]["inputs"][0].update(sha256="0" * 64)),
        ("REPLACED_SAME_BYTES", lambda p: p["sets"][0]["inputs"][0].update(id=[0, 0])),
    )
    negatives = {}
    for label, mutate in cases:
        changed = copy.deepcopy(plan)
        mutate(changed)
        try:
            validate(changed, launch, observed)
        except Reject as exc:
            negatives[label] = str(exc)
        else:
            raise Reject("NEGATIVE_ACCEPTED_" + label)
    return dict(status="PASS", scope="NONMUTATING_CI_ONLY", **launch,
                formal_acceptance=False, effectful_writer_invoked=False,
                plan_sha256=plan_sha, launch_sha256=launch_sha, observed=observed,
                protected_paths_access_denied=len(protected), unreadable_leaf_access_denied=True,
                predicate_negatives=negatives)


def main():
    try:
        need(os.name == "nt" and sys.flags.isolated and sys.flags.dont_write_bytecode,
             "WINDOWS_ISOLATED_ONLY")
        need(len(sys.argv) == 1, "CALLER_ARGUMENTS")
        own = Path(__file__)
        need(own.is_absolute() and own.name == "check_personal_cloud_ci_admission_086.py" and
             own.parent.name == "tools" and own.parent.parent.name == "input", "LAUNCH_PATH")
        with ExitStack() as stack:
            result = verdict(bind(), own.parent.parent, stack)
        code = 0
    except (Reject, OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        reason = str(exc) if isinstance(exc, Reject) else type(exc).__name__
        result, code = dict(status="HOLD", reason=reason), 2
    print(json.dumps(dict(marker=MARKER, **result), sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
