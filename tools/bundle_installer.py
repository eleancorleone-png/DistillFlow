"""Publish digest-pinned file bundles to an opted-in, unprivileged workspace.

Derived from R12's verify-all-then-stage design. This tool never executes a
bundle member, runs an installer hook, elevates, or creates a service.
"""
import argparse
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


def install(workspace, raw, pin):
    root = consent_workspace(workspace)
    data, bodies = verify(raw, pin)
    label = data["id"] + "@" + data["version"]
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
            record = {"status": "FILES_INSTALLED_NOT_EXECUTED", "sha256": pin,
                      "package": data, "workspace_relative_path": label}
            with (stage / MANIFEST).open("x", encoding="utf-8") as f:
                json.dump(record, f, sort_keys=True)
            need(not os.path.lexists(destination), "destination appeared during staging")
            stage.rename(destination)
        return record
    finally:
        lock.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="verb", required=True)
    sub.add_parser("init-workspace").add_argument("workspace")
    build = sub.add_parser("pack")
    for arg in ("source", "output", "package_id", "version"):
        build.add_argument(arg)
    for verb in ("verify", "install", "fetch-install"):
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
        print(json.dumps({"status": "HOLD", "reason": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
