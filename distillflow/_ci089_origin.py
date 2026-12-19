"""Windows cloud pilot 090: process-bound read-only admission. No writer or staging."""
import ctypes as C
from ctypes import wintypes as W
from contextlib import ExitStack, contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
from time import monotonic, sleep, time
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
        (k, "GetCurrentProcessId", D),
        (k, "GetProcessTimes", B, H, *([C.POINTER(W.FILETIME)] * 4)),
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


def current_process(f):
    pid = f["GetCurrentProcessId"]()
    times = [W.FILETIME() for _ in range(4)]
    wincheck(f["GetProcessTimes"](f["GetCurrentProcess"](), *(C.byref(t) for t in times)))
    created = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
    need(pid and created, "PROCESS_IDENTITY_UNAVAILABLE")
    return pid, created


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


def _check_tree(f, path, sid, *, protected=False, directory=True, stack=None, share=1):
    if stack is None:
        with opened(f, path) as h:
            identity(f, path, h, directory=directory)
            _security(f, h, sid, protected=protected)
        return
    h = stack.enter_context(opened(f, path, share=share))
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
    def __init__(self, helper, root, tokens, *, keep=False):
        self.keep = keep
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
        need(helper is sys.modules["__main__"] and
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
        # Permit trusted issuer publication beneath the held anchor; still no delete sharing.
        self.anchor = _check_tree(f, anchor, self.sid, protected=True, stack=self.stack, share=3)
        self.anchor_id = identity(f, anchor, self.anchor, directory=True)
        self.install = _check_tree(f, installed, self.sid, stack=self.stack)
        until = monotonic() + 10
        while True:
            try:
                self.manifest = _check_tree(f, anchor / ("result-keep-090.json" if self.keep else "admission-090.json"), self.sid,
                                            protected=True, directory=False, stack=self.stack)
                break
            except OSError as exc:
                if exc.winerror != 2 or monotonic() >= until:
                    raise
                sleep(0.05)
        manifest = _json(read(f, self.manifest))
        extras = {"leaf", "source_provenance_sha256", "bundle_sha256"} if self.keep else set()
        need(set(manifest) == {"schema", "candidate_commit", "sid", "issued_unix", "expires_unix",
                              "args", "parent", "child", "parent_identity", "child_identity",
                              "process_id", "process_creation_filetime"} | extras
             and manifest["schema"] == ("DF.CI.090.RESULT_KEEP/1" if self.keep else "DF.CI.090.ADMISSION/1")
             and manifest["args"] == list(tokens)
             and all(type(manifest[k]) is int for k in ("issued_unix", "expires_unix",
                                                        "process_id", "process_creation_filetime"))
             and 0 < manifest["process_id"] < (1 << 32)
             and 0 < manifest["process_creation_filetime"] < (1 << 64), "MANIFEST")
        need(manifest["sid"] == self.sid, "CI090_MANIFEST_SID")
        self.issued, self.expires = manifest["issued_unix"], manifest["expires_unix"]
        need(self.issued <= time() < self.expires <= self.issued + 120, "CI090_MANIFEST_EXPIRY")
        self.process = manifest["process_id"], manifest["process_creation_filetime"]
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
        if self.keep:
            need(manifest["leaf"] == "task-result.json" and
                 all(type(manifest[k]) is str and re.fullmatch("[0-9a-f]{64}", manifest[k])
                     for k in ("source_provenance_sha256", "bundle_sha256")), "KEEP_SCOPE")
            path = root / "bundle-manifest.json"
            bundle = _check_tree(f, path, self.sid, stack=self.stack, directory=False)
            receipt = _json(read(f, bundle))
            package = receipt["package"]
            package_id = "distillflow-windows-ci-preflight-089"
            need(receipt["status"] == "FILES_INSTALLED_NOT_EXECUTED" and
                 package["id"] == package_id and
                 root.name == receipt["workspace_relative_path"] == package_id + "@" + package["version"] and
                 receipt["sha256"] == manifest["bundle_sha256"], "KEEP_BUNDLE")
            source = _check_tree(f, provenance, self.sid, stack=self.stack, directory=False)
            need(sha256(read(f, source)).hexdigest() == manifest["source_provenance_sha256"],
                 "KEEP_SOURCE")
            self.keep_files = (bundle, source)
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
        if self.keep:
            from ._ci090_keep_io import inventory
            self.inventory = inventory
            self.target_handles = []
            for path, entries, expected in zip((self.parent, self.child),
                                                ((self.child.name,), ()), self.expected, strict=True):
                proof, handle = self.stack.enter_context(helper._first_directory(
                    str(path), root, expected_entries=entries, inventory=inventory, return_handle=True,
                    add_file=path == self.child))
                need(secrets.compare_digest(proof, expected), "DESTINATION_IDENTITY")
                self.target_handles.append(handle)
        else:
            _private_check(helper, root, self.parent, self.child, self.expected, self.stack)

    def ready(self):
        need(not self.consumed, "REVOKED")
        self._live("empty")

    def _live(self, phase):
        need(self.issued <= time() < self.expires, "CI090_MANIFEST_EXPIRY")
        need(token(self.native) == self.sid, "TOKEN_CHANGED")
        need(identity(self.native, Path(ANCHOR), self.anchor, directory=True) == self.anchor_id,
             "ANCHOR_CHANGED")
        _security(self.native, self.anchor, self.sid, protected=True)
        _security(self.native, self.install, self.sid)
        _security(self.native, self.manifest, self.sid, protected=True)
        if self.keep:
            for h in self.keep_files:
                _security(self.native, h, self.sid)
            names = {"empty": (), "stage": ("_ci090-stage.tmp",), "result": ("task-result.json",)}
            for path, entries, expected, handle in zip(
                (self.parent, self.child), ((self.child.name,), names[phase]),
                self.expected, self.target_handles, strict=True
            ):
                with self.helper._first_directory(str(path), self.root, expected_entries=entries,
                                                  inventory=self.inventory, held_handle=handle) as proof:
                    need(secrets.compare_digest(proof, expected), "DESTINATION_IDENTITY")
        else:
            with ExitStack() as recheck:
                _private_check(self.helper, self.root, self.parent, self.child, self.expected, recheck)
        # Only give this reason after checking all other live admission
        # predicates. The first call follows actual 078 evaluation.
        need(hasattr(self, "verdict"), "VERDICT_NOT_CURRENT")
        need(current_process(self.native) == self.process, "CI090_PROCESS_IDENTITY_MISMATCH")

    def bind_verdict(self, verdict, canonical):
        need(not self.consumed and not hasattr(self, "verdict") and type(verdict) is dict,
             "VERDICT_NOT_CURRENT")
        self.verdict, self.canonical = verdict, canonical
        self.verdict_pin = sha256(canonical(verdict)).digest()

    def consume(self, verdict):
        need(not self.keep, "KEEP_REQUIRES_CONFIRMATION")
        try:
            self.ready()
            need(verdict is self.verdict and secrets.compare_digest(
                sha256(self.canonical(verdict)).digest(), self.verdict_pin), "VERDICT_CHANGED")
        finally:
            self.consumed = True

    def publish(self, verdict, still_current):
        from ._ci090_keep_io import KeepHold, KeepUnknown, publish
        from .selected_integer_review import _MAX_RESULT, _validate_proposal_verdict

        try:
            need(self.keep and not self.consumed, "REVOKED")
        except Reject:
            return "HOLD", None
        self.consumed = True

        def current_raw():
            status = _validate_proposal_verdict(verdict, bound=True)
            need(status in ("CANDIDATE_MATCHED", "CANDIDATE_MISMATCH"), "VERDICT_STATUS")
            raw = self.canonical(verdict)
            need(verdict is self.verdict and len(raw) <= min(_MAX_RESULT, 65536)
                 and secrets.compare_digest(sha256(raw).digest(), self.verdict_pin), "VERDICT_CHANGED")
            return raw

        def guard(phase):
            try:
                need(still_current(), "SESSION_EXPIRED")
                current_raw()
                self._live(phase)
                need(still_current() and self.issued <= time() < self.expires, "SESSION_EXPIRED")
            except Exception as exc:
                raise KeepHold() from exc

        try:
            raw = current_raw()
        except (Reject, ValueError, TypeError, KeyError):
            return "HOLD", None
        try:
            digest = publish(self.native, self.target_handles[1], self.child, raw, guard)
            if not secrets.compare_digest(digest, sha256(raw).hexdigest()):
                return "UNKNOWN", None
            return "KEPT", digest
        except KeepHold:
            return "HOLD", None
        except KeepUnknown:
            return "UNKNOWN", None

    def close(self):
        self.consumed = True
        self.stack.close()
