"""DistillFlow 0.91.0: first-stage, ordinary Windows offline rehearsal.
Controls the known four-file kit only. No downloads, provider, changes to
existing installations, project creation, or user-supplied commands.
Run: py -3 -I -B -S df091_first_check.py <path-to-verified-delivery-zip>
"""
import ctypes
from ctypes import wintypes as wt
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import uuid
import zipfile

OUTER = "9ff31dee7aebfc323ec675e5ac62184e49f168d2896b6da0f35417333449864e"
INNER = "c899fde598dcc5609d60ea62f9f678e90ed095da08be097f3aa9f86ab3761982"
INSTALLER = "6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba"
GUIDE = "bda4529e7ee452fd33cc0633292a014d79e80dd1c7a0a5032e6a1b3670f34fb9"
BYTES = 1285095
LABEL = "distillflow-personal-cloud@0.91.0"
LIMITS = {"INSTALL.md": 65536, "bundle_installer.py": 262144,
          "distillflow-product.zip": 32 * 1024 * 1024, "kit-manifest.json": 65536}
REPARSE = 0x400


class Stop(Exception):
    pass


def need(condition, reason):
    if not condition:
        raise Stop(reason)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(kit):
    need(kit.is_absolute() and re.fullmatch("[A-Za-z]:", kit.drive)
         and ctypes.windll.kernel32.GetDriveTypeW(str(kit.anchor)) == 3,
         "ZIP_NOT_ON_A_FIXED_LOCAL_DRIVE")
    for node in reversed(kit.parents):
        seen = node.lstat()
        need(stat.S_ISDIR(seen.st_mode) and not getattr(seen, "st_file_attributes", 0) & REPARSE,
             "ZIP_ANCESTRY_NOT_ORDINARY")
    st = kit.lstat()
    need(stat.S_ISREG(st.st_mode) and not getattr(st, "st_file_attributes", 0) & REPARSE,
         "ZIP_NOT_A_REGULAR_LOCAL_FILE")
    with kit.open("rb") as f:
        raw = f.read(BYTES + 1)
    need(len(raw) == BYTES and sha(raw) == OUTER, "OUTER_PIN_MISMATCH")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        infos = z.infolist()
        need(len(infos) == 4 and {i.filename for i in infos} == LIMITS.keys(),
             "UNEXPECTED_KIT_MEMBERS")
        need(all(i.orig_filename == i.filename and not i.is_dir()
                 and stat.S_ISREG(i.external_attr >> 16) and not i.flag_bits & 1
                 and i.compress_type == zipfile.ZIP_STORED
                 and 0 < i.file_size <= LIMITS[i.filename] for i in infos),
             "UNEXPECTED_KIT_MEMBER_TYPE")
        data = {}
        for i in infos:
            with z.open(i) as f:
                content = f.read(LIMITS[i.filename] + 1)
            need(len(content) == i.file_size, "KIT_MEMBER_LENGTH")
            data[i.filename] = content
    for name, pinned in (("distillflow-product.zip", INNER), ("bundle_installer.py", INSTALLER),
                         ("INSTALL.md", GUIDE)):
        need(sha(data[name]) == pinned, "CONSTITUENT_PIN_MISMATCH")
    return data


def safe_root():
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    need(local.is_absolute() and not local.drive.startswith("\\\\")
         and ctypes.windll.kernel32.GetDriveTypeW(str(local.anchor)) == 3,
         "LOCALAPPDATA_NOT_ON_A_FIXED_LOCAL_DRIVE")
    for node in [*reversed(local.parents), local]:
        seen = node.lstat()
        need(stat.S_ISDIR(seen.st_mode) and not getattr(seen, "st_file_attributes", 0) & REPARSE,
             "LOCALAPPDATA_ANCESTRY_NOT_ORDINARY")
    return local


def ordinary_token():
    from ctypes import byref, sizeof
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    sec = ctypes.WinDLL("advapi32", use_last_error=True)
    k32.GetCurrentProcess.restype = wt.HANDLE
    k32.CloseHandle.argtypes = [wt.HANDLE]
    sec.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    sec.GetTokenInformation.argtypes = [wt.HANDLE, ctypes.c_int, wt.LPVOID,
                                       wt.DWORD, ctypes.POINTER(wt.DWORD)]
    token, size, elevation = wt.HANDLE(), wt.DWORD(), wt.DWORD()
    need(sec.OpenProcessToken(k32.GetCurrentProcess(), 8, byref(token)),
         "CURRENT_TOKEN_UNAVAILABLE")
    try:
        need(sec.GetTokenInformation(token, 18, byref(elevation), sizeof(elevation), byref(size))
             and elevation.value == 1 and ctypes.windll.shell32.IsUserAnAdmin() == 0,
             "CLOSE_ADMIN_TERMINAL_USE_ORDINARY_USER")
    finally:
        k32.CloseHandle(token)


def create_private_session(root):
    class SecurityAttributes(ctypes.Structure):
        _fields_ = [("length", wt.DWORD), ("descriptor", wt.LPVOID), ("inherit", wt.BOOL)]

    system = os.environ.get("SystemRoot", "")
    whoami = Path(system) / "System32" / "whoami.exe"
    need(whoami.is_absolute() and whoami.is_file(), "WINDOWS_ACCOUNT_CHECK_UNAVAILABLE")
    principal = subprocess.run([str(whoami), "/user", "/fo", "csv", "/nh"], shell=False,
                               stdin=subprocess.DEVNULL, capture_output=True, timeout=8)
    need(principal.returncode == 0 and not principal.stderr
         and 0 < len(principal.stdout) <= 4096, "WINDOWS_ACCOUNT_CHECK_UNAVAILABLE")
    fields = list(csv.reader(principal.stdout.decode("ascii", errors="replace").splitlines()))
    need(len(fields) == 1 and len(fields[0]) == 2
         and re.fullmatch(r"S-1-(?:\d+-){1,14}\d+", fields[0][1]), "CURRENT_ACCOUNT_SID_UNAVAILABLE")
    sid = fields[0][1]
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    sec = ctypes.WinDLL("advapi32", use_last_error=True)
    convert = sec.ConvertStringSecurityDescriptorToSecurityDescriptorW
    convert.argtypes = [wt.LPCWSTR, wt.DWORD, ctypes.POINTER(wt.LPVOID), ctypes.POINTER(wt.DWORD)]
    k32.CreateDirectoryW.argtypes = [wt.LPCWSTR, ctypes.POINTER(SecurityAttributes)]
    k32.LocalFree.argtypes = [wt.LPVOID]
    k32.LocalFree.restype = wt.LPVOID
    descriptor = wt.LPVOID()
    need(convert(f"D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;{sid})", 1,
                 ctypes.byref(descriptor), None), "PRIVATE_DIRECTORY_POLICY_UNAVAILABLE")
    try:
        attributes = SecurityAttributes(ctypes.sizeof(SecurityAttributes), descriptor, 0)
        need(k32.CreateDirectoryW(str(root), ctypes.byref(attributes)), "FRESH_PRIVATE_DIRECTORY_STOP")
    finally:
        k32.LocalFree(descriptor)


def call(root, python, entry, args, expected, reason):
    env = {k: os.environ[k] for k in ("SystemRoot", "WINDIR", "SystemDrive", "USERPROFILE",
          "LOCALAPPDATA", "APPDATA", "TEMP", "TMP") if k in os.environ}
    p = subprocess.run([str(python), "-I", "-B", "-S", str(entry), *map(str, args)],
                       shell=False, cwd=root, env=env, stdin=subprocess.DEVNULL,
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    need(p.returncode == 0 and not p.stderr and 0 < len(p.stdout) <= 16384, reason)
    result = json.loads(p.stdout)
    need(type(result) is dict and all(result.get(k) == v for k, v in expected.items()), reason)
    return result


def main():
    need(os.name == "nt", "WINDOWS_ONLY")
    need(sys.version_info >= (3, 11) and sys.flags.isolated and sys.flags.no_site
         and sys.dont_write_bytecode, "USE_EXISTING_PYTHON_3_11_PLUS_WITH_I_B_S")
    ordinary_token()
    need(len(sys.argv) == 2, "GIVE_ONE_DELIVERED_ZIP_PATH")
    kit = Path(sys.argv[1]).absolute()
    python = Path(sys.executable)
    need(python.is_absolute(), "PYTHON_PATH_NOT_ABSOLUTE")
    data = unpack(kit)
    parent = safe_root()
    root = parent / ("DistillFlow-0.91.0-rehearsal-" + uuid.uuid4().hex)
    create_private_session(root)
    staging = root / "inputs"
    staging.mkdir(exist_ok=False)
    for name, payload in data.items():
        with (staging / name).open("xb") as f:
            need(f.write(payload) == len(payload), "STAGING_SHORT_WRITE")
    installer, product = staging / "bundle_installer.py", staging / "distillflow-product.zip"
    def pinned_call(args, expected, reason):
        for item, pin, limit in ((installer, INSTALLER, 262144), (product, INNER, 32*1024*1024)):
            info = item.lstat()
            need(stat.S_ISREG(info.st_mode) and not getattr(info, "st_file_attributes", 0) & REPARSE
                 and 0 < info.st_size <= limit, "STAGING_TYPE")
            with item.open("rb") as f:
                need(sha(f.read(limit + 1)) == pin, "STAGING_PIN")
        return call(root, python, installer, args, expected, reason)

    pinned_call(["verify", product, "--sha256", INNER],
         {"status": "VERIFIED_NOT_INSTALLED"}, "ARCHIVE_VERIFY_STOP")
    workspace = root / "installed"
    workspace.mkdir(exist_ok=False)
    pinned_call(["init-workspace", workspace],
         {"status": "WORKSPACE_READY"}, "WORKSPACE_INIT_STOP")
    pinned_call(["install", product, "--sha256", INNER, "--workspace", workspace],
         {"status": "FILES_INSTALLED_NOT_EXECUTED", "sha256": INNER, "workspace_relative_path": LABEL},
         "INSTALL_STOP")
    pinned_call(["verify-installed", product, "--sha256", INNER, "--workspace", workspace],
         {"status": "INSTALLED_TREE_MATCH", "scope": "PINNED_PACKAGE_TREE_AT_CHECK_TIME",
          "sha256": INNER, "workspace_relative_path": LABEL}, "EXTERNAL_TREE_VERIFY_STOP")
    launcher = workspace / LABEL / "preview" / "launch.py"
    for item in (workspace, workspace / LABEL, launcher.parent, launcher):
        info = item.lstat()
        need(not getattr(info, "st_file_attributes", 0) & REPARSE, "INSTALLED_REPARSE_STOP")
    call(root, python, launcher, ["doctor"], {"status": "INSTALLED_SOURCE_CONSISTENT",
         "scope": "INSTALLED_SOURCE_RECORD_ONLY"}, "PRODUCT_DOCTOR_STOP")
    print(json.dumps({"status": "OFFLINE_INSTALL_AND_DIAGNOSTIC_PASS", "outer_sha256": OUTER,
          "next": "NOT_RUN_SYNTHETIC_PROJECT_LIFECYCLE", "local_only_install_dir": str(root)},
          ensure_ascii=True))


if __name__ == "__main__":
    try:
        main()
    except Stop as exc:
        print(json.dumps({"status": "HOLD", "reason": str(exc)}))
        sys.exit(2)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError):
        print(json.dumps({"status": "HOLD", "reason": "LOCAL_ENVIRONMENT_OR_IO_STOP"}))
        sys.exit(2)
