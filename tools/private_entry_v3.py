"""Pinned offline asset preparation and stdio launch for the 140 private reader."""
import argparse
from contextlib import ExitStack, contextmanager
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
from queue import Empty, Queue
from threading import Thread
from types import ModuleType
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

# Independently read back from the exact successful 140 job and source.
S = "d549d2bb3d8a127354f7f4245aa5fa39c01bdd08"
P = "bc058bee9a8aecb4d7af6aa9be480f98b7e4126fa904e620b9e4cbd9ade20dad"
L = "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e"
F = "d0d8522b9b53af85d9eeb5d8dc78a555d023b9d1b1055128439ee4110e9c2394"
I = "6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba"
LABEL = "distillflow-personal-cloud@0.92.0"
PROTOCOL = "730b677dbded9b70d7722d5308b19495feceeab79fdcf0b20e2fb525fc600f92"
MANIFEST = "b685358d67c49a4c8de29e39e84ef29cc76fae6da052d42b3e61f4a4442a9ad4"
SCHEMA = "068557824c651d6d49b86ad132adeafe62ca788d918b3e1e2b224bf0f91320fd"
SELECTION = "selection.json"
SERVER = "server/launch.py"
CORE = "server/local_preview_mcp_protocol.py"
MCPB = "manifest.json"
MCPB_SCHEMA = "mcpb-manifest-v0.4.schema.json"
LIMIT = 96 * 1024 * 1024
FILE_LIMIT = 16 * 1024 * 1024
COUNT = 8192
HEX = re.compile(r"[a-f0-9]{64}")
ACL_ROOT_ENTRIES = frozenset((SELECTION, "server", "sdk"))
_REQUIRED = frozenset((SERVER, CORE, MCPB, MCPB_SCHEMA,
                        "sdk/mcp/__init__.py", "sdk/mcp-1.30.0.dist-info/METADATA"))
_AUX = frozenset((MCPB, MCPB_SCHEMA))


class Refused(ValueError):
    pass


def need(ok):
    if not ok:
        raise Refused()


def digest(data):
    return sha256(data).hexdigest()


def pinned(installer, expected):
    return type(expected) is str and HEX.fullmatch(expected) and digest(installer) == expected


def _module(name, source, path):
    mod = ModuleType(name)
    mod.__file__ = str(path)
    # Called exclusively on bytes that have passed independent exact pins.
    exec(compile(source, str(path), "exec"), mod.__dict__)
    return mod


def read_assets(raw, pin, validate_names):
    """Verify the companion archive before any prepare or runtime action."""
    need(type(raw) is bytes and 0 < len(raw) <= LIMIT and pinned(raw, pin))
    with ZipFile(BytesIO(raw)) as archive:
        records = archive.infolist()
        names = [row.filename for row in records]
        need(len(names) == len(set(names)) and 0 < len(names) <= COUNT
             and _REQUIRED <= set(names) and sum(row.file_size for row in records) <= LIMIT)
        validate_names(names)
        data = {}
        for row in records:
            name = row.filename
            mode = row.external_attr >> 16
            need(not row.is_dir() and (mode & 0o170000) in (0, stat.S_IFREG)
                 and row.compress_type in (ZIP_STORED, ZIP_DEFLATED) and not row.flag_bits & 1
                 and 0 <= row.file_size <= FILE_LIMIT
                 and (name in _REQUIRED or name.startswith("sdk/"))
                 and not name.casefold().endswith((".exe", ".pyc", ".pyo"))
                 and not any(x.casefold() in ("__pycache__", "tests", "test", "demos", "demo")
                             for x in PurePosixPath(name).parts))
            with archive.open(row) as stream:
                body = stream.read(FILE_LIMIT + 1)
            need(len(body) == row.file_size)
            data[name] = body
    need(all(digest(data[name]) == pin for name, pin in
             ((SERVER,F),(CORE,PROTOCOL),(MCPB,MANIFEST),(MCPB_SCHEMA,SCHEMA))))
    need(all(any(name.startswith(prefix) for name in data) for prefix in
             ("sdk/win32/", "sdk/win32/lib/", "sdk/pywin32_system32/")))
    return {name: body for name, body in data.items() if name not in _AUX}


def directory_map(assets):
    tree = {PurePosixPath(): {SELECTION}}
    for name in assets:
        parts = PurePosixPath(name).parts
        for i, part in enumerate(parts):
            parent = PurePosixPath(*parts[:i])
            tree.setdefault(parent, set()).add(part)
    return tree


class Uncertain(Refused):
    pass


def _plain(path):
    need(path.is_absolute() and path.resolve(strict=True) == path)
    for item in (*path.parents, path):
        facts = item.lstat()
        need(not getattr(facts, "st_file_attributes", 0) & 0x400)
        if item != path:
            need(stat.S_ISDIR(facts.st_mode))
    need(stat.S_ISREG(facts.st_mode) and facts.st_nlink == 1)
    return facts


def _pinned_module(path, pin, name, limit=262144):
    before = _plain(path)
    need(0 < before.st_size <= limit)
    with path.open("rb") as src:
        body = src.read(limit + 1)
    after = _plain(path)
    # Bootstrap only enough to load the independently pinned verifier. Use
    # lstat-to-lstat and exact bytes, not the portable Windows fstat identity.
    need(len(body) == before.st_size == after.st_size and os.path.samestat(before, after)
         and before.st_mtime_ns == after.st_mtime_ns and pinned(body, pin))
    return _module(name, body, path)


def _stable_read(fs, path, size):
    with fs.absolute_parent(path) as (source, parent):
        return fs.read(source, parent, size)[0]


def _pinned_installation(installer_path, workspace, archive):
    for path in (installer_path, workspace, archive):
        need(path.is_absolute() and path.resolve(strict=True) == path)
    installer = _pinned_module(installer_path, I, "_df141_installer")
    result = installer.verify_installed(workspace, archive, P)
    need(result["status"] == "INSTALLED_TREE_MATCH" and result["sha256"] == P
         and result["workspace_relative_path"] == LABEL)
    root = workspace / LABEL
    launcher = root / "preview" / "launch.py"
    fs = installer._ReadOnlyTree()
    launch_bytes = _stable_read(fs, launcher, 262144)
    need(pinned(launch_bytes, L))
    guard = _module("_df141_installed_launcher", launch_bytes, launcher)
    need(guard._ordinary_windows_token())
    return installer, fs, root, launcher, guard


def _inputs(args):
    for path in (args.installer, args.product_archive, args.product_workspace, args.assets, args.selection):
        need(path.is_absolute() and path.resolve(strict=True) == path)
    needs = (args.installer, args.product_archive, args.product_workspace, args.assets)
    need(all(not path.is_relative_to(args.selection) and not args.selection.is_relative_to(path)
             for path in needs) and args.selection != Path(args.selection.anchor))
    need(HEX.fullmatch(args.assets_sha256))
    expected_binding = getattr(args, "expected_binding", None)
    if args.action == "register-and-prepare":
        need(expected_binding is None or (type(expected_binding) is str and HEX.fullmatch(expected_binding)))
        need(args.selection_sha256 is None and args.confirm_prepare and args.project_directory
             and args.project_directory.is_absolute() and args.project_id and
             args.current in ("ORIGINAL", "REVISION"))
    else:
        need(expected_binding is None)
        need(args.selection_sha256 is not None and HEX.fullmatch(args.selection_sha256)
             and args.project_directory is None and args.project_id is None and args.current is None)
    installer, fs, root, launcher, guard = _pinned_installation(
        args.installer, args.product_workspace, args.product_archive)
    # Reuse the existing native bindings from the independently verified
    # product archive; no separately supplied or environment SDK is loaded.
    product = _stable_read(fs, args.product_archive, installer.MAX_ARCHIVE)
    _, product_bodies = installer.verify(product, P)
    native_name = "distillflow/_local_project_win.py"
    native = _module("_df141_win_bindings", product_bodies[native_name], root / native_name).Windows()
    archive = _stable_read(fs, args.assets, LIMIT)
    bodies = read_assets(archive, args.assets_sha256, installer.validate_names)
    adapter = _module("_df141_verified_adapter", bodies[SERVER], args.selection / SERVER)
    return fs, root, launcher, guard._first_directory, bodies, adapter, native


def _admit_selection(fs, args, adapter, launcher):
    raw = _stable_read(fs, args.selection / SELECTION, 16384)
    need(pinned(raw, args.selection_sha256))
    selected = adapter.selected(args.selection, args.selection_sha256)
    need(selected.launcher == launcher)
    return raw


def _selection_acl(native, handle):
    # Existing 140 leaf rule, reapplied to the held registration object in
    # the mixed post-assembly tree. No ACL change, inheritance repair or new grant.
    import ctypes as ctypes
    owner, acl, sd = (ctypes.c_void_p() for _ in range(3))
    sid, elevated, admin = native.token()
    need(not (elevated or admin))
    try:
        need(native.GetSecurityInfo(handle, 1, 5, ctypes.byref(owner), None,
                                    ctypes.byref(acl), None, ctypes.byref(sd)) == 0
             and bool(sd.value and acl.value and owner.value)
             and native.sid(owner.value) == sid and native.IsValidAcl(acl))
        size = ctypes.c_ushort.from_address(acl.value + 2).value
        count = ctypes.c_ushort.from_address(acl.value + 4).value
        need(8 <= size <= 4096 and 1 <= count <= 32)
        owner_full = False
        for index in range(count):
            ace = ctypes.c_void_p()
            need(native.GetAce(acl, index, ctypes.byref(ace)) and
                 acl.value + 8 <= ace.value <= acl.value + size - 16)
            kind, flags = (ctypes.c_ubyte * 2).from_address(ace.value)
            length = ctypes.c_ushort.from_address(ace.value + 2).value
            need(kind == 0 and 16 <= length <= acl.value + size - ace.value)
            sid_start = ace.value + 8
            need(8 + 4 * ctypes.c_ubyte.from_address(sid_start + 1).value <= length - 8)
            who = native.sid(sid_start)
            need(who in (sid, "S-1-5-18", "S-1-5-32-544"))
            mask = ctypes.c_uint32.from_address(ace.value + 4).value
            owner_full |= who == sid and not flags & 8 and bool(mask & 0x10000000 or mask & 0x1f01ff == 0x1f01ff)
        need(owner_full)
    finally:
        if sd.value:
            native.LocalFree(sd)


@contextmanager
def _checked_tree(fs, selection, bodies, selected_raw, native):
    # Lock exact directory objects and every regular, singly-linked file until
    # serve returns. This is the existing installed-tree safe handle primitive,
    # not a promise about a later invocation or OS/runtime containment.
    tree = directory_map(bodies)
    with ExitStack() as held, fs.absolute_parent(selection) as (root, parent):
        opened, _ = held.enter_context(fs.directory(root, parent))
        def check(path, opened, relative):
            fs.names(opened, tree[relative])
            for name in sorted(tree[relative]):
                child = path / name
                rel = relative / name
                if rel in tree:
                    child_handle, _ = held.enter_context(fs.directory(child, opened))
                    check(child, child_handle, rel)
                    continue
                expected = selected_raw if str(rel) == SELECTION else bodies[rel.as_posix()]
                handle = fs._win_open(child, False)
                held.callback(fs.close, handle)
                observed, signature = fs.read(child, opened, len(expected))
                need(observed == expected and fs._win_id(handle, False) == signature[1])
                if str(rel) == SELECTION:
                    _selection_acl(native, handle)
        check(root, opened, PurePosixPath())
        yield


def _prepare(args, fs, root, launcher, guard, bodies, adapter, native, *, quiet=False):
    need(args.confirm_prepare)
    attempted = False
    try:
        # The existing guarded admission pins the exact ordinary owner, root
        # and original registration. No second registration or ACL mutation.
        with guard(str(args.selection), root, personal_draft=True,
                   expected_entries={SELECTION}):
            original = _admit_selection(fs, args, adapter, launcher)
            todo = directory_map(bodies)
            for directory in sorted(todo, key=lambda item: (len(item.parts), item.as_posix())):
                if directory.parts:
                    attempted = True
                    args.selection.joinpath(*directory.parts).mkdir()
            for name, data in sorted(bodies.items()):
                attempted = True
                leaf = args.selection.joinpath(*PurePosixPath(name).parts)
                with leaf.open("xb") as stream:
                    need(stream.write(data) == len(data))
                    stream.flush()
                    os.fsync(stream.fileno())
            with _checked_tree(fs, args.selection, bodies, original, native):
                need(_admit_selection(fs, args, adapter, launcher) == original)
    except (Exception, KeyboardInterrupt) as error:
        if attempted:
            raise Uncertain() from error
        raise
    try:
        if not quiet:
            print("PRIVATE_READ_COMPANION_PREPARED", flush=True)
    except (Exception, KeyboardInterrupt) as error:
        raise Uncertain() from error
    return 0


def _bounded_line(process):
    result = Queue(maxsize=1)

    def read():
        try:
            result.put(process.stdout.readline(513))
        except Exception:
            result.put(None)

    Thread(target=read, daemon=True).start()
    try:
        wire = result.get(timeout=75)
    except Empty:
        raise Refused() from None
    need(type(wire) is bytes and 0 < len(wire) <= 512 and wire.endswith(b"\n"))
    row = json.loads(wire)
    need(type(row) is dict and
         (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii") == wire)
    return row


from contextlib import contextmanager


@contextmanager
def _request(role, fields):
    # Single-launch helper. No concurrent broad-inheritance spawns allowed.
    import msvcrt
    import secrets
    nonce = secrets.token_hex(16)
    wire = json.dumps([role, nonce, *fields], separators=(",", ":")).encode("ascii")
    if len(wire) > 2048:
        raise ValueError("FRAME_LIMIT")
    r, w = os.pipe()
    try:
        with os.fdopen(w, "wb", buffering=0) as stream:
            if stream.write(wire) != len(wire):
                raise ValueError("FRAME_SHORT")
        handle = msvcrt.get_osfhandle(r)
        info = subprocess.STARTUPINFO()
        info.lpAttributeList = {"handle_list": [handle]}
        os.set_handle_inheritable(handle, True)
        yield str(handle), info, nonce
    finally:
        os.close(r)


def _receipt_pin(row, nonce, current):
    pin = row.get("descriptor_sha256")
    need(type(pin) is str and HEX.fullmatch(pin)
         and row == dict(status="REGISTERED_V1", nonce=nonce,
                         current=current, descriptor_sha256=pin))
    return pin


from threading import Lock, Timer


class _Budget:
    """Only for a dedicated, disposable process. Exit 74 is terminal/unknown."""
    def __init__(self, seconds):
        self.child = None
        self.at_timeout = 74
        self.lock = Lock()
        self.armed = True
        self.timer = Timer(seconds, self._expire)
        self.timer.daemon = True

    def _expire(self):
        with self.lock:
            if not self.armed:
                return
            # Do not block on Python buffered streams or interpreter shutdown.
            try:
                child = self.child
                if child is not None and child.poll() is None:
                    child.kill()
            finally:
                os._exit(self.at_timeout)

    def __enter__(self):
        self.timer.start()
        return self

    def finish(self):
        with self.lock:
            self.armed = False
            self.timer.cancel()

    def __exit__(self, *exc):
        self.finish()


_one_shot = Lock()


# One disposable process, no retry. 73 = proved no write, 74 = unknown,
# 75 = prepared but serving failed. No arbitrary caller-supplied streams.
def _pipe_pair(stack):
    r, w = os.pipe()
    return (stack.enter_context(os.fdopen(r, "rb", buffering=0)),
            stack.enter_context(os.fdopen(w, "wb", buffering=0)))


def private_session(request, decide):
    if not _one_shot.acquire(blocking=False):
        return 74
    phase = 73
    try:
        from argparse import Namespace
        with _Budget(120) as budget:
            need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site
                 and sys.dont_write_bytecode and request.action == "register-and-prepare")
            args = Namespace(**vars(request))
            inputs = _inputs(args)
            with ExitStack() as stack:
                source, reply = _pipe_pair(stack)
                prompt, sink = _pipe_pair(stack)
                need(len({f.fileno() for f in (source,reply,prompt,sink)} | {0,1,2}) == 7)
                done = Queue(maxsize=1)

                def operator():
                    try:
                        line = prompt.readline(513)
                        need(0 < len(line) <= 512 and line.endswith(b"\n"))
                        answer = decide(line)
                        need(type(answer) is bytes and 0 < len(answer) <= 128
                             and b"\r" not in answer and b"\n" not in answer)
                        need(reply.write(answer + b"\n") == len(answer)+1)
                        done.put(True)
                    except BaseException:
                        done.put(False)
                    finally:
                        reply.close()

                Thread(target=operator, daemon=True).start()
                phase = 74
                try:
                    need(_registration(args,*inputs,budget=budget,operator=(source,sink)) == 0)
                except Uncertain:
                    return 74
                except Refused:
                    return 73
                phase = 75
                budget.at_timeout = 75
                need(done.get(timeout=2))
            args = Namespace(**{**vars(args), "action":"serve", "confirm_prepare":False,
                                "project_directory":None,"project_id":None,"current":None,
                                "expected_binding":None})
            return 0 if _serve(args,*_inputs(args),private=True,budget=budget)==0 else 75
    except BaseException:
        return phase


def _registration_fields(args):
    fields = [str(args.project_directory), args.project_id, str(args.selection), args.current]
    expected = getattr(args, "expected_binding", None)
    if expected is None:
        return "register-v1", fields
    need(type(expected) is str and HEX.fullmatch(expected))
    return "register-v2", [*fields, expected]


def _confirm_frame(prompt, current, expected_binding):
    token = prompt.get("confirmation_id")
    need(type(token) is str and re.fullmatch(r"[0-9a-f]{32}", token))
    expected = dict(status="CONFIRM_LOCAL_RESULT_REGISTRATION",
                    current=current, confirmation_id=token)
    if expected_binding is not None:
        expected["binding_sha256"] = expected_binding
    need(prompt == expected)
    return (json.dumps(prompt, separators=(",", ":"), sort_keys=True) + "\n").encode("ascii")


def _desktop_message_box(body):
    # No prompt through the MCP channel and no elevated helper. Call from a
    # trusted local controller in an ordinary, interactive Windows session.
    need(os.name == "nt")
    import ctypes
    from ctypes import wintypes
    show = ctypes.WinDLL("user32", use_last_error=True).MessageBoxW
    show.argtypes = (wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT)
    show.restype = ctypes.c_int
    flags = 0x00000003 | 0x00000030 | 0x00000100 | 0x00002000  # Yes/No/Cancel, warning, default No, task modal
    return show(None, body, "DistillFlow: Confirm local preview", flags)


def _desktop_decider(request, show, clock):
    from threading import Lock
    from unicodedata import category

    role, _ = _registration_fields(request)
    need(role == "register-v2")
    directory, project = str(request.project_directory), request.project_id
    current, binding = request.current, request.expected_binding
    need(request.action == "register-and-prepare" and request.project_directory.is_absolute()
         and 0 < len(directory) <= 512 and not any(category(c).startswith("C")
                                                     or c in "\u2028\u2029" for c in directory)
         and type(project) is str
         and re.fullmatch(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}", project)
         and current in ("ORIGINAL", "REVISION"))
    once = Lock()
    label = "Original draft" if current == "ORIGINAL" else "Retained revision"
    body = (f"Allow this local session to read one confirmed result?\n\n"
            f"Workspace: {directory}\nProject ID: {project}\nVersion: {label}\n"
            f"Exact result binding: {binding}\n\n"
            "This creates a local session registration. It does not send anything to a model. "
            "Choose No if you did not start this action.")

    def decide(line):
        denial = b"DECLINE REGISTER"
        if not once.acquire(blocking=False):
            return denial
        try:
            need(type(line) is bytes and 0 < len(line) <= 512)
            row = json.loads(line)
            need(type(row) is dict and _confirm_frame(row, current, binding) == line)
            deadline = clock() + 45
            choice = show(body)
            if type(choice) is not int or choice != 6 or not clock() < deadline:
                return denial
            return f"CONFIRM REGISTER {row['confirmation_id']}".encode("ascii")
        except (OSError, ValueError, TypeError, AttributeError, KeyboardInterrupt):
            return denial

    return decide


def desktop_session(request):
    """In-process desktop adapter; never use VS Code config or model args as authority.

    The trusted controller supplies a previously selected exact result binding.
    It is not an MCP command-line launcher; wiring the editor host is separate.
    """
    from time import monotonic
    from argparse import Namespace
    try:
        need(os.name == "nt")
        request = Namespace(**vars(request))
        decide = _desktop_decider(request, _desktop_message_box, monotonic)
    except (OSError, ValueError, TypeError, AttributeError):
        return 73
    return private_session(request, decide)


def _selection_binding(row, nonce, project, current):
    binding = row.get("binding_sha256")
    need(type(binding) is str and HEX.fullmatch(binding)
         and current in ("ORIGINAL", "REVISION")
         and row == dict(status="LOCAL_SELECTION_V1", nonce=nonce, project_id=project,
                         current=current, binding_sha256=binding))
    return binding


_desktop_select_once = Lock()


def _selected_folder_text(value):
    from unicodedata import category

    need(type(value) is str and 3 < len(value) < 260
         and re.fullmatch(r'[A-Za-z]:\\[^<>:"|?*\\]+(?:\\[^<>:"|?*\\]+)*', value)
         and not any(category(c).startswith("C") or c in "\u2028\u2029" for c in value))
    return value


def _choose_local_folder():
    """Native existing-folder picker, with no New Folder action or default path."""
    import ctypes as c
    from ctypes import wintypes as w

    class BrowseInfo(c.Structure):
        _fields_ = [("owner", w.HWND), ("root", c.c_void_p), ("display", w.LPWSTR),
                    ("title", w.LPCWSTR), ("flags", w.UINT), ("callback", c.c_void_p),
                    ("data", w.LPARAM), ("image", c.c_int)]

    shell = c.WinDLL("shell32", winmode=0x800)
    ole = c.WinDLL("ole32", winmode=0x800)
    initialize, uninitialize = ole.CoInitializeEx, ole.CoUninitialize
    initialize.argtypes, initialize.restype = (c.c_void_p, w.DWORD), w.LONG
    uninitialize.argtypes, uninitialize.restype = (), None
    free = ole.CoTaskMemFree
    free.argtypes, free.restype = (c.c_void_p,), None
    browse, path = shell.SHBrowseForFolderW, shell.SHGetPathFromIDListW
    browse.argtypes, browse.restype = (c.POINTER(BrowseInfo),), c.c_void_p
    path.argtypes, path.restype = (c.c_void_p, w.LPWSTR), w.BOOL
    need(initialize(None, 2) in (0, 1))  # COINIT_APARTMENTTHREADED, S_OK/S_FALSE
    try:
        display, selected = c.create_unicode_buffer(260), c.create_unicode_buffer(260)
        # FSDIRS | NEWDIALOGSTYLE | NONEWFOLDERBUTTON | NOTRANSLATETARGETS
        request = BrowseInfo(None, None, c.cast(display, w.LPWSTR),
                             "Select one DistillFlow project to inspect its local result",
                             0x0001 | 0x0040 | 0x0200 | 0x0400, None, 0, 0)
        item = browse(c.byref(request))
        if not item:
            return None
        try:
            need(path(item, selected))
            return _selected_folder_text(selected.value)
        finally:
            free(item)
    finally:
        uninitialize()


def _folder_selection_metadata(row, nonce):
    from uuid import UUID

    project, current, binding = (row.get(key) for key in ("project_id", "current", "binding_sha256"))
    need(type(project) is str and len(project) == 36)
    uid = UUID(project)
    need(str(uid) == project and uid.version == 4 and current in ("ORIGINAL", "REVISION")
         and type(binding) is str and HEX.fullmatch(binding)
         and row == dict(status="LOCAL_FOLDER_SELECTION_V1", nonce=nonce, project_id=project,
                         current=current, binding_sha256=binding))
    return dict(project_id=project, current=current, binding_sha256=binding)


def _read_selected_folder(root, launcher, directory):
    role = "select-folder-v1"
    env = {name: os.environ[name] for name in
           ("SystemRoot", "WINDIR", "SystemDrive", "TEMP", "TMP", "APPDATA",
            "LOCALAPPDATA", "USERPROFILE") if name in os.environ}
    child = None
    with _Budget(20) as budget:
        budget.at_timeout = 73  # This branch cannot write a registration.
        try:
            with _request(role, [_selected_folder_text(directory)]) as (handle, info, nonce):
                child = budget.child = subprocess.Popen(
                    [sys.executable, "-I", "-B", "-S", str(launcher),
                     "local-verify-result", role, handle],
                    startupinfo=info, close_fds=True, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=root, env=env, shell=False)
            row = _bounded_line(child)
            need(child.wait(timeout=4) == 0 and child.stdout.read(1) == b""
                 and child.stderr.read(1) == b"")
            return _folder_selection_metadata(row, nonce)
        finally:
            if child is not None:
                try:
                    if child.poll() is None:
                        child.kill()
                        child.wait(timeout=4)
                finally:
                    child.stdout.close()
                    child.stderr.close()


def pick_local_result_metadata(*, installer, product_archive, product_workspace):
    """Dedicated trusted local process only. Return (0, metadata) or (73, None).

    Package locations are installation inputs, not project authority. Only a
    native user choice supplies a folder. There is deliberately no CLI, editor
    or protocol route to this function, and no registration or serving here.
    """
    if not _desktop_select_once.acquire(blocking=False):
        return 73, None
    try:
        need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
        _, _, root, launcher, _ = _pinned_installation(installer, product_workspace, product_archive)
        directory = _choose_local_folder()
        if directory is None:
            return 73, None
        return 0, _read_selected_folder(root, launcher, directory)
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError, KeyboardInterrupt):
        return 73, None


def pick_and_confirm_desktop(*, installer, product_archive, product_workspace,
                             assets, assets_sha256, selection):
    """Trusted local startup composition; this is not a config or MCP route.

    The chooser does not grant access. A separate native confirmation identifies
    the project and exact result only after register-v2 has reopened and
    guarded it. That handler holds the accepted root and rechecks the bound
    result before registration. No startup is automatically retried.
    """
    from argparse import Namespace

    if not _desktop_select_once.acquire(blocking=False):
        return 73
    try:
        need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
        _, _, root, launcher, _ = _pinned_installation(installer, product_workspace, product_archive)
        directory = _choose_local_folder()
        if directory is None:
            return 73
        selected_folder = _selected_folder_text(directory)
        metadata = _read_selected_folder(root, launcher, selected_folder)
        request = Namespace(installer=installer, product_archive=product_archive,
                            product_workspace=product_workspace, assets=assets,
                            assets_sha256=assets_sha256, selection=selection,
                            selection_sha256=None, action="register-and-prepare",
                            confirm_prepare=True, project_directory=Path(selected_folder),
                            project_id=metadata["project_id"], current=metadata["current"],
                            expected_binding=metadata["binding_sha256"])
    except (OSError, ValueError, TypeError, AttributeError, KeyError,
            subprocess.SubprocessError, KeyboardInterrupt):
        return 73
    # Do not map unknown register/serve outcomes to a clean no-write result.
    return desktop_session(request)


def select_and_confirm_desktop(request):
    """Trusted local controller entry, not a model or editor-callable entry.

    The controller supplies only its locally selected project and version. The
    installed product returns the exact verified binding over a private pipe.
    The unchanged admission path independently rechecks it before consent.
    """
    from argparse import Namespace

    if not _desktop_select_once.acquire(blocking=False):
        return 73
    try:
        need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site
             and sys.dont_write_bytecode and getattr(request, "expected_binding", None) is None)
        selected = Namespace(**vars(request))
        need(selected.action == "register-and-prepare")
        with _Budget(20) as budget:
            _, root, launcher, *_ = _inputs(selected)
            fields = [str(selected.project_directory), selected.project_id]
            # Same small Windows subprocess environment as the existing
            # bounded private preview; never inherit model/client variables.
            env = {name: os.environ[name] for name in
                   ("SystemRoot", "WINDIR", "SystemDrive", "PATH", "TEMP", "TMP",
                    "APPDATA", "LOCALAPPDATA", "USERPROFILE") if name in os.environ}
            child = None
            try:
                with _request("select-v1", fields) as (handle, info, nonce):
                    child = budget.child = subprocess.Popen(
                        [sys.executable, "-I", "-B", "-S", str(launcher),
                         "local-verify-result", "select-v1", handle],
                        startupinfo=info, close_fds=True, stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                        cwd=root, env=env, shell=False)
                row = _bounded_line(child)
                need(child.wait(timeout=4) == 0 and child.stdout.read(1) == b""
                     and child.stderr.read(1) == b"")
                selected.expected_binding = _selection_binding(
                    row, nonce, selected.project_id, selected.current)
            finally:
                if child is not None:
                    try:
                        if child.poll() is None:
                            child.kill()
                            child.wait(timeout=4)
                    finally:
                        child.stdout.close()
                        child.stderr.close()
        return desktop_session(selected)
    except (OSError, ValueError, TypeError, AttributeError, subprocess.SubprocessError, KeyboardInterrupt):
        return 73


def _registration(args, fs, root, launcher, guard, bodies, adapter, native, *, budget, operator=None):
    child = None
    confirmation_possible = False
    try:
        # Reuse the real product UI. Its stdin remains the operator's stdin;
        # only exact typed status is read from the real, pinned child.
        with guard(str(args.selection), root, personal_draft=True) as before:
            source, sink = operator
            role, fields = _registration_fields(args)
            expected_binding = getattr(args, "expected_binding", None)
            confirmation_possible = True
            with _request(role, fields) as (handle, info, nonce):
                child = budget.child = subprocess.Popen([sys.executable, "-I", "-B", "-S", str(launcher),
                    "local-verify-result", role, handle], startupinfo=info,
                    close_fds=True, stdin=source, stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE, cwd=root, shell=False)
                confirmation_possible = True
            # Stdin is attached to the product from launch. If the child
            # started, a missing receipt can never imply no registration.
            confirmation_possible = True
            prompt = _bounded_line(child)
            # The child stream is canonical ASCII LF. A legacy or mismatched
            # challenge must never reach the desktop's independent prompt.
            wire = _confirm_frame(prompt, args.current, expected_binding)
            need(sink.write(wire) == len(wire))
            sink.flush()
            receipt = _bounded_line(child)
            pin = _receipt_pin(receipt, nonce, args.current)
            need(child.wait(timeout=10) == 0 and child.stdout.read(1) == b""
                 and child.stderr.read(1) == b"")
            with guard(str(args.selection), root, personal_draft=True,
                       expected_entries={SELECTION}) as after:
                need(after == before)
                need(pinned(_stable_read(fs, args.selection / SELECTION, 16384), pin))
                confirmed = adapter.selected(args.selection, pin)
                need(confirmed.launcher == launcher and confirmed.project == args.project_id
                     and str(confirmed.workspace) == str(args.project_directory)
                     and (expected_binding is None or confirmed.binding == expected_binding))
                args.selection_sha256 = pin
                return _prepare(args, fs, root, launcher, guard, bodies, adapter, native,
                                quiet=operator is not None)
    except (Exception, KeyboardInterrupt) as error:
        if confirmation_possible:
            # Only an exact child refusal AND a stable, still-empty original
            # destination can be classified no-write after starting 140.
            clean = False
            try:
                if child is not None and child.wait(timeout=2) == 2 and child.stdout.read(1) == b"" and child.stderr.read(97).strip() == (
                        b"LOCAL_RESULT_REGISTRATION_HOLD"):
                    with guard(str(args.selection), root, personal_draft=True) as still_empty:
                        clean = still_empty == before
            except (Exception, KeyboardInterrupt):
                clean = False
            if not clean:
                raise Uncertain() from error
            raise Refused() from None
        raise
    finally:
        if child is not None:
            try:
                if child.poll() is None:
                    child.kill()
                    child.wait(timeout=10)
                for stream in (child.stdout, child.stderr):
                    if stream is not None:
                        stream.close()
            except (Exception, KeyboardInterrupt) as error:
                raise Uncertain() from error


def _serve(args, fs, root, launcher, guard, bodies, adapter, native, *, private=False, budget=None):
    need(private and not args.confirm_prepare)
    # Root ACL/path rules are unchanged. The root is now a mixed directory,
    # so use the existing root-only guard plus guarded recursive exact reads.
    with guard(str(args.selection), root, expected_entries=ACL_ROOT_ENTRIES):
        original = _admit_selection(fs, args, adapter, launcher)
        with _checked_tree(fs, args.selection, bodies, original, native):
            need(_admit_selection(fs, args, adapter, launcher) == original)
            if private:
                # Already isolated, dedicated broker process. Keep the guards live.
                import asyncio
                import logging
                selection = adapter.selected(args.selection, args.selection_sha256)
                need(selection.launcher == launcher)
                core = _module("_verified_protocol", bodies[CORE], args.selection / CORE)
                core.install_sdk_import_path(adapter.safe_path(args.selection / "sdk", file=False))
                logging.disable(logging.CRITICAL)
                # End admission timeout only after all guards and SDK setup.
                budget.finish()
                asyncio.run(core.serve(selection))
                return 0
            raise Refused()
