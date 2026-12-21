"""Publish digest-pinned file bundles to an opted-in, unprivileged workspace.

Derived from R12's verify-all-then-stage design. This tool never executes a
bundle member, runs an installer hook, elevates, or creates a service.
"""
import argparse
from contextlib import ExitStack, contextmanager
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.error import HTTPError, URLError
from urllib.request import build_opener, HTTPRedirectHandler, Request
from zipfile import BadZipFile, ZipFile, ZipInfo, ZIP_DEFLATED, ZIP_STORED

SCHEMA = "DF-WORKSPACE-BUNDLE/1"
MANIFEST = "bundle-manifest.json"
MARKER = ".df-workspace-bundles-v1"
MARK_BYTES = b"DistillFlow file-only bundle workspace v1\n"
MAX_ARCHIVE = 32 * 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_ITEM = 16 * 1024 * 1024
MAX_FILES = 1024
MAX_MANIFEST = 256 * 1024
HOSTS = {"github.com", "raw.githubusercontent.com", "release-assets.githubusercontent.com",
         "objects.githubusercontent.com"}
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,47}")
VERSION = re.compile(r"[a-z0-9](?:[a-z0-9._-]{0,46}[a-z0-9])?")
SEGMENT = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,119}")
WINDOWS_DEV = re.compile(r"(?i:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])")
HASH = re.compile(r"[a-f0-9]{64}")


class Held(ValueError):
    """No package was published."""


def need(ok, reason):
    if not ok:
        raise Held(reason)


def digest(raw):
    return sha256(raw).hexdigest()


def no_duplicates(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate manifest field")
        result[key] = value
    return result


def is_safe_path(name):
    return (
        isinstance(name, str) and name.isascii() and 1 <= len(name) <= 200
        and all(SEGMENT.fullmatch(x) and not x.endswith(".")
                and not WINDOWS_DEV.fullmatch(x.split(".", 1)[0])
                for x in name.split("/"))
    )


def validate_names(names):
    # Windows case-insensitive directory/file and alias handling, on all hosts.
    prefixes = {}
    files = set()
    for name in names:
        need(is_safe_path(name), "invalid member path")
        pieces = name.split("/")
        for i in range(1, len(pieces) + 1):
            path = "/".join(pieces[:i])
            folded = path.lower()
            need(prefixes.setdefault(folded, path) == path, "case-colliding member path")
            if i < len(pieces):
                need(folded not in files, "file/directory collision")
        end = name.lower()
        need(end not in files and not any(p.startswith(end + "/") for p in prefixes),
             "duplicate or file/directory collision")
        files.add(end)


def plain_path(path, *, directory):
    path = Path(os.path.abspath(path))
    for parent in reversed(path.parents):
        st = parent.lstat()
        need(stat.S_ISDIR(st.st_mode) and not (getattr(st, "st_file_attributes", 0) & 1024),
             "workspace ancestor is not a plain directory")
    st = path.lstat()
    need(not (getattr(st, "st_file_attributes", 0) & 1024), "reparse point refused")
    need((stat.S_ISDIR if directory else stat.S_ISREG)(st.st_mode),
         "expected plain directory or file")
    return path


def small_file(path, limit):
    with plain_path(path, directory=False).open("rb") as f:
        raw = f.read(limit + 1)
    need(len(raw) <= limit, "file too large")
    return raw


def require_standard_user():
    if os.name == "nt":
        import ctypes
        need(ctypes.windll.shell32.IsUserAnAdmin() == 0, "do not run workspace installs elevated")
    else:
        need(os.geteuid() != 0, "do not run workspace installs as root")


def consent_workspace(workspace, *, initialize=False):
    require_standard_user()
    root = plain_path(workspace, directory=True)
    need(root.parent != root and root != Path.home() and root != Path.home().parent,
         "select a dedicated workspace directory")
    marker = root / MARKER
    if initialize:
        if os.path.lexists(marker):
            need(small_file(marker, len(MARK_BYTES)) == MARK_BYTES, "workspace marker mismatch")
        else:
            with marker.open("xb") as f:
                f.write(MARK_BYTES)
    else:
        need(small_file(marker, len(MARK_BYTES)) == MARK_BYTES, "workspace marker mismatch")
    return root


def read_manifest(blob):
    need(len(blob) <= MAX_MANIFEST, "manifest too large")
    data = json.loads(blob.decode("utf-8"), object_pairs_hook=no_duplicates)
    need(type(data) is dict and set(data) == {"schema", "id", "version", "files"}
         and data["schema"] == SCHEMA, "unsupported bundle manifest")
    need(type(data["id"]) is str and ID.fullmatch(data["id"])
         and type(data["version"]) is str and VERSION.fullmatch(data["version"]),
         "invalid package id/version")
    files = data["files"]
    need(type(files) is dict and 1 <= len(files) <= MAX_FILES, "invalid file count")
    validate_names([*files, MANIFEST])
    need(all(type(h) is str and HASH.fullmatch(h) for h in files.values()), "invalid member hash")
    return data


def verify(raw, pin):
    need(type(pin) is str and HASH.fullmatch(pin), "expected external SHA-256 required")
    need(len(raw) <= MAX_ARCHIVE and digest(raw) == pin, "archive digest or size mismatch")
    with ZipFile(BytesIO(raw)) as z:
        rows = z.infolist()
        need(2 <= len(rows) <= MAX_FILES + 1, "unexpected zip member count")
        validate_names([r.filename for r in rows])
        need(sum(r.file_size for r in rows) <= MAX_TOTAL, "expanded package too large")
        for r in rows:
            mode = (r.external_attr >> 16) & 0xFFFF
            need(not r.is_dir() and r.filename == r.orig_filename and not (r.flag_bits & 1)
                 and r.compress_type in (ZIP_STORED, ZIP_DEFLATED)
                 and r.file_size <= MAX_ITEM
                 and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                 and not (r.external_attr & 0x400), "nonregular zip member")
        need(MANIFEST in z.namelist() and z.getinfo(MANIFEST).file_size <= MAX_MANIFEST,
             "manifest missing or too large")
        manifest = read_manifest(z.read(MANIFEST))
        need(set(z.namelist()) == set(manifest["files"]) | {MANIFEST}, "package file set mismatched")
        pending = {}
        for name, expected in manifest["files"].items():
            with z.open(name) as file:
                body = file.read(MAX_ITEM + 1)
            need(len(body) == z.getinfo(name).file_size and digest(body) == expected,
                 "member size or digest mismatch")
            pending[name] = body
    return manifest, pending


def pack(source, output, package_id, version):
    root = plain_path(source, directory=True)
    target = Path(os.path.abspath(output))
    need(root != target and root not in target.parents, "output must be outside source directory")
    plain_path(target.parent, directory=True)
    bodies = {}
    total = 0
    for folder, dirs, files in os.walk(root, followlinks=False, onerror=lambda err: (_ for _ in ()).throw(err)):
        for name in dirs:
            node = Path(folder) / name
            plain_path(node, directory=True)
            need(is_safe_path(node.relative_to(root).as_posix()), "invalid source directory")
        for name in files:
            node = Path(folder) / name
            key = node.relative_to(root).as_posix()
            need(is_safe_path(key) and len(bodies) < MAX_FILES and key != MANIFEST,
                 "invalid or excessive source files")
            body = small_file(node, MAX_ITEM)
            total += len(body)
            need(total <= MAX_TOTAL, "expanded package too large")
            bodies[key] = body
    data = {"schema": SCHEMA, "id": package_id, "version": version,
            "files": {key: digest(body) for key, body in bodies.items()}}
    manifest = (json.dumps(data, sort_keys=True, separators=(",", ":")) + "\n").encode()
    read_manifest(manifest)
    bodies[MANIFEST] = manifest
    out = BytesIO()
    with ZipFile(out, "w", allowZip64=False) as z:
        for name, body in sorted(bodies.items()):
            row = ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            row.create_system = 3
            row.external_attr = 0o100644 << 16
            z.writestr(row, body, compress_type=ZIP_STORED)
    raw = out.getvalue()
    pin = digest(raw)
    verify(raw, pin)
    with target.open("xb") as f:
        f.write(raw)
    return {"status": "PACKED_FILE_ONLY", "sha256": pin, "file_count": len(bodies) - 1}


def approved_url(url):
    loc = urlsplit(url)
    need(loc.scheme == "https" and loc.hostname in HOSTS and loc.port in (None, 443)
         and loc.username is None and loc.password is None and not loc.fragment,
         "use an approved HTTPS GitHub artifact URL")
    return url


class CheckedRedirect(HTTPRedirectHandler):
    max_redirections = 4
    max_repeats = 1

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, approved_url(newurl))


def fetch(url):
    # Honor the host's existing HTTPS proxy policy, without supplying any package credentials.
    opener = build_opener(CheckedRedirect())
    request = Request(approved_url(url), headers={"User-Agent": "DistillFlowWorkspaceBundles/1.0"})
    try:
        with opener.open(request, timeout=15) as f:
            approved_url(f.geturl())
            raw = f.read(MAX_ARCHIVE + 1)
    except HTTPError as exc:
        raise Held(f"GitHub download rejected (HTTP {exc.code})") from None
    except (URLError, TimeoutError):
        raise Held("GitHub download unavailable; use an independently downloaded pinned local ZIP") from None
    need(len(raw) <= MAX_ARCHIVE, "download too large")
    return raw



def _installed_receipt(data, pin):
    label = data["id"] + "@" + data["version"]
    return {"status": "FILES_INSTALLED_NOT_EXECUTED", "sha256": pin,
            "package": data, "workspace_relative_path": label}


class _VerifyInstalledHold(Held):
    pass


def _check_installed(ok, reason):
    if not ok:
        raise _VerifyInstalledHold(reason)


def _plain_installed(st, directory):
    return (st.st_ino != 0 and not getattr(st, "st_file_attributes", 0) & 0x400
            and (stat.S_ISDIR(st.st_mode) if directory else
                 stat.S_ISREG(st.st_mode) and st.st_nlink == 1))


def _file_signature(st):
    return (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns, getattr(st, "st_file_attributes", 0))


class _ReadOnlyTree:
    """Read under pinned directory objects; never use install-tree code."""

    def __init__(self):
        self.windows = os.name == "nt"
        if self.windows:
            import ctypes as c
            from ctypes import wintypes as w
            self.c, self.w = c, w
            kernel = c.WinDLL("kernel32", winmode=0x800, use_last_error=True)
            self.create = kernel.CreateFileW
            self.create.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID,
                                    w.DWORD, w.DWORD, w.HANDLE]
            self.create.restype = w.HANDLE
            self.close = kernel.CloseHandle
            self.close.argtypes, self.close.restype = [w.HANDLE], w.BOOL
            self.drive = kernel.GetDriveTypeW
            self.drive.argtypes, self.drive.restype = [w.LPCWSTR], w.UINT
            self.info = kernel.GetFileInformationByHandle
            self.info.argtypes, self.info.restype = [w.HANDLE, w.LPVOID], w.BOOL

            class Info(c.Structure):
                _fields_ = [("attrs", w.DWORD), ("created", w.FILETIME),
                            ("accessed", w.FILETIME), ("modified", w.FILETIME),
                            ("dev", w.DWORD), ("size_hi", w.DWORD), ("size_lo", w.DWORD),
                            ("links", w.DWORD), ("index_hi", w.DWORD), ("index_lo", w.DWORD)]
            self.Info = Info
        else:
            _check_installed(os.name == "posix" and hasattr(os, "O_NOFOLLOW")
                             and os.open in os.supports_dir_fd and os.scandir in os.supports_fd,
                             "VERIFY_INSTALLED_OBJECT")

    def _win_open(self, path, directory):
        # Open the reparse object itself, not its target. A held directory
        # handle requests list access and denies delete sharing.
        flags = 0x00200000 | (0x02000000 if directory else 0)
        access = 0x00000081 if directory else 0x80000000
        share = 3 if directory else 1
        handle = self.create(str(path), access, share, None, 3, flags, None)
        _check_installed(handle not in (None, self.c.c_void_p(-1).value),
                         "VERIFY_INSTALLED_OBJECT")
        return handle

    def _win_id(self, handle, directory):
        info = self.Info()
        _check_installed(self.info(handle,self.c.byref(info))
                         and not info.attrs & 0x400 and bool(info.attrs & 16) == directory
                         and (directory or info.links == 1),
                         "VERIFY_INSTALLED_OBJECT")
        value = (info.index_hi << 32) | info.index_lo
        _check_installed(value != 0,"VERIFY_INSTALLED_OBJECT")
        return value

    def _stat(self, path, parent):
        return path.lstat() if self.windows or parent is None else os.stat(
            path.name, dir_fd=parent, follow_symlinks=False)

    @contextmanager
    def directory(self, path, parent=None):
        before = self._stat(path,parent)
        _check_installed(_plain_installed(before,True),"VERIFY_INSTALLED_OBJECT")
        if self.windows:
            handle = self._win_open(path,True)
            try:
                native = self._win_id(handle,True)
                _check_installed(native == before.st_ino and
                                 os.path.samestat(before,path.lstat()),"VERIFY_INSTALLED_OBJECT")
                yield path, before
                _check_installed(self._win_id(handle,True) == native and
                                 _plain_installed(path.lstat(),True) and
                                 os.path.samestat(before,path.lstat()),"VERIFY_INSTALLED_OBJECT")
            finally:
                self.close(handle)
        else:
            fd = os.open(path if parent is None else path.name,
                         os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            try:
                opened = os.fstat(fd)
                _check_installed(_plain_installed(opened,True) and os.path.samestat(opened,before),
                                 "VERIFY_INSTALLED_OBJECT")
                yield fd, opened
                last = self._stat(path,parent)
                _check_installed(_plain_installed(last,True) and os.path.samestat(opened,last),
                                 "VERIFY_INSTALLED_OBJECT")
            finally:
                os.close(fd)

    @contextmanager
    def absolute_parent(self, path):
        provided = Path(path)
        _check_installed(".." not in provided.parts,"VERIFY_INSTALLED_OBJECT")
        path = Path(os.path.abspath(provided))
        _check_installed(path != Path(path.anchor),"VERIFY_INSTALLED_OBJECT")
        if self.windows:
            _check_installed(re.fullmatch(r"[A-Za-z]:\\",path.anchor)
                             and self.drive(path.anchor) == 3
                             and all(":" not in part and not part.endswith((" ", "."))
                                     and not Path(part).is_reserved() for part in path.parts[1:]),
                             "VERIFY_INSTALLED_OBJECT")
        with ExitStack() as held:
            parent = None
            for component in reversed(path.parents):
                parent,_ = held.enter_context(self.directory(component,parent))
            yield path,parent

    def read(self, path, parent, limit):
        before = self._stat(path,parent)
        _check_installed(_plain_installed(before,False) and before.st_size <= limit,
                         "VERIFY_INSTALLED_OBJECT")
        if self.windows:
            import msvcrt
            handle = self._win_open(path,False)
            try:
                _check_installed(self._win_id(handle,False) == before.st_ino,
                                 "VERIFY_INSTALLED_OBJECT")
                fd = msvcrt.open_osfhandle(handle,os.O_RDONLY | os.O_BINARY)
            except BaseException:
                self.close(handle)
                raise
        else:
            fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,dir_fd=parent)
        with os.fdopen(fd,"rb") as stream:
            opened = os.fstat(stream.fileno())
            _check_installed(_plain_installed(opened,False)
                             and _file_signature(opened) == _file_signature(before),
                             "VERIFY_INSTALLED_OBJECT")
            raw = stream.read(limit + 1)
            after = os.fstat(stream.fileno())
            final = self._stat(path,parent)
            _check_installed(len(raw) == before.st_size and _plain_installed(final,False)
                             and _file_signature(before) == _file_signature(after)
                             == _file_signature(final),"VERIFY_INSTALLED_OBJECT")
        return raw,_file_signature(before)

    def names(self, parent, expected):
        seen = set()
        with os.scandir(parent) as rows:
            for entry in rows:
                _check_installed(entry.name in expected and entry.name not in seen,
                                 "VERIFY_INSTALLED_TREE")
                seen.add(entry.name)
        _check_installed(seen == expected,"VERIFY_INSTALLED_TREE")
        return seen


def verify_installed(workspace, archive, pin, *, expected_install_identity=None,
                     expected_install_label=None):
    fs = _ReadOnlyTree()
    try:
        _check_installed(type(pin) is str and HASH.fullmatch(pin),"VERIFY_INSTALLED_ARCHIVE")
        with fs.absolute_parent(archive) as (source,parent):
            raw,_ = fs.read(source,parent,MAX_ARCHIVE)
        data,bodies = verify(raw,pin)
    except _VerifyInstalledHold:
        raise
    except (ValueError,OSError,BadZipFile,RuntimeError) as error:
        raise _VerifyInstalledHold("VERIFY_INSTALLED_ARCHIVE") from error
    try:
        require_standard_user()
        record = _installed_receipt(data,pin)
        label = record["workspace_relative_path"]
        if expected_install_identity is not None or expected_install_label is not None:
            _check_installed(type(expected_install_identity) is tuple
                             and len(expected_install_identity) == 2
                             and all(type(x) is int and x >= 0 for x in expected_install_identity)
                             and expected_install_identity[1] != 0
                             and expected_install_label == label, "VERIFY_INSTALLED_ORIGIN")
        bodies[MANIFEST] = json.dumps(record,sort_keys=True).encode("utf-8")
        expected = {}
        directory_count = 0
        for name, body in bodies.items():
            parts = name.split("/")
            current = expected
            for segment in parts[:-1]:
                if segment not in current:
                    current[segment] = {}
                    directory_count += 1
                current = current[segment]
            current[parts[-1]] = body

        def scan(path, parent, plan, previous=None):
            with fs.directory(path,parent) as (view,facts):
                if expected_install_identity is not None and path == package_root:
                    _check_installed((facts.st_dev, facts.st_ino) == expected_install_identity,
                                     "VERIFY_INSTALLED_ORIGIN")
                out = {"":_file_signature(facts)}
                _check_installed(previous is None or out[""] == previous[""],
                                 "VERIFY_INSTALLED_OBJECT")
                fs.names(view,set(plan))
                for name,node in plan.items():
                    leaf = path / name
                    if isinstance(node,dict):
                        out[name] = scan(leaf,view,node,None if previous is None else previous[name])
                    elif previous is None:
                        raw, signature = fs.read(leaf,view,min(MAX_ITEM,len(node)))
                        _check_installed(raw == node, "VERIFY_INSTALLED_RECEIPT" if name == MANIFEST
                                         else "VERIFY_INSTALLED_CONTENT")
                        out[name] = signature
                    else:
                        observed = fs._stat(leaf,view)
                        _check_installed(_plain_installed(observed,False) and
                                         _file_signature(observed) == previous[name],
                                         "VERIFY_INSTALLED_OBJECT")
                        out[name] = previous[name]
                fs.names(view,set(plan))
                final = fs._stat(path,parent)
                _check_installed(_file_signature(final) == out[""],"VERIFY_INSTALLED_OBJECT")
                return out

        with fs.absolute_parent(workspace) as (root,parent):
            _check_installed(root != Path.home() and root != Path.home().parent,
                             "VERIFY_INSTALLED_WORKSPACE")
            with fs.directory(root,parent) as (view,_):
                marker = root / MARKER
                first, pin_marker = fs.read(marker,view,len(MARK_BYTES))
                _check_installed(first == MARK_BYTES,"VERIFY_INSTALLED_WORKSPACE")
                package_root = root / label
                inventory = scan(package_root,view,expected)
                scan(package_root,view,expected,inventory)
                _check_installed(fs.read(marker,view,len(MARK_BYTES)) == (first,pin_marker),
                                 "VERIFY_INSTALLED_WORKSPACE")
    except _VerifyInstalledHold:
        raise
    except (ValueError,OSError,RuntimeError) as error:
        raise _VerifyInstalledHold("VERIFY_INSTALLED_OBJECT") from error
    return {"status": "INSTALLED_TREE_MATCH", "scope": "PINNED_PACKAGE_TREE_AT_CHECK_TIME",
            "sha256": pin, "workspace_relative_path": label, "file_count": len(bodies),
            "directory_count": directory_count}

def verify_installed_companion_origin(*, approved_workspace, approved_label,
                                      approved_identity, claimed_root,
                                      archive, package_sha256):
    """Point-in-time origin check for a caller with an independently pinned install.

    The approval and filesystem identity come from the trusted caller, never
    from the claimed root or the package. No CLI, grant, or module is loaded.
    This is not authorization or an assurance about subsequent use.
    """
    try:
        _check_installed(type(approved_identity) is tuple and len(approved_identity) == 2
                         and all(type(x) is int and x >= 0 for x in approved_identity)
                         and approved_identity[1] != 0, "ORIGIN_PIN")
        workspace, claim = Path(approved_workspace), Path(claimed_root)
        _check_installed(type(approved_label) is str and 0 < len(approved_label) <= 150
                         and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._@-]*", approved_label)
                         and workspace.is_absolute() and claim == workspace / approved_label,
                         "ORIGIN_PATH")
        fs = _ReadOnlyTree()
        with fs.absolute_parent(workspace) as (root, parent):
            with fs.directory(root, parent) as (view, _):
                with fs.directory(root / approved_label, view) as (_, facts):
                    _check_installed((facts.st_dev, facts.st_ino) == approved_identity, "ORIGIN_ID")
                    checked = verify_installed(root, archive, package_sha256,
                                               expected_install_identity=approved_identity,
                                               expected_install_label=approved_label)
                    _check_installed(checked["status"] == "INSTALLED_TREE_MATCH"
                                     and checked["workspace_relative_path"] == approved_label,
                                     "ORIGIN_BUNDLE")
                    after = fs._stat(root / approved_label, view)
                    _check_installed(_plain_installed(after, True)
                                     and _file_signature(after) == _file_signature(facts),
                                     "ORIGIN_CHANGED")
    except (KeyError, OSError, RuntimeError, TypeError, ValueError):
        return "HOLD"
    return "PINNED_COMPANION_ORIGIN_MATCH"


def install(workspace, raw, pin):
    root = consent_workspace(workspace)
    data, bodies = verify(raw, pin)
    record = _installed_receipt(data,pin)
    label = record["workspace_relative_path"]
    destination = root / label
    lock = root / (".df-publish-" + label + ".lock")
    # Workspace is explicitly trusted and privately controlled. The exclusive
    # lock serializes this tool's publishers; it is not a boundary against
    # other processes with filesystem write rights on the workspace.
    with lock.open("xb"):
        pass
    try:
        need(not os.path.lexists(destination), "destination already exists; not overwritten")
        with tempfile.TemporaryDirectory(dir=root, prefix=".df-stage-") as tmp:
            stage = Path(tmp) / "image"
            stage.mkdir()
            for name, body in sorted(bodies.items()):
                leaf = stage.joinpath(*name.split("/"))
                leaf.parent.mkdir(parents=True, exist_ok=True)
                with leaf.open("xb") as f:
                    f.write(body)
            with (stage / MANIFEST).open("x", encoding="utf-8") as f:
                json.dump(record, f, sort_keys=True)
            need(not os.path.lexists(destination), "destination appeared during staging")
            stage.rename(destination)
        return record
    finally:
        lock.unlink()


# Verify-only advice: fixed, machine-readable labels, not executable actions.
_VERIFY_INSTALLED_NEXT_ACTION = {
    "VERIFY_INSTALLED_ARCHIVE": "CHECK_ARCHIVE_AND_INDEPENDENT_PIN",
    "VERIFY_INSTALLED_WORKSPACE": "CHECK_SELECTED_WORKSPACE",
    "VERIFY_INSTALLED_OBJECT": "CHECK_SELECTED_WORKSPACE",
    "VERIFY_INSTALLED_TREE": "KEEP_INSTALL_UNCHANGED",
    "VERIFY_INSTALLED_RECEIPT": "KEEP_INSTALL_UNCHANGED",
    "VERIFY_INSTALLED_CONTENT": "KEEP_INSTALL_UNCHANGED",
}


def _verify_installed_next_action(reason):
    return _VERIFY_INSTALLED_NEXT_ACTION.get(reason, "KEEP_INSTALL_UNCHANGED")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="verb", required=True)
    sub.add_parser("init-workspace").add_argument("workspace")
    build = sub.add_parser("pack")
    for arg in ("source", "output", "package_id", "version"):
        build.add_argument(arg)
    for verb in ("verify", "install", "fetch-install", "verify-installed"):
        cmd = sub.add_parser(verb)
        cmd.add_argument("source")
        cmd.add_argument("--sha256", required=True)
        if verb != "verify":
            cmd.add_argument("--workspace", required=True)
    a = parser.parse_args(argv)
    try:
        if a.verb == "init-workspace":
            consent_workspace(a.workspace, initialize=True)
            result = {"status": "WORKSPACE_READY"}
        elif a.verb == "pack":
            result = pack(a.source, a.output, a.package_id, a.version)
        elif a.verb == "verify-installed":
            result = verify_installed(a.workspace,a.source,a.sha256)
        else:
            need(HASH.fullmatch(a.sha256), "expected external SHA-256 required")
            if a.verb != "verify":
                consent_workspace(a.workspace)
            raw = fetch(a.source) if a.verb == "fetch-install" else small_file(a.source, MAX_ARCHIVE)
            if a.verb == "verify":
                data, _ = verify(raw, a.sha256)
                result = {"status": "VERIFIED_NOT_INSTALLED", "package": data}
            else:
                result = install(a.workspace, raw, a.sha256)
    except (ValueError, OSError, BadZipFile, RuntimeError) as exc:
        reason = (str(exc) if a.verb != "verify-installed" or isinstance(exc, _VerifyInstalledHold)
                  else "VERIFY_INSTALLED_OBJECT")
        hold = {"status": "HOLD", "reason": reason}
        if a.verb == "verify-installed":
            hold["next_action"] = _verify_installed_next_action(reason)
        print(json.dumps(hold), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
