"""Opt-in short-lived Windows panes for fixed trials and paired local review.

Trial authorities are synthetic, not OS authorization. Selected-task review
uses only explicitly pinned files and does not create a project or trial state.
No model dispatch or persistent service.
"""
from base64 import b64decode
from contextlib import closing
from html import escape
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import sys
from threading import RLock
from time import monotonic

from ._ollama import _unique, _invalid
from .control import FixturePolicy, Operation
from .file_personal import _engine
from .lifecycle import Lifecycle
from .state import FixtureAuthority, Session, State, digest
from .workspace import read_workspace_summary


PROJECT = "fixture-prepared-intent-022"
SOURCE = b"def bump(n):\n    return n - 1\n"
SOURCE_PIN = "1eaf1cc21713ab5447e61ce5337517a900e1c12b96855a5e3281fb6d710d488f"
TASK = "Keep the public sample output unchanged."
# Exact 023 public request, never a replacement for either fresh prepare pin.
REQUEST_PIN = "26a3b84d9935287cfc922578b254b1b68e818b068f74d12f21ebce9c0806102a"
LIFETIME = 180
_MAX_RESPONSE = 32768


class _Deny(Exception):
    """Invalid HTTP input offers no action; no raw diagnostics are forwarded."""


def _need(ok):
    if not ok:
        raise _Deny()


def _pin(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _decode(raw):
    value = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique, parse_constant=_invalid)
    _need(type(value) is dict)
    return value


_PRIVATE_HOME_DACL = "D:P(A;OICI;FA;;;OW)(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)"


def _private_home(root, *, selected=None):
    """Create once with a protected DACL, including on Python before 3.13."""
    import ctypes as c
    from ctypes import wintypes as w

    class Security(c.Structure):
        _fields_ = [("length", w.DWORD), ("descriptor", w.LPVOID), ("inherit", w.BOOL)]

    kernel, adv = c.WinDLL("kernel32"), c.WinDLL("advapi32")
    create = kernel.CreateDirectoryW
    create.argtypes, create.restype = [w.LPCWSTR, c.POINTER(Security)], w.BOOL
    convert = adv.ConvertStringSecurityDescriptorToSecurityDescriptorW
    convert.argtypes = [w.LPCWSTR, w.DWORD, c.POINTER(w.LPVOID), w.LPVOID]
    convert.restype = w.BOOL
    free = kernel.LocalFree
    free.argtypes, free.restype = [w.LPVOID], w.LPVOID

    parent = Path.cwd() if selected is None else selected.parent
    _need(not parent.is_relative_to(root) and parent != parent.parent)
    home = _engine().local_path(parent / ("df24-" + secrets.token_hex(8)) if selected is None else selected)
    _need(selected is None or str(home) == str(selected))
    _engine().require_long_path(parent)
    _need(parent.resolve(strict=True) == parent)
    for ancestor in (parent, *parent.parents):
        try:
            (ancestor / ".git").lstat()
        except FileNotFoundError:
            continue
        raise _Deny()
    sd = w.LPVOID()
    _need(convert(_PRIVATE_HOME_DACL, 1, c.byref(sd), None))
    try:
        attrs = Security(c.sizeof(Security), sd, False)
        _need(create(str(home), c.byref(attrs)))
    finally:
        free(sd)
    _engine().require_long_path(home)
    return home


def _first_keep_guard(root, home, selected):
    """Recheck original parent authorization and the unchanged child protection."""
    import ctypes as c
    from ctypes import wintypes as w

    raw, pin = selected
    parent = Path(raw)
    _need(home.parent == parent and re.fullmatch(r"df24-[0-9a-f]{16}", home.name))
    # The exact first-task bootstrap has already verified and loaded this
    # launcher and holds the original parent handle until this session exits.
    helper = getattr(sys.modules["__main__"], "helper", None)
    _need(getattr(helper, "__name__", None) == "_df_first_task_verified"
          and Path(helper.__file__) == root / "preview" / "launch.py"
          and helper.__spec__.origin == str(root / "preview" / "launch.py"))
    own_check = helper._first_directory
    _need(own_check.__globals__ is vars(helper))
    boot_stat = home.lstat()
    _need(boot_stat.st_ino and not boot_stat.st_file_attributes & 0x400)
    adv = c.WinDLL("advapi32", winmode=0x800)
    kernel = c.WinDLL("kernel32", winmode=0x800)
    ptr = w.LPVOID
    dp = c.POINTER(w.DWORD)
    pp = c.POINTER(ptr)
    def api(dll, name, args, ret):
        fn = getattr(dll, name)
        fn.argtypes, fn.restype = args, ret
        return fn

    get = api(adv, "GetFileSecurityW", [w.LPCWSTR, w.DWORD, ptr, w.DWORD, dp], w.BOOL)
    control = api(adv, "GetSecurityDescriptorControl",
                  [ptr, c.POINTER(w.WORD), dp], w.BOOL)
    get_acl = api(adv, "GetSecurityDescriptorDacl",
                  [ptr, c.POINTER(w.BOOL), pp, c.POINTER(w.BOOL)], w.BOOL)
    get_owner = api(adv, "GetSecurityDescriptorOwner",
                    [ptr, pp, c.POINTER(w.BOOL)], w.BOOL)
    valid_acl = api(adv, "IsValidAcl", [ptr], w.BOOL)
    valid_sid = api(adv, "IsValidSid", [ptr], w.BOOL)
    equal_sid = api(adv, "EqualSid", [ptr, ptr], w.BOOL)
    convert = api(adv, "ConvertStringSecurityDescriptorToSecurityDescriptorW",
                  [w.LPCWSTR, w.DWORD, pp, dp], w.BOOL)
    free = api(kernel, "LocalFree", [ptr], ptr)

    def descriptor(path):
        # OWNER + DACL, bounded self-relative descriptor.
        buf = c.create_string_buffer(8192)
        size = w.DWORD()
        _need(get(str(path), 5, buf, len(buf), c.byref(size)) and 0 < size.value <= len(buf))
        return buf

    def owner(sd):
        sid, defaulted = ptr(), w.BOOL()
        _need(get_owner(sd, c.byref(sid), c.byref(defaulted)) and sid.value and valid_sid(sid))
        return sid

    def protected_acl(sd):
        flags, revision = w.WORD(), w.DWORD()
        _need(control(sd, c.byref(flags), c.byref(revision)) and flags.value & 0x1000)
        acl, present, defaulted = ptr(), w.BOOL(), w.BOOL()
        _need(get_acl(sd, c.byref(present), c.byref(acl), c.byref(defaulted))
              and present.value and acl.value and valid_acl(acl))
        size = w.WORD.from_address(acl.value + 2).value
        _need(8 <= size <= 4096)
        return c.string_at(acl.value, size)

    expected_sd = ptr()
    _need(convert(_PRIVATE_HOME_DACL, 1, c.byref(expected_sd), None))
    try:
        expected_acl = protected_acl(expected_sd)
    finally:
        free(expected_sd)

    def recheck():
        _need(str(Path.cwd()) == raw and _engine().local_path(home) == home)
        with own_check(raw, root, expected_entries=(home.name,)) as live:
            _need(secrets.compare_digest(live, pin))
            before = home.lstat()
            _need(not before.st_file_attributes & 0x400 and os.path.samestat(before, boot_stat))
            parent_sd, child_sd = descriptor(parent), descriptor(home)
            after = home.lstat()
            _need(not after.st_file_attributes & 0x400
                  and equal_sid(owner(parent_sd), owner(child_sd))
                  and protected_acl(child_sd) == expected_acl
                  and os.path.samestat(after, boot_stat))
    return recheck


def _runner(root, deadline, *, half=False, keep_result=False, shadow=False, pinned_data=False,
            first_task=None, _pilot=False):
    # Use this install's existing verified launcher bootstrap directly. This
    # keeps one killable child per action; no intermediate launcher to orphan it.
    # This process was started with -c by the verified launcher. Reuse
    # that literal, not another import from the writable preview folder.
    args = sys.orig_argv
    _need(type(keep_result) is bool and (not keep_result or half is True))
    _need(type(shadow) is bool and type(pinned_data) is bool
          and (not (pinned_data or shadow) or half is True)
          and sum((pinned_data, shadow, keep_result)) <= 1)
    suffix = [str(root), "workspace"] + (["--half"] if half else [])
    if pinned_data:
        suffix.append("--pinned-data")
    if shadow:
        suffix.append("--shadow")
    if keep_result:
        suffix.append("--keep-result")
    _need(type(_pilot) is bool and (not _pilot or (half and pinned_data and first_task is None)))
    if _pilot:
        suffix = [str(root), "workspace", "--integer-pilot-074"]
    if first_task is not None:
        _need(type(first_task) is tuple and len(first_task) == 2 and half and pinned_data
              and not (keep_result or shadow) and str(Path.cwd()) == first_task[0]
              and _pin(first_task[1]))
        suffix = [str(root), "first-task", *first_task]
    _need(args[1:5] == ["-I", "-B", "-S", "-c"] and args[6:] == suffix)
    bootstrap = args[5]
    env = {k: v for k, v in os.environ.items() if k.upper() in {
        "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA"}}

    def run(verb, *args):
        _need(verb in ("prepare", "preview") or
              (half and verb in ("fixture-plan", "fixture-execute", "fixture-status")))
        if _pilot and verb in ("fixture-plan", "fixture-execute", "fixture-status"):
            args = ("--workspace-integer-pilot-074", *args)
        elif pinned_data and verb in ("fixture-plan", "fixture-execute"):
            args = ("--workspace-pinned-data", *args)
        elif verb == "fixture-execute":
            args = ("--workspace-fresh-only", *args)
        budget = min(10 if verb == "fixture-status" else 20, deadline - monotonic())
        _need(budget > 0)
        # Both pinned CLIs produce only a single bounded receipt on success.
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-S", "-c", bootstrap,
             str(root), verb, *map(str, args)], cwd=root, env=env,
            stdin=subprocess.DEVNULL, capture_output=True, timeout=budget, check=False)
        _need(result.returncode == 0 and not result.stderr and len(result.stdout) <= (16384 if half else 4096)
              and len(result.stdout.splitlines()) == 1)
        return _decode(result.stdout)
    return run


def _checked_request(path, receipt, manifest):
    _need(set(receipt) == {"status", "request_sha256", "artifact_sha256"}
          and receipt["status"] == "PREVIEW" and receipt["request_sha256"] == REQUEST_PIN
          and _pin(receipt["artifact_sha256"]))
    engine = _engine()
    _need(engine.local_path(path) == path)
    engine.require_long_path(path)
    with engine.held(path) as (_, info):
        _need(0 < info[1] <= 16384)
        with path.open("rb") as stream:
            data = stream.read(16385)
        _need(len(data) == info[1] and digest(data) == receipt["artifact_sha256"])
    doc = _decode(data)
    _need(set(doc) == {"manifest_sha256", "target", "symbol", "source_sha256", "context",
                       "selection", "reason", "request_sha256", "settings_sha256",
                       "status", "request_utf8"})
    _need(doc["status"] == "PREVIEW" and doc["manifest_sha256"] == manifest
          and doc["target"] == "main.py" and doc["symbol"] == "bump"
          and doc["source_sha256"] == SOURCE_PIN and doc["context"] == "advised"
          and doc["selection"] == [["main.py", 0, 30]]
          and all(type(n) is int for n in doc["selection"][0][1:])
          and doc["request_sha256"] == REQUEST_PIN and _pin(doc["settings_sha256"]))
    request = doc["request_utf8"]
    _need(type(request) is str and digest(request.encode()) == REQUEST_PIN)
    prompt = _decode(request.encode())["messages"][0]["content"]
    _need(prompt.startswith("--- main.py (current, byte 0) ---\n" + SOURCE.decode()
                            + "\n--- Task ---\n" + TASK + "\n"))
    return request


def _page(content):
    return """<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DistillFlow · 本地预览</title><style>
body{margin:0;background:#f2f5f3;color:#132f2a;font:17px/1.55 system-ui,sans-serif}
main{max-width:48rem;margin:5vh auto;padding:clamp(1rem,4vw,3rem);background:white;
border-top:5px solid #146453;border-radius:14px;overflow-wrap:anywhere}
small{color:#41625a;letter-spacing:.06em}h1{font-size:1.55rem}
pre,aside{margin:1em 0;padding:1rem;background:#eff6f3;border-radius:9px}
pre{font-size:14px;white-space:pre-wrap;word-break:break-all}
form{display:inline-block;margin:.5rem .6rem .5rem 0}
button,input{padding:.6rem 1rem;font:inherit;border:1px solid #146453;border-radius:7px}
input{max-width:14em;display:block;margin:.6rem 0}
button{cursor:pointer;color:white;background:#146453}#stop{color:#146453;background:white}
</style></head><body><main><small>DistillFlow　/　离线工作台</small>""" + content + "</main></body></html>"


def _pair_page(*, selected_task=False):
    disclosure = ('<p id="selected-task-disclosure">配对后会显示你选中的本地任务和参考资料。'
                  '配对只控制显示，不核验操作者或浏览器身份。输入启动窗口中的一次性配对码。</p>'
                  if selected_task else '<p>仅限本机公开样例。输入启动窗口中的一次性配对码。</p>')
    return _page('<h1>连接本次工作台</h1>' + disclosure +
                 '<form method="post" action="/pair" autocomplete="off">'
                 '<label for="code">配对码</label><input id="code" name="code" type="password" '
                 'required maxlength="16" pattern="[a-f0-9]{16}" autocomplete="one-time-code">'
                 '<button id="pair" type="submit">配对</button></form>')


class _Panel:
    project, source_pin = PROJECT, SOURCE_PIN
    half = False

    def __init__(self, home, run):
        self.home, self.run = home, run
        self.phase, self.code = "pair", secrets.token_hex(8)
        self.nonce = self.pins = None
        self.until = monotonic() + 90
        self.authority = FixtureAuthority()
        self.session = Session("operator", self.project)
        self.authority.set_grant(self.session, read=True, write=True)
        self.epoch = self.authority.acl_revision
        self.state = State(home / "session.sqlite3", self.authority, create=True)
        self.state.create_project(self.session)
        self.policy = FixturePolicy(self.authority)
        self.life = Lifecycle(self.state)
        self.task = "preview-" + secrets.token_hex(16)
        self.life.configure(self.session, global_limit=0, account_limits={"fixture": 0},
                            project_limits={self.project: 0}, task_limit=0, attempt_limit=0,
                            verification_reserve=0, max_active=1, max_attempts=1,
                            max_seconds=LIFETIME)
        self.policy.set_task(self.session, self.task, 1)
        self.life.task(self.session, self.task, 1, LIFETIME)
        self.spec = self.home / "work" / "edit-spec.json"
        self.out = self.home / "evidence" / "preview.json"

    def _gate(self, event, *, writing=False):
        # Called under this State and policy's common lock. Check read even on
        # actions; W03 write is required additionally for local creation.
        s = self.session
        _need(self.policy.authority is self.authority is self.life.a is self.state.authority
              and self.life.state is self.state and s == Session("operator", self.project))
        for action in (("read", "write") if writing else ("read",)):
            op = Operation(s, self.task, 1, action, "workspace/" + event, 1,
                           "synthetic_local_only", expected_digest=self.source_pin)
            self.policy._current(op)
        _need(self.authority.acl_revision == self.epoch
              and read_workspace_summary(self.state, s) == {"schema_version": "1", "revision": 0})
        self.state._assert_writer()
        t = self.life._task(self.life._load(), s, self.task)
        _need(t["task"] == self.task and t["project"] == self.project
              and t["principal"] == s.principal_id and type(t["revision"]) is int
              and t["revision"] == 1 and t["stopped"] is False
              and type(t["deadline"]) is float and math.isfinite(t["deadline"])
              and monotonic() < min(t["deadline"], self.until))
        self.authority._record(s, "workspace", "admitted", event=event,
                               task_revision=1, operation_digest=op.binding())
        return t["deadline"]

    def stop(self):
        self.nonce = self.pins = self.code = None
        self.phase = "closed"
        if not self.state._closed:
            try:
                self.policy.stop(self.session, self.task)
                self.life.cancel(self.session, self.task)
            finally:
                self.state.close()

    def _prepare(self):
        source = self.home / "source" / "main.py"
        _need(digest(SOURCE) == SOURCE_PIN and len(SOURCE) == 30)
        source.parent.mkdir(mode=0o700)
        with source.open("xb") as f:
            _need(f.write(SOURCE) == 30)
        self._gate("prepare", writing=True)
        r = self.run("prepare", "--source", source, "--sha256", SOURCE_PIN,
                     "--length", "30", "--project", PROJECT, "--symbol", "bump",
                     "--task", TASK, "--work", self.spec.parent,
                     "--approve-local-snapshot", "--retain-edit-intent-pin")
        _need(set(r) == {"status", "spec", "authorized_dispatch", "manifest_sha256",
                         "edit_intent_sha256"} and r["status"] == "PREPARED"
              and r["authorized_dispatch"] is False and r["spec"] == str(self.spec)
              and _pin(r["manifest_sha256"]) and _pin(r["edit_intent_sha256"]))
        self.pins = (r["manifest_sha256"], r["edit_intent_sha256"])

    def _preview(self):
        _need(type(self.pins) is tuple and len(self.pins) == 2 and all(map(_pin, self.pins)))
        manifest, intent = self.pins
        self.out.parent.mkdir(mode=0o700)
        self._gate("preview", writing=True)
        r = self.run("preview", "--spec", self.spec, "--manifest-sha256", manifest,
                     "--expected-edit-intent-sha256", intent, "--out", self.out)
        self._gate("artifact")
        return _checked_request(self.out, r, manifest)

    def _form(self, name, label):
        return (f'<form method="post" action="/{name}" autocomplete="off">'
                f'<input type="hidden" name="nonce" value="{self.nonce}">'
                f'<button id="{name}" type="submit">{label}</button></form>')

    def _render(self, request=None):
        self._gate("render")
        if self.phase == "pair":
            return _pair_page()
        self.nonce = secrets.token_hex(24)
        self.until = monotonic() + 60
        details = (f'<aside>项目　{PROJECT}<br>文件　main.py　·　30 B　·　函数 bump'
                   f'<br>源 SHA-256　<code>{SOURCE_PIN}</code>'
                   f'<br>任务 A 原文　<span lang="en">{escape(TASK)}</span></aside>')
        if self.phase == "approve":
            body = ('<h1>1 / 2　核对公开样例</h1>' + details +
                    '<p>尚未创建快照。批准后仅在本地新建此样例和快照，不发送、不应用修改。</p>'
                    + self._form("approve", "批准本地快照"))
        elif self.phase == "preview":
            body = ('<h1>2 / 2　快照已准备</h1>' + details +
                    '<p>已保留目录和任务摘要。下一步只在本地核对并生成请求，不发送。</p>'
                    + self._form("preview", "核对并预览"))
        else:
            _need(self.phase == "done" and request)
            body = ('<h1>本次请求 · 未发送</h1>' + details +
                    '<p>以下是本次预览文件中的实际请求正文。未调用模型，未应用修改。</p>'
                    f'<pre id="request">{escape(request)}</pre>')
        return _page(body + self._form("stop", "停止") +
                     '<p><small>请在 60 秒内操作。停止后保留本地证据。关闭网页不会停止服务。</small></p>')

    def handle(self, method, path, body):
        # One synchronous session, no reusable URLs, no cross-port cookies.
        with self.authority._lock:
            if method == "GET":
                _need(self.phase == "pair" and path == "/" and not body)
                return self._render()
            _need(method == "POST")
            if self.phase == "pair":
                _need(path == "/pair" and self.code and secrets.compare_digest(
                    body, b"code=" + self.code.encode("ascii")))
                self.code = None
            else:
                _need(path in ("/stop", "/" + self.phase) and self.nonce
                      and secrets.compare_digest(body, b"nonce=" + self.nonce.encode("ascii")))
                self.nonce = None
            try:
                self._gate(path[1:], writing=path in ("/approve", "/preview"))
                if path == "/stop":
                    self.stop()
                    return _page("<h1>已停止</h1>")
                # Consume the step before creating anything. A failed or
                # uncertain result cannot transition back to a usable page.
                step, self.phase = self.phase, "closed"
                request = None
                if step == "pair":
                    self.phase = "approve"
                elif step == "approve":
                    self._prepare()
                    self.phase = "preview"
                elif step == "preview":
                    request = self._preview()
                    self.phase = "done"
                else:
                    raise _Deny()
                return self._render(request)
            except Exception:
                self.phase = "closed"
                self.authority._record(self.session, "workspace", "hold")
                raise


_ROUTES = {
    b"GET / HTTP/1.1": ("GET", "/"),
    **{f"POST /{name} HTTP/1.1".encode(): ("POST", "/" + name)
       for name in ("pair", "approve", "preview", "stop")},
}


_HALF_ROUTES = {**_ROUTES, b"POST /apply HTTP/1.1": ("POST", "/apply"),
                b"POST /test HTTP/1.1": ("POST", "/test")}
_HALF_ROUTES.update({f"POST /shadow-{name} HTTP/1.1".encode(): ("POST", "/shadow-" + name)
                     for name in ("match", "other", "ignore")})


_PINNED_RETENTION_ROUTES = {**_HALF_ROUTES, b"POST /retain-result HTTP/1.1": ("POST", "/retain-result")}


_RESEARCH_ROUTES = {k: v for k, v in _ROUTES.items() if v[1] != "/preview"}
_RESEARCH_ROUTES.update({f"POST /{name} HTTP/1.1".encode(): ("POST", "/" + name)
                         for name in ("discover", "unmatched")})


_REVIEW_ROUTES = {k: v for k, v in _ROUTES.items() if v[1] in ("/", "/pair", "/stop")}
_CI090_ROUTES = {**_REVIEW_ROUTES, b"POST /keep-090 HTTP/1.1": ("POST", "/keep-090")}
_CI089_ROUTES = {**_REVIEW_ROUTES, b"POST /admit-089 HTTP/1.1": ("POST", "/admit-089")}


def _post_body_size(path):
    return {"/pair": 21, "/apply": 126, "/test": 126}.get(path, 54)


def _headers(raw, host, *, half=False, research=False, review=False,
             complete_known_short=False, pinned_retention=False, ci089=False, ci090=False):
    _need(sum((half, research, review)) <= 1 and (not pinned_retention or half)
          and (not (ci089 or ci090) or review) and not (ci089 and ci090))
    routes = (_CI090_ROUTES if ci090 else _CI089_ROUTES if ci089 else _PINNED_RETENTION_ROUTES if pinned_retention else _REVIEW_ROUTES if review
              else _RESEARCH_ROUTES if research else _HALF_ROUTES if half else _ROUTES)
    lines = raw.split(b"\r\n")
    _need(1 < len(lines) <= 48 and lines[0] in routes)
    method, path = routes[lines[0]]
    fields = {}
    for line in lines[1:]:
        key, sep, value = line.partition(b":")
        key = key.lower()
        _need(sep and re.fullmatch(rb"[a-z0-9-]{1,64}", key) and key not in fields
              and re.fullmatch(rb"[\x20-\x7e]{0,2048}", value))
        fields[key] = value.strip(b" ").decode("ascii")
    _need(fields.get(b"host") == host
          and not fields.keys() & {b"transfer-encoding", b"expect", b"upgrade", b"content-encoding"})
    if method == "GET":
        _need(b"content-length" not in fields and b"origin" not in fields)
        return method, path, 0
    size = _post_body_size(path)
    length = fields.get(b"content-length")
    _need(fields.get(b"origin") == "http://" + host
          and fields.get(b"content-type") == "application/x-www-form-urlencoded")
    # Complete only this known short apply form for a clean denial. Other
    # invalid headers and lengths still fail without consuming more bytes.
    if complete_known_short and path == "/apply" and length == "54":
        return method, path, 54
    _need(length == str(size))
    return method, path, size


def _receive(conn, host, deadline, *, half=False, research=False, review=False, pinned_retention=False,
             ci089=False, ci090=False):
    end = min(monotonic() + 3, deadline)

    def read(n):
        left = end - monotonic()
        _need(left > 0 and n > 0)
        conn.settimeout(left)
        block = conn.recv(n)
        _need(block)
        return block

    data = bytearray()
    while b"\r\n\r\n" not in data:
        data.extend(read(8192 - len(data)))
    raw, _, body = bytes(data).partition(b"\r\n\r\n")
    method, path, length = _headers(raw, host, half=half, research=research, review=review,
                                    complete_known_short=True, pinned_retention=pinned_retention, ci089=ci089, ci090=ci090)
    _need(len(body) <= length)
    while len(body) < length:
        body += read(length - len(body))
    _need(method != "POST" or length == _post_body_size(path))
    return method, path, body


def _respond(conn, status, page, deadline):
    data = page.encode("utf-8")
    left = deadline - monotonic()
    _need(left > 0 and len(data) <= _MAX_RESPONSE)
    headers = (f"HTTP/1.1 {status}\r\nContent-Length: {len(data)}\r\n"
               "Content-Type: text/html; charset=utf-8\r\nConnection: close\r\n"
               "Cache-Control: no-store, max-age=0\r\nPragma: no-cache\r\n"
               "Referrer-Policy: same-origin\r\nX-Content-Type-Options: nosniff\r\n"
               "X-Frame-Options: DENY\r\nCross-Origin-Resource-Policy: same-origin\r\n"
               "Cross-Origin-Opener-Policy: same-origin\r\n"
               "Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; "
               "form-action 'self'; frame-ancestors 'none'; base-uri 'none'\r\n\r\n")
    conn.settimeout(min(2, left))
    conn.sendall(headers.encode("ascii") + data)


def _serve(listener, panel, deadline):
    host = f"127.0.0.1:{listener.getsockname()[1]}"
    print("http://" + host + "/", flush=True)
    print("PAIR " + panel.code, flush=True)
    for _ in range(48):
        left = min(deadline, panel.until) - monotonic()
        if left <= 0:
            break
        listener.settimeout(left)
        try:
            conn, _ = listener.accept()
        except TimeoutError:
            break
        with conn:
            try:
                research = getattr(panel, "research", False)
                method, path, body = _receive(conn, host, min(deadline, panel.until),
                                              half=panel.half, research=research,
                                              review=getattr(panel, "review", False),
                                              pinned_retention=getattr(panel, "pinned_retention", False),
                                              ci089=getattr(panel, "ci089", False),
                                              ci090=getattr(panel, "ci090", False))
                if panel.half:
                    html = panel.handle(method, path, body, peer=conn)
                else:
                    html = panel.handle(method, path, body)
                budget = deadline
                if research and panel.phase != "closed":
                    budget = min(deadline, panel.present(html))
                status = "200 OK"
            except Exception:
                msg = ("HOLD / UNKNOWN · 保留现场，不重试、不恢复。启动后不能确认取消或回滚。"
                       if panel.half else "操作不可用。不要重放或覆盖已有工作。")
                html, status = _page(f"<h1>HOLD</h1><p>{msg}</p>"), "403 Forbidden"
            try:
                _respond(conn, status, html, budget if status == "200 OK" else deadline)
            except (OSError, _Deny):
                if status == "200 OK" and method == "POST":
                    if ((path == "/test" and getattr(panel, "keep_result", False))
                            or (path == "/retain-result" and getattr(panel, "pinned_retention", False))):
                        panel._lost_response()
                        print("WORKSPACE_HANDOFF_UNKNOWN", file=sys.stderr)
                    return 2
            if panel.phase == "closed":
                return 0 if status == "200 OK" else 2
    return 2


def _review_args(argv):
    return (len(argv) == 5 and argv[:2] == ["--review-result", "--file"]
            and type(argv[2]) is str and not argv[2].startswith("-")
            and argv[3] == "--sha256" and _pin(argv[4]))


def _review_body(record):
    from .task_result_handoff import _PINNED_SCHEMA

    data = record["result"]
    baseline, candidate = data["baseline"]["results"], data["candidate"]["results"]
    if data["schema"] == _PINNED_SCHEMA:
        # Each verified fixed report already carries the ordered case inputs.
        cases = baseline
        intro = '<p id="review-pinned-scope">固定合成 · 纯数据 · 仅供审阅</p>'
    else:
        cases = data["policy"]["cases"]
        intro = (f'<p id="review-task">{escape(data["task_utf8"])}</p>'
                 f'<pre id="review-diff">{escape(data["plan"]["diff"])}</pre>')
    rows = []
    for idx, (case, old, new) in enumerate(zip(cases, baseline, candidate)):
        fields = (case["args"][0], case["expected"], old["observed"],
                  "MATCH" if old["passed"] else "MISMATCH", new["observed"],
                  "MATCH" if new["passed"] else "MISMATCH")
        rows.append(f'<tr id="review-case-{idx}">' +
                    "".join(f"<td>{escape(str(value))}</td>" for value in fields) + "</tr>")
    return ('<h1 id="task-result-review">已留存任务结果 · 仅供审阅</h1>'
            + intro + '<table><thead><tr><th>输入</th><th>期望</th><th>原件</th><th>匹配</th>'
            '<th>候选</th><th>匹配</th></tr></thead><tbody>' + "".join(rows) + '</tbody></table>'
            f'<p>文件 SHA-256 <code id="review-sha256">{escape(record["sha256"])}</code>'
            ' <strong id="review-pin">MATCH</strong></p>'
            '<p id="review-origin">UNVERIFIED / 来源未认证</p>'
            '<p id="review-release">未发布</p>')


def _integer_review_body(record, *, bound=False):
    from .selected_integer_review import _validate_proposal_verdict

    try:
        status = _validate_proposal_verdict(record, bound=bound)
    except ValueError:
        raise _Deny() from None

    def show(value):
        return escape(str(value))

    def display(label, value):
        return f'<p>{label} <code id="integer-review-{value[0]}">{show(value[1])}</code></p>'

    sides = ("baseline", "candidate")
    cells = []
    for row in record["cases"]:
        index = row["number"]
        values = [index, row["expected"]]
        for side in sides:
            observed = row[side]
            values += [observed["actual"], "MATCH" if observed["status"] == "matched" else "MISMATCH"]
        cells.append(f'<tr id="integer-review-case-{index}">' +
                     "".join(f"<td>{show(value)}</td>" for value in values) + "</tr>")
    summary = []
    for side, title in zip(sides, ("原文", "候选")):
        info = record[side]
        totals = info["totals"]
        summary += [display(title + " SHA-256", (side + "-sha256", info["source_sha256"])),
                    display(title + " 计数", (side + "-totals",
                            f"MATCH {totals['matched']} / MISMATCH {totals['mismatch']}"))]
    proposal = record["proposal"]
    for side, title in zip(sides, ("原文字节区间", "候选字节区间")):
        lo, hi = proposal[side + "_range"]
        summary.append(display(title, (side + "-range", f"[{lo}, {hi})")))
    summary += [display("提案 SHA-256", ("proposal-sha256", proposal["source_sha256"])),
                display("用例策略 SHA-256", ("policy-sha256", record["policy_sha256"])),
                display("核验配置 SHA-256", ("profile-sha256", record["profile_sha256"]))]
    if bound:
        binding = record["binding"]
        summary += [
            display("完整任务绑定 SHA-256", ("binding-sha256", record["binding_sha256"])),
            display("任务原文 SHA-256", ("task-source-sha256", binding["task_source_sha256"])),
            display("任务请求 SHA-256", ("task-request-sha256", binding["task_request_sha256"])),
        ]
        summary += [display("绑定角色 " + role + " SHA-256", ("binding-" + role + "-sha256", value))
                    for role, value in binding["verification_roles"]]
        summary.append('<p>绑定不证明任务意图、覆盖率、来源或正式资格。</p>')
    title = "候选用例不匹配" if status == "CANDIDATE_MISMATCH" else "候选用例均吻合"
    return ('<h1 id="integer-proposal-review">整数提案 · 只读核验</h1>'
            f'<p id="integer-review-status">{show(status)}</p><p>{show(title)}</p>'
            '<p id="integer-review-scope">仅这些用例。仅供审阅，不应用改动、不执行源码、未授权。</p>'
            '<table><thead><tr><th>序号</th><th>预期</th><th>原文实际</th><th>原文结果</th>'
            '<th>候选实际</th><th>候选结果</th></tr></thead><tbody>' + "".join(cells) +
            '</tbody></table>' + "".join(summary))


def _paired_review_page(body, nonce, *, ci089=False, ci090=False):
    confirm = (('<p>仅预验，不保存也不暂存结果。</p>'
                '<form method="post" action="/admit-089">'
                f'<input type="hidden" name="nonce" value="{nonce}">'
                '<button id="ci089-confirm" type="submit">确认预验留存</button></form>') if ci089 else '')
    if ci090:
        confirm = ('<p>仅保存本次固定合成结果。</p><form method="post" action="/keep-090">'
                   f'<input type="hidden" name="nonce" value="{nonce}">'
                   '<button id="ci090-keep" type="submit">确认保存结果</button></form>')
    return _page(body + confirm + '<form method="post" action="/stop">'
                 f'<input type="hidden" name="nonce" value="{nonce}">'
                 '<button id="stop" type="submit">停止</button></form>')


def _result_review_panel(argv, installed_root, deadline):
    from .task_result_handoff import read_paired_result

    _need(_review_args(argv))
    body = _review_body(read_paired_result(argv[2], installed_root, expected_sha256=argv[4]))
    return _prepared_review_panel(body, deadline)


_TASK_BOUND_INTEGER_WORKSPACE = "--review-task-bound-integer-proposal"


def _integer_review_panel(argv, installed_root, deadline):
    from . import selected_integer_review as compare

    if argv[:1] == [_TASK_BOUND_INTEGER_WORKSPACE]:
        admission = None
        try:
            selected = argv[1:]
            if argv[-1:] in (["--ci090-admission"], ["--ci090-result-keep"]):
                from ._ci089_origin import Admission

                selected = argv[1:-1]
                helper = getattr(sys.modules["__main__"], "helper", None)
                admission = Admission(helper, installed_root, selected,
                                      keep=argv[-1:] == ["--ci090-result-keep"])
            record = compare._bound_review([compare._BOUND_EVALUATE, *selected], installed_root)
            _need(record["status"] in ("CANDIDATE_MATCHED", "CANDIDATE_MISMATCH"))
            _need(len(compare.canonical(record)) + 1 <= compare._MAX_RESULT)
            if admission is not None:
                admission.bind_verdict(record, lambda value: compare.canonical(value) + b"\n")
                admission.ready()
            return _prepared_review_panel(_integer_review_body(record, bound=True), deadline,
                                          admission=admission, verified=record if admission else None)
        except BaseException:
            if admission is not None:
                admission.close()
            if argv[-1:] in (["--ci090-admission"], ["--ci090-result-keep"]):
                # Only these exact bounded diagnostic reason codes may escape.
                exc = sys.exception()
                if type(exc).__module__ == "distillflow._ci089_origin" and str(exc) in {
                    "CI090_MANIFEST_SID", "CI090_MANIFEST_EXPIRY", "CI090_PROCESS_IDENTITY_MISMATCH",
                }:
                    print(str(exc), file=sys.stderr)
            raise

    _arguments, review = compare._arguments, compare.review
    _need(argv[:1] == ["--review-integer-proposal"])
    arguments = _arguments(argv[1:])
    _need("--proposal" in arguments and "--candidate" not in arguments)
    return _prepared_review_panel(_integer_review_body(review(arguments, installed_root)), deadline)


def _selected_task_panel(argv, installed_root, deadline):
    from .intent import _LABELS
    from .selected_task_intent import _prepare_with_reference

    _need(len(argv) == 9 and argv[:1] == ["--preview-task"]
          and argv[1::2] == ["--file", "--sha256", "--reference-file", "--reference-sha256"])
    packet = _prepare_with_reference(argv[2], argv[4], argv[6], argv[8], installed_root)
    if packet["status"] == "CLARIFY":
        return None
    _need(packet["status"] == "UNSENT")
    request = packet["instruction_request"]
    records = json.loads(b64decode(request["original_b64"], validate=True))["records"]
    if packet["representation"] == "verbatim":
        instruction = records[0]["text"]
    else:
        labels = {role: label.decode("ascii") for label, role in _LABELS.items()}
        instruction = "\n".join(f'{labels[record["role"]]}: {record["text"]}' for record in records)
    reference = packet["reference_only"]
    reference_text = b64decode(reference["original_b64"], validate=True).decode("utf-8")
    # A static child span preserves leading newlines under HTML's <pre> rule.
    # The digests describe original bytes, not this human-readable projection.
    body = (
        '<h1 id="selected-task-preview">本地任务 · 只读预览</h1>'
        '<section aria-labelledby="task-instruction-title"><h2 id="task-instruction-title">离线指令</h2>'
        '<p><strong id="task-instruction-status">UNSENT</strong> · 未发送</p>'
        f'<pre id="task-instruction"><span>{escape(instruction)}</span></pre>'
        f'<p>W06 原生请求 SHA-256 <code id="task-instruction-sha256">{escape(request["sha256"])}</code></p>'
        f'<p>任务原文 SHA-256 <code id="task-source-sha256">{escape(request["source_sha256"])}</code></p></section>'
        '<section aria-labelledby="task-reference-title"><h2 id="task-reference-title">独立参考资料</h2>'
        '<p><strong id="task-reference-status">UNVERIFIED</strong> · 未核实，不属于指令</p>'
        f'<pre id="task-reference"><span>{escape(reference_text)}</span></pre>'
        f'<p>参考原文 SHA-256 <code id="task-reference-sha256">{escape(reference["sha256"])}</code></p></section>'
    )
    return _prepared_review_panel(body, deadline, selected_task=True)


def _prepared_review_panel(body, deadline, *, selected_task=False, admission=None, verified=None):
    # Check precisely the page which will be sent, with a nonce of the same
    # length as the real 24-byte hex nonce, before even making a socket.
    _need(len(_paired_review_page(body, "0" * 48, ci089=admission is not None and not admission.keep,
                                 ci090=admission is not None and admission.keep).encode("utf-8"))
          <= _MAX_RESPONSE and monotonic() < deadline)
    return _ReviewPanel(None, deadline, prepared_body=body, selected_task=selected_task,
                        admission=admission, verified=verified)


class _ReviewPanel:
    half = False
    review = True

    def __init__(self, record, deadline, *, prepared_body=None, selected_task=False,
                 admission=None, verified=None):
        # Ordinary review retains display fields only. Pilot retains the exact
        # typed in-memory verdict, never a re-read or external record.
        self.admission, self.verified = admission, verified
        self.ci089 = admission is not None and not admission.keep
        self.ci090 = admission is not None and admission.keep
        self.keep_lock = RLock() if self.ci090 else None
        self.body = _review_body(record) if prepared_body is None else prepared_body
        self.selected_task = selected_task
        self.code = secrets.token_hex(8)
        self.nonce = None
        self.phase = "pair"
        self.until = min(deadline, monotonic() + 60)
        self.deadline = deadline

    def handle(self, method, path, body):
        if self.keep_lock is None:
            return self._handle_review(method, path, body)
        with self.keep_lock:
            return self._handle_review(method, path, body)

    def _handle_review(self, method, path, body):
        _need(monotonic() < min(self.deadline, self.until))
        if method == "GET":
            _need(self.phase == "pair" and path == "/" and not body)
            return _pair_page(selected_task=self.selected_task)
        _need(method == "POST")
        if self.phase == "pair":
            _need(path == "/pair" and secrets.compare_digest(body, b"code=" + self.code.encode("ascii")))
            self.code = None
            self.phase = "paired"
            self.nonce = secrets.token_hex(24)
            self.until = min(self.deadline, monotonic() + 60)
            if self.ci089 or self.ci090:
                try:
                    self.admission.ready()
                except Exception:
                    self.stop()
                    raise
            return _paired_review_page(self.body, self.nonce, ci089=self.ci089, ci090=self.ci090)
        if self.ci090 and path == "/keep-090":
            try:
                nonce, admission = self.nonce, self.admission
                _need(self.phase == "paired" and nonce is not None and
                      secrets.compare_digest(body, b"nonce=" + nonce.encode("ascii")))
                self.phase = "keeping"

                def current():
                    return (self.phase == "keeping" and self.admission is admission and
                            self.nonce == nonce and monotonic() < min(self.deadline, self.until))

                status, digest = admission.publish(self.verified, current)
            finally:
                self.stop()
            detail = f'<code id="ci090-result-sha256">{digest}</code>' if status == "KEPT" else ""
            return _page(f'<strong id="ci090-result-keep">{status}</strong>' + detail)
        if self.ci089 and path == "/admit-089":
            try:
                _need(self.phase == "paired" and
                      secrets.compare_digest(body, b"nonce=" + self.nonce.encode("ascii")) and
                      self.verified["status"] in ("CANDIDATE_MATCHED", "CANDIDATE_MISMATCH"))
                self.admission.consume(self.verified)
                _need(monotonic() < min(self.deadline, self.until))
            finally:
                self.stop()
            return _page('<strong id="ci089-admission">WOULD_KEEP</strong><p>未保存、未暂存。</p>')
        _need(self.phase == "paired" and path == "/stop" and
              secrets.compare_digest(body, b"nonce=" + self.nonce.encode("ascii")))
        self.stop()
        return _page("<h1>已停止</h1>")

    def stop(self):
        if self.keep_lock is None:
            self._stop_review()
        else:
            with self.keep_lock:
                self._stop_review()

    def _stop_review(self):
        self.body = self.code = self.nonce = self.verified = None
        self.phase = "closed"
        if self.admission is not None:
            self.admission.close()
            self.admission = None


def main(argv, *, installed_root, first_task=None):
    bound_integer = argv[:1] == [_TASK_BOUND_INTEGER_WORKSPACE]
    task_preview = not bound_integer and "--preview-task" in argv
    integer_review = bound_integer or "--review-integer-proposal" in argv
    task_hold = "WORKSPACE_TASK_PREVIEW_HOLD"
    if first_task is not None and argv != ["--half", "--pinned-data"]:
        return 2
    review = not bound_integer and _review_args(argv)
    if ((not review and not integer_review and not task_preview
         and argv not in ([], ["--half"], ["--half", "--keep-result"], ["--half", "--shadow"],
                          ["--half", "--pinned-data"], ["--research"], ["--integer-pilot-074"]))
            or os.name != "nt" or not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)):
        if task_preview:
            print(task_hold, file=sys.stderr)
        elif integer_review:
            print("WORKSPACE_INTEGER_REVIEW_HOLD", file=sys.stderr)
        return 2
    try:
        deadline = monotonic() + LIFETIME
        pilot = argv == ["--integer-pilot-074"]
        if pilot:
            import ctypes
            _need(not ctypes.windll.shell32.IsUserAnAdmin())
        if task_preview:
            panel = _selected_task_panel(argv, installed_root, deadline)
            if panel is None:
                print("WORKSPACE_TASK_PREVIEW_CLARIFY", file=sys.stderr)
                return 2
        elif integer_review:
            panel = _integer_review_panel(argv, installed_root, deadline)
        elif review:
            panel = _result_review_panel(argv, installed_root, deadline)
        else:
            # Check the exact bootstrap routing before the one inherited
            # initialization write when entering through first-task.
            if first_task is not None:
                runner = _runner(installed_root, deadline, half=True, pinned_data=True,
                                 first_task=first_task)
            home = _private_home(installed_root)
            if argv == ["--research"]:
                from .workspace_research import ResearchPanel
                panel = ResearchPanel(home, deadline)
            elif argv:
                from .workspace_half import HalfPanel
                keep = argv == ["--half", "--keep-result"]
                shadow = argv == ["--half", "--shadow"]
                pinned = pilot or argv == ["--half", "--pinned-data"]
                if first_task is None:
                    runner = _runner(installed_root, deadline, half=True, keep_result=keep,
                                     shadow=shadow, pinned_data=pinned,
                                     **({"_pilot": True} if pilot else {}))
                panel = HalfPanel(home, runner, deadline, keep_result=keep, shadow=shadow, pinned_data=pinned,
                                  pinned_retention=pinned and not pilot,
                                  **({"_first_keep": _first_keep_guard(installed_root, home, first_task)}
                                     if first_task is not None else {}),
                                  **({"_pilot": True} if pilot else {}))
            else:
                panel = _Panel(home, _runner(installed_root, deadline))
        try:
            with closing(socket.socket(socket.AF_INET, socket.SOCK_STREAM)) as server:
                server.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                server.bind(("127.0.0.1", 0))
                server.listen(4)
                return _serve(server, panel, deadline)
        finally:
            panel.stop()
    except (Exception, KeyboardInterrupt):
        print(task_hold if task_preview else "WORKSPACE_INTEGER_REVIEW_HOLD" if integer_review
              else "WORKSPACE_HOLD", file=sys.stderr)
        return 2
