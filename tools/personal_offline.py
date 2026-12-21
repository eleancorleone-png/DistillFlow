"""Unreleased 0.92.0 personal offline install and first static review only.

Trust this script and interpreter separately before use. Requires a stable
private workspace. No network, editor registration, project or authorization.
"""
import ctypes
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import ModuleType

PRODUCT = "ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11"
INTEGRITY = "b5dc02ce6d1df77b672dd47f6aa523929f61693ed36a04334f8f5eb800a9472f"


def need(ok):
    if not ok:
        raise ValueError("personal hold")


def digest(data):
    return sha256(data).hexdigest()


def system_root():
    from ctypes import wintypes
    system = ctypes.WinDLL("kernel32", winmode=0x800).GetSystemWindowsDirectoryW
    system.argtypes = (wintypes.LPWSTR, wintypes.UINT)
    system.restype = wintypes.UINT
    buf = ctypes.create_unicode_buffer(260)
    size = system(buf, len(buf))
    need(0 < size < len(buf) and Path(buf.value).is_absolute())
    return buf.value


def first_review(launcher, workspace):
    # No caller-selected code, arguments, model, VS Code or project.
    base = b'raise RuntimeError("DO_NOT_EXECUTE")\ndef value(): return 17'
    patch = b'{"before":"17","after":"231"}'
    with TemporaryDirectory(dir=workspace, prefix=".df-example-") as name:
        folder = Path(name)
        source, change = folder/"original.py", folder/"suggestion.json"
        for p, data in ((source, base), (change, patch)):
            with p.open("xb") as f:
                need(f.write(data) == len(data))
        result = subprocess.run(
            [sys.executable, "-I", "-B", "-S", str(launcher), "proposal-scope-review",
             "--source", str(source), "--source-sha256", digest(base),
             "--proposal", str(change), "--proposal-sha256", digest(patch),
             "--target", "example.py", "--symbol", "value"],
            cwd=folder, stdin=subprocess.DEVNULL, capture_output=True, timeout=30,
            env={"SYSTEMROOT": system_root()})
        need(result.returncode == 0 and not result.stderr and len(result.stdout) <= 8192)
        row = json.loads(result.stdout)
        need(row["status"] == "STATIC_SCOPE_MATCH" and row["execution"] == "NOT_RUN"
             and row["source_sha256"] == digest(base) and row["proposal_sha256"] == digest(patch)
             and row["proposed_sha256"] == digest(base[:-2]+b"231")
             and row["origin"] == "UNVERIFIED" and row["target"] == "example.py"
             and row["symbol"] == "value" and all(row[k] is False for k in
                 ("authorized_dispatch", "release", "formal_acceptance")))
        need(set(folder.iterdir()) == {source, change} and source.read_bytes() == base
             and change.read_bytes() == patch)


def run():
    need(os.name == "nt" and sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    need(sys.version_info >= (3,11) and not ctypes.WinDLL("shell32",winmode=0x800).IsUserAnAdmin())
    need(len(sys.argv) == 4 and sys.argv[1] in ("install", "first-review") and sys.argv[3] == PRODUCT)
    workspace = Path(sys.argv[2])
    folder = Path(__file__).resolve(strict=True).parent
    need(workspace.is_absolute() and workspace.is_dir() and workspace.resolve(strict=True) == workspace
         and not folder.is_relative_to(workspace) and not workspace.is_relative_to(folder))
    guard = folder/"release_integrity.py"
    raw = guard.read_bytes()
    need(digest(raw) == INTEGRITY)
    entry = ModuleType("_personal_integrity")
    entry.__file__ = str(guard)
    exec(compile(raw, str(guard), "exec"), entry.__dict__)
    need(entry._WINDOWS_START_WITNESSED is False and entry.PRODUCT == PRODUCT)
    installer = entry.load_installer(folder)
    installer.require_standard_user()
    archive = folder/entry.ARCHIVE
    data = entry.plain(archive, 2000000)
    _, members = installer.verify(data, PRODUCT)
    if sys.argv[1] == "install":
        need(not any(workspace.iterdir()))
        installer.consent_workspace(workspace, initialize=True)
        need(installer.install(workspace, data, PRODUCT)["status"] == "FILES_INSTALLED_NOT_EXECUTED")
    report = installer.verify_installed(workspace, archive, PRODUCT)
    need(report["status"] == "INSTALLED_TREE_MATCH" and report["workspace_relative_path"] == entry.LABEL)
    if sys.argv[1] == "install":
        return "PERSONAL_INSTALLED_NOT_STARTED"
    root = workspace/entry.LABEL
    with entry.held_windows_source(installer, root, set(members) | {installer.MANIFEST}):
        need(installer.verify_installed(workspace, archive, PRODUCT) == report)
        launcher = root/"preview"/"launch.py"
        body = entry.plain(launcher, 262144)
        need(digest(body) == entry.LAUNCHER)
        # Reuse the pinned product's non-elevated Windows token check.
        local = ModuleType("_personal_launcher")
        local.__file__ = str(launcher)
        exec(compile(body, str(launcher), "exec"), local.__dict__)
        need(local._ordinary_windows_token())
        first_review(launcher, workspace)
        need(installer.verify_installed(workspace, archive, PRODUCT) == report)
    return "PERSONAL_STATIC_REVIEW_OK_NO_DISPATCH"


if __name__ == "__main__":
    try:
        print(run())
    except Exception:
        print("PERSONAL_OFFLINE_HOLD", file=sys.stderr)
        raise SystemExit(73)
