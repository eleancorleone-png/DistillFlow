"""CI-only ordinary-token 089 installed paired witness and privileged provision description."""
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import sys
import time
from html.parser import HTMLParser
from http.client import HTTPConnection
from urllib.parse import urlencode, urlsplit

import ctypes as C
from ctypes import wintypes as W
from contextlib import contextmanager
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



HERE = Path(__file__).parent
VIEW = runpy.run_path(str(HERE / "check_personal_cloud_task_bound_integer_view_081.py"))
ANCHOR = Path(r"C:\ProgramData\DistillFlowCI089")
PLAN = ANCHOR / "admission.json"
MODE = VIEW["MODE"]
FLAG = "--ci089-admission"
PASS = "INSTALLED_CI_ADMISSION_PASS_089"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def directory_pin(path, sid):
    f = bind()
    p = C.c_void_p
    pp = C.POINTER(p)
    adv = C.WinDLL("advapi32", winmode=0x800)
    security = api(adv, "GetSecurityInfo", W.DWORD, W.HANDLE, W.DWORD, W.DWORD,
                   pp, pp, pp, pp, pp)
    own, acl, sd = p(), p(), p()
    with opened(f, path, access=0x20080, share=3) as h:
        identity(f, path, h, directory=True)
        info = Info()
        wincheck(f["GetFileInformationByHandle"](h, C.byref(info)))
        rc = security(h, 1, 5, C.byref(own), None, C.byref(acl), None, C.byref(sd))
        try:
            need(rc == 0 and own.value and acl.value and sd.value, "ACL")
            label = W.LPWSTR()
            wincheck(f["ConvertSidToStringSidW"](own, C.byref(label)))
            try:
                need(label.value == sid, "OWNER_SID")
            finally:
                f["LocalFree"](C.cast(label, W.HANDLE))
            size = C.c_ushort.from_address(acl.value + 2).value
            need(8 <= size <= 4096, "ACL_SIZE")
            acl_pin = digest(C.string_at(acl.value, size))
        finally:
            if sd.value:
                f["LocalFree"](sd)
    return digest(json.dumps([str(path), sid, info.volume, info.index_hi, info.index_lo,
                              info.created.dwHighDateTime, info.created.dwLowDateTime, acl_pin],
                             ensure_ascii=True).encode("ascii"))


def provision(launch, parent, child, sid, commit):
    inputs = ANCHOR / "roles"
    inputs.mkdir()
    task = inputs / "selected-task.txt"
    task.write_bytes(b"Goal: Compare OrchardMarker089 synthetic arithmetic.\n"
                     b"Requirement: Preserve both case orders.\n")
    fixture = VIEW["OLD"]["fixture"](inputs / "match", "match")
    # The issuer is deliberately privileged and must never call 078's ordinary-
    # token installed entry. Compute its exact request binding independently
    # from the pinned task W06 preparation and the issuer-created role bytes.
    _, _, role_pins, role_args, *_ = fixture
    task_args = VIEW["task_args"](task)
    old, bound = VIEW["OLD"], VIEW["BOUND"]
    prep = old["document"](old["invoke"](launch, inputs, "task-intent-prepare", "--file", str(task),
                                         "--sha256", task_args[-1]), 0, "ISSUER_W06_PREPARE")
    need(prep["status"] == "UNSENT", "ISSUER_W06_STATUS")
    binding = dict(domain=bound["DOM"], task_source_sha256=task_args[-1],
                   task_request_sha256=prep["instruction_request"]["sha256"],
                   verification_roles=list(map(list, zip(bound["ROLES"], role_pins, strict=True))))
    opts = [*task_args, "--expected-binding-sha256", digest(VIEW["wire"](binding)), *role_args]
    doc = dict(schema="DF.CI.089.ADMISSION/1", sid=sid, candidate_commit=commit,
               expires_unix=int(time.time()) + 600, args=opts,
               parent=str(parent), child=str(child),
               parent_identity=directory_pin(parent, sid), child_identity=directory_pin(child, sid))
    with PLAN.open("x", encoding="utf-8") as stream:
        json.dump(doc, stream, ensure_ascii=True, separators=(",", ":"))


class Forms(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.current = None
        self.forms = {}
        self.feed(text)
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form":
            self.current = self.forms.setdefault(attrs.get("action"), {})
        if tag == "input" and self.current is not None and attrs.get("name"):
            self.current[attrs["name"]] = attrs.get("value", "")
    def handle_endtag(self, tag):
        if tag == "form":
            self.current = None


class Session:
    def __init__(self, url):
        self.url = url
        self.port = urlsplit(url).port
        self.cookie = ""
    def request(self, path, data=None):
        h = HTTPConnection("127.0.0.1", self.port, timeout=10)
        headers = {"Cookie": self.cookie} if self.cookie else {}
        if data is not None:
            headers.update(Origin=self.url[:-1], **{"Content-Type":"application/x-www-form-urlencoded"})
        try:
            h.request("GET" if data is None else "POST", path,
                      None if data is None else urlencode(data), headers)
            res = h.getresponse()
            cookie = res.getheader("Set-Cookie")
            if cookie:
                self.cookie = cookie.split(";", 1)[0]
            raw = res.read(32769)
            need(0 < len(raw) <= 32768, "HTTP_BOUNDS")
            return res.status, raw.decode("utf-8")
        finally:
            h.close()
    def pair(self, code):
        status, before = self.request("/")
        need(status == 200 and "/admit-089" not in before and "WOULD_KEEP" not in before,
             "UNPAIRED_KEEP")
        status, paired = self.request("/pair", {"code":code})
        need(status == 200 and "integer-review-status" in paired, "ACTUAL_081_PAIR")
        return paired


def same_files(root):
    return {str(p.relative_to(root)): None if p.is_dir() else digest(p.read_bytes())
            for p in root.rglob("*")}


def witness(normal, pilot, protected_python, scratch, sid):
    f = bind()
    need(token(f)["sid"] == sid, "ORDINARY_SID")
    doc = json.loads(PLAN.read_bytes())
    need(doc["sid"] == sid, "PLAN_SID")
    parent, child = Path(doc["parent"]), Path(doc["child"])
    opts = doc["args"]
    pivot = pilot / "preview" / "launch.py"
    normal_launch = normal / "preview" / "launch.py"
    cwd = scratch / "ci089-caller"
    cwd.mkdir()
    old = VIEW["OLD"]
    verdict = old["document"](old["invoke"](normal_launch, cwd, "integer-data-review", "--bound-evaluate", *opts),
                              0, "NORMAL_078_RECOMPUTE")
    expected_strings = [verdict["status"], verdict["binding_sha256"],
        verdict["binding"]["task_source_sha256"], verdict["binding"]["task_request_sha256"],
        *(p for _, p in verdict["binding"]["verification_roles"])]
    def assert_078_page(body):
        need(all(value in body for value in expected_strings), "PAIRED_078_BINDING")
        for number, case in enumerate(verdict["cases"], 1):
            row = re.search(fr'<tr id="integer-review-case-{number}">(.*?)</tr>', body, re.S)
            need(row is not None and str(case["expected"]) in row.group(1), "PAIRED_078_CASE")
    baseline = same_files(ANCHOR)
    need(set(parent.iterdir()) == {child} and not list(child.iterdir()), "DEST_NOT_EMPTY")
    for path in (ANCHOR, PLAN, pilot, pivot, protected_python):
        for access in (0x10000, 0x40000, 0x80000, 2):
            try:
                with opened(f, path, access=access, share=7):
                    raise Reject("PROTECTED_PATH_MUTATION_GRANTED")
            except OSError as exc:
                need(exc.winerror == 5, "MUTATION_NOT_ACCESS_DENIED")

    ordinary_python = sys.executable
    # The reused launcher harness uses sys.executable; the trusted instance must
    # actually launch with the sealed runtime, not simply claim a trusted path.
    from contextlib import contextmanager
    @contextmanager
    def live(launch, args, exe):
        previous = sys.executable
        sys.executable = str(exe)
        try:
            with VIEW["live"](launch, cwd, args) as value:
                yield value
        finally:
            sys.executable = previous

    normal = VIEW["clean_launch"](normal_launch, cwd, [*opts, FLAG])
    need(VIEW["refusal"](normal), "DEFAULT_FLAG_NOT_CLOSED")
    with live(normal_launch, opts, ordinary_python) as (child_proc, url, code):
        session = Session(url)
        normal_pair = session.pair(code)
        assert_078_page(normal_pair)
        need(set(Forms(normal_pair).forms) == {"/stop"}, "NORMAL_081_CONTRAST")
        session.request("/stop", Forms(normal_pair).forms["/stop"])
        VIEW["UI"]["closed"](child_proc, url, 0)

    # A normal user may copy the same launch bytes; this does not confer origin.
    copied = scratch / "ci089-user-home-copy"
    shutil.copytree(pilot, copied)
    sys.executable = str(protected_python)
    try:
        copied_run = VIEW["clean_launch"](copied / "preview" / "launch.py", cwd, [*opts, FLAG])
        need(VIEW["refusal"](copied_run), "SELF_COPY_AUTHORIZED")
        forged = copied / "admission.json"
        forged.write_bytes(PLAN.read_bytes())
        spoof = VIEW["clean_launch"](copied / "preview" / "launch.py", cwd, [*opts, FLAG])
        need(VIEW["refusal"](spoof), "SELF_PROVISION_AUTHORIZED")
        wrong = dict(zip(opts[::2], opts[1::2]))
        wrong["--expected-binding-sha256"] = "0" * 64
        bad_args = [item for pair in wrong.items() for item in pair]
        denied = VIEW["clean_launch"](pivot, cwd, [*bad_args, FLAG])
        need(VIEW["refusal"](denied), "WRONG_BINDING_ACCEPTED")
        moved = child.with_name("drift-089")
        child.rename(moved)
        try:
            child.mkdir()
            denied = VIEW["clean_launch"](pivot, cwd, [*opts, FLAG])
            need(VIEW["refusal"](denied), "TARGET_DRIFT_ACCEPTED")
        finally:
            child.rmdir()
            moved.rename(child)
    finally:
        sys.executable = ordinary_python

    with live(pivot, [*opts, FLAG], protected_python) as (child_proc, url, code):
        session = Session(url)
        paired = session.pair(code)
        assert_078_page(paired)
        forms = Forms(paired).forms
        need(set(forms) == {"/stop", "/admit-089"} and forms["/admit-089"].get("nonce"), "KEEP_EXPOSED")
        need("WOULD_KEEP" not in paired, "PAIRING_IS_NOT_KEEP")
        stopped, body = session.request("/stop", forms["/stop"])
        need(stopped == 200 and "WOULD_KEEP" not in body, "STOP_NOT_REVOKED")
        VIEW["UI"]["closed"](child_proc, url, 0)
    with live(pivot, [*opts, FLAG], protected_python) as (child_proc, url, code):
        session = Session(url)
        form = Forms(session.pair(code)).forms["/admit-089"]
        view = session.request("/admit-089", {"nonce": "0" * len(form["nonce"])})
        need(view[0] == 403 and "WOULD_KEEP" not in view[1], "WRONG_KEEP_NONCE")
        try:
            replay = session.request("/admit-089", form)
        except OSError:
            pass
        else:
            need(replay[0] == 403 and "WOULD_KEEP" not in replay[1], "WRONG_NONCE_NOT_REVOKED")
    with live(pivot, [*opts, FLAG], protected_python) as (child_proc, url, code):
        session = Session(url)
        form = Forms(session.pair(code)).forms["/admit-089"]
        need(child_proc.wait(timeout=75) == 2, "EXPIRED_SESSION_EXIT")
        try:
            session.request("/admit-089", form)
        except OSError:
            pass
        else:
            raise Reject("EXPIRED_KEEP_OPEN")
    with live(pivot, [*opts, FLAG], protected_python) as (child_proc, url, code):
        session = Session(url)
        form = Forms(session.pair(code)).forms["/admit-089"]
        status, body = session.request("/admit-089", form)
        need(status == 200 and re.search(r'id=["\']ci089-admission["\']>WOULD_KEEP<', body),
             "NO_EXPLICIT_WOULD_KEEP")
        VIEW["UI"]["closed"](child_proc, url, 0)
        try:
            session.request("/admit-089", form)
        except OSError:
            pass
        else:
            raise Reject("REPLAY_LISTENER_OPEN")

    need(same_files(ANCHOR) == baseline and set(parent.iterdir()) == {child}
         and not list(child.iterdir()) and not list(cwd.iterdir()), "NONZERO_RETAIN_EFFECT")
    need(directory_pin(parent, sid) == doc["parent_identity"] and
         directory_pin(child, sid) == doc["child_identity"], "DEST_CHANGED")
    print(json.dumps(dict(status=PASS, actual_standard_sid=True, privileged_anchor_immutable=True,
                          default_closed=True, normal_081_stop_only=True, typed_078_binding=True,
                          self_copy_denied=True,
                          self_provision_denied=True, wrong_binding_denied=True, target_drift_denied=True,
                          stop_closed=True, wrong_nonce_revoked=True, expired_session_closed=True,
                          explicit_keep="WOULD_KEEP", same_session_replay_closed=True,
                          no_result_no_stage=True, formal_acceptance=False), sort_keys=True))


if __name__ == "__main__":
    if sys.argv[1] == "object-id":
        path = Path(sys.argv[2])
        f = bind()
        with opened(f, path, access=0x20080, share=3) as h:
            print("%d:%d" % tuple(identity(f, path, h, directory=True)))
    elif sys.argv[1] == "provision":
        provision(*(Path(p) for p in sys.argv[2:5]), *sys.argv[5:7])
    elif sys.argv[1] == "witness":
        witness(*(Path(p) for p in sys.argv[2:6]), sys.argv[6])
    else:
        raise SystemExit(2)
