"""Windows cloud pilot 089: native, read-only admission. No writer or staging."""
import ctypes as C
from ctypes import wintypes as W
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from time import time
import re
import secrets
import sys

ANCHOR = r"C:\ProgramData\DistillFlowCI089"
SYSTEM, ADMINS = "S-1-5-18", "S-1-5-32-544"
TRUSTED = {SYSTEM, ADMINS}
OS_OWNERS = TRUSTED | {"S-1-5-80-956008885-3418522649-1831038044-1853292631-2271478464"}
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
    k = C.WinDLL("kernel32", use_last_error=True, winmode=0x800)
    a = C.WinDLL("advapi32", use_last_error=True, winmode=0x800)
    H, D, B, P = W.HANDLE, W.DWORD, W.BOOL, C.c_void_p
    f = {}
    PP = C.POINTER(P)
    signatures = [
        (k, "GetDriveTypeW", W.UINT, W.LPCWSTR),
        (a, "GetSecurityInfo", D, H, D, D, PP, PP, PP, PP, PP),
        (a, "GetSecurityDescriptorControl", B, P, C.POINTER(W.WORD), C.POINTER(D)),
        (a, "IsValidAcl", B, P),
        (a, "IsValidSid", B, P),
        (a, "GetAce", B, P, D, PP),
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
        return user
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
    need(info.volume and (info.index_hi or info.index_lo), "NATIVE_ID")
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



def _sid(f, ptr):
    need(ptr and f["IsValidSid"](ptr), "SID")
    label = W.LPWSTR()
    wincheck(f["ConvertSidToStringSidW"](ptr, C.byref(label)))
    try:
        return label.value
    finally:
        f["LocalFree"](C.cast(label, W.HANDLE))


def _security(f, h, sid, *, protected=False, ancestor=False):
    owner, acl, sd = C.c_void_p(), C.c_void_p(), C.c_void_p()
    try:
        need(f["GetSecurityInfo"](h, 1, 5, C.byref(owner), None,
                                  C.byref(acl), None, C.byref(sd)) == 0, "SECURITY")
        who = _sid(f, owner.value)
        need(who in (OS_OWNERS if ancestor else TRUSTED), "OWNER")
        if ancestor:
            return
        need(sd.value and acl.value and f["IsValidAcl"](acl), "ACL")
        flags, revision = W.WORD(), W.DWORD()
        wincheck(f["GetSecurityDescriptorControl"](sd, C.byref(flags), C.byref(revision)))
        need(not protected or flags.value & 0x1000, "DACL_INHERITANCE")
        size, count = (C.c_ushort * 2).from_address(acl.value + 2)
        need(8 <= size <= 1024 and 3 <= count <= 6, "ACL_SHAPE")
        active = {}
        for i in range(count):
            ace = C.c_void_p()
            wincheck(f["GetAce"](acl, i, C.byref(ace)))
            need(acl.value + 8 <= ace.value <= acl.value + size - 16, "ACE_BOUNDS")
            typ, attrs = (C.c_ubyte * 2).from_address(ace.value)
            length = C.c_ushort.from_address(ace.value + 2).value
            need(typ == 0 and not attrs & ~0x1f and
                 16 <= length <= acl.value + size - ace.value, "ACE_KIND")
            limit = 8 + 4 * C.c_ubyte.from_address(ace.value + 9).value
            need(8 + limit <= length and limit <= 68, "ACE_SID")
            who = _sid(f, ace.value + 8)
            mask = W.DWORD.from_address(ace.value + 4).value
            need((who in TRUSTED and mask == 0x1f01ff)
                 or (who == sid and mask == 0x1200a9), "ACL_RIGHTS")
            if not attrs & 8:
                active[who] = mask
        need(set(active) == TRUSTED | {sid}, "ACL_MISSING")
    finally:
        if sd.value:
            f["LocalFree"](sd)


def _deny_mutation(f, path):
    # Test effective access on ancestors before holding handles, so a sharing
    # violation is never mistaken for authorization denial.
    for right in (0x40, 0x10000, 0x40000, 0x80000):
        try:
            with opened(f, path, access=right, share=7):
                raise Reject("ANCESTOR_MUTABLE")
        except OSError as exc:
            need(exc.winerror == 5, "ANCESTOR_DENIAL_UNKNOWN")


def _json(raw):
    def unique(pairs):
        result = dict(pairs)
        need(len(result) == len(pairs), "DUPLICATE_KEY")
        return result
    value = json.loads(raw, object_pairs_hook=unique)
    need(type(value) is dict, "JSON_OBJECT")
    return value


def _check_tree(f, path, sid, *, protected=False, directory=True, stack=None):
    if stack is None:
        with opened(f, path) as h:
            identity(f, path, h, directory=directory)
            _security(f, h, sid, protected=protected)
        return
    h = stack.enter_context(opened(f, path))
    identity(f, path, h, directory=directory)
    _security(f, h, sid, protected=protected)
    return h


def _local_dir(f, path, stack):
    h = stack.enter_context(opened(f, path, access=0x20080, share=3))
    identity(f, path, h, directory=True)


def _private_check(helper, root, parent, child, expected, stack):
    for path, entries, proof in zip((parent, child), ((child.name,), ()), expected):
        have = stack.enter_context(helper._first_directory(str(path), root, expected_entries=entries))
        need(secrets.compare_digest(have, proof), "DESTINATION_IDENTITY")


class Admission:
    def __init__(self, helper, root, tokens):
        self.stack = ExitStack()
        self.consumed = False
        try:
            self._initialize(helper, root, tokens)
        except BaseException:
            self.close()
            raise

    def _initialize(self, helper, root, tokens):
        anchor = Path(ANCHOR)
        installed = anchor / "install"
        # Package variant is necessary, but not sufficient: ordinary archives
        # cannot arm this path merely by carrying an equal manifest or flags.
        need(os.name == "nt" and root.is_relative_to(installed) and
             Path(sys.executable).is_relative_to(installed) and
             Path(sys.base_prefix).is_relative_to(installed) and
             Path(__file__) == root / "distillflow" / "_ci089_origin.py", "ORIGIN_PATH")
        need(getattr(helper, "__name__", None) == "_df_workspace_token_verified" and
             Path(helper.__file__) == root / "preview" / "launch.py" and
             helper._first_directory.__globals__ is vars(helper) and
             helper._ordinary_windows_token(), "LAUNCHER_TOKEN")
        f = self.native = bind()
        self.sid = token(f)
        need(f["GetDriveTypeW"](anchor.anchor) == 3, "DRIVE")
        for ancestor in reversed(anchor.parents):
            _deny_mutation(f, ancestor)
            h = self.stack.enter_context(opened(f, ancestor, access=0x20080, share=3))
            identity(f, ancestor, h, directory=True)
            _security(f, h, self.sid, ancestor=True)
        self.anchor = _check_tree(f, anchor, self.sid, protected=True, stack=self.stack)
        self.install = _check_tree(f, installed, self.sid, stack=self.stack)
        self.manifest = _check_tree(f, anchor / "admission.json", self.sid,
                                    protected=True, directory=False, stack=self.stack)
        manifest = _json(read(f, self.manifest))
        need(set(manifest) == {"schema", "candidate_commit", "sid", "expires_unix", "args",
                              "parent", "child", "parent_identity", "child_identity"}
             and manifest["schema"] == "DF.CI.089.ADMISSION/1"
             and manifest["sid"] == self.sid and manifest["args"] == list(tokens)
             and type(manifest["expires_unix"]) is int, "MANIFEST")
        self.expires = manifest["expires_unix"]
        need(time() < self.expires <= time() + 900, "EXPIRY")
        # Validate every interpreter/source member before exposing an admission
        # UI. Disallow reparses, hardlinks, uncontrolled owners or grafts.
        pending = [installed]
        count = 0
        while pending:
            directory = pending.pop()
            with os.scandir(directory) as entries:
                for entry in entries:
                    count += 1
                    need(count <= 24000, "INSTALL_LIMIT")
                    isdir = entry.is_dir(follow_symlinks=False)
                    path = Path(entry.path)
                    _check_tree(f, path, self.sid, directory=isdir)
                    if isdir:
                        pending.append(path)
        provenance = root / "SOURCE-PROVENANCE.json"
        with opened(f, provenance) as h:
            need(re.fullmatch(r"[0-9a-f]{40}", manifest["candidate_commit"]) and
                 _json(read(f, h))["candidate_commit"] == manifest["candidate_commit"], "CANDIDATE")
        self.helper, self.root = helper, root
        self.parent, self.child = Path(manifest["parent"]), Path(manifest["child"])
        need(str(self.parent) == manifest["parent"] and str(self.child) == manifest["child"] and
             self.child.parent == self.parent and not self.child.is_relative_to(anchor) and
             not anchor.is_relative_to(self.parent), "DESTINATION_SHAPE")
        self.expected = manifest["parent_identity"], manifest["child_identity"]
        need(all(type(s) is str and re.fullmatch("[0-9a-f]{64}", s)
                 for s in self.expected), "DESTINATION_PROOF")
        for directory in reversed(self.parent.parents):
            _local_dir(f, directory, self.stack)
        _private_check(helper, root, self.parent, self.child, self.expected, self.stack)

    def ready(self):
        need(not self.consumed and time() < self.expires, "REVOKED_OR_EXPIRED")
        need(token(self.native) == self.sid, "TOKEN_CHANGED")
        _security(self.native, self.anchor, self.sid, protected=True)
        _security(self.native, self.install, self.sid)
        _security(self.native, self.manifest, self.sid, protected=True)
        with ExitStack() as recheck:
            _private_check(self.helper, self.root, self.parent, self.child, self.expected, recheck)

    def bind_verdict(self, verdict, canonical):
        need(not self.consumed and not hasattr(self, "verdict") and type(verdict) is dict,
             "VERDICT_NOT_CURRENT")
        self.verdict, self.canonical = verdict, canonical
        self.verdict_pin = sha256(canonical(verdict)).digest()

    def consume(self, verdict):
        try:
            self.ready()
            need(verdict is self.verdict and secrets.compare_digest(
                sha256(self.canonical(verdict)).digest(), self.verdict_pin), "VERDICT_CHANGED")
        finally:
            self.consumed = True

    def close(self):
        self.consumed = True
        self.stack.close()
