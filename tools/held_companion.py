"""Unpublished 0.92.0 evidence adapter. No activation, installation or project grant.
Trusted caller supplies the previously approved immutable slot and ancestors.
Windows use requires a separately trusted supervisor, not the staged interpreter.
"""
from contextlib import contextmanager, ExitStack
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import sys
from types import ModuleType
from zipfile import ZipFile

PINS = {
    "assets.zip": "82b220902522d695b64ff28b2734d4486991832a1f177d6f4a0ba11f5df6909f",
    "companion.zip": "e8e1249ce4f8c1366c0bdabd383dae155c7341f68e61459c0cf0f7463132c4fb",
    "python314.zip": "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964",
    "product.zip": "ecb7bd9898ba27b9a2ee5d3b5e83a5caf9f201266d59e4a2f1341ffea144ae11",
    "bundle_installer.py": "6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba",
}
EXTERNAL = {
    "companion.inventory.json": "9b47e706e3cac7b8d8d83dac157ad1e8847a6f59ed6f5c222eac9331d1cefa46",
    "sdk-runtime.inventory.json": "0aadb4d8ef51843682d54ff46ac7cc949626b6329d4790209b932c0743421c1c",
    "windows-cp314-wheels.lock": "3bae1c0c4cc44c00bc2d3fe94e5c2ac3eeff3e703827683f616d1aff0d6ae92d",
}
GUARD = "b5dc02ce6d1df77b672dd47f6aa523929f61693ed36a04334f8f5eb800a9472f"
ENTRY = "companion/native_user_session.py"


def need(value):
    if not value:
        raise ValueError("DF_EXACT_SLOT_HOLD")


def digest(b):
    return sha256(b).hexdigest()


def node(path, directory):
    s = path.lstat()
    need(not getattr(s, "st_file_attributes", 0) & 0x400 and s.st_ino)
    if directory:
        need(stat.S_ISDIR(s.st_mode))
    else:
        need(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_size <= 48*1024*1024)
    return s


def read(path, expected):
    before = node(path, False)
    with path.open("rb") as f:
        need(os.path.samestat(before, os.fstat(f.fileno())))
        b = f.read(before.st_size + 1)
        need(len(b) == before.st_size and digest(b) == expected)
        need(os.path.samestat(before, node(path, False)))
    return b


def closure(raw, evidence):
    need(set(raw) == set(PINS) and set(evidence) == set(EXTERNAL))
    for table, pins in ((raw, PINS), (evidence, EXTERNAL)):
        for name, pin in pins.items():
            need(digest(table[name]) == pin)
    inv = json.loads(evidence["companion.inventory.json"])
    sdk = json.loads(evidence["sdk-runtime.inventory.json"])["sdk_files"]
    need(inv["release_enabled"] is False and len(sdk) == 1177)
    need(inv["product_zip_sha256"] == PINS["product.zip"] and
         inv["exact_cpython_vendor_zip_sha256"] == PINS["python314.zip"] and
         inv["sdk_wheel_lock_sha256"] == EXTERNAL["windows-cp314-wheels.lock"])
    out = dict(raw)
    for folder, count, key in (("assets",1179,"asset_members"),
                               ("companion",11,"entry_members"), ("python314",37,None)):
        rows = {r["name"]: r for r in inv[key]} if key else {}
        with ZipFile(BytesIO(raw[folder + ".zip"])) as z:
            names = z.namelist()
            need(len(names) == len(set(n.casefold() for n in names)) == count)
            if key:
                need(len(inv[key]) == count and set(names) == set(rows))
            for name in names:
                need(not set(name.split("/")) & {"", ".", ".."} and
                     "\\" not in name and ":" not in name)
                data = z.read(name)
                if key:
                    need(len(data) == rows[name]["bytes"] and digest(data) == rows[name]["sha256"])
                out[folder + "/" + name] = data
    need({n[11:] for n in out if n.startswith("assets/sdk/")} == set(sdk))
    for name, row in sdk.items():
        b = out["assets/sdk/" + name]
        need(len(b) == row["bytes"] and digest(b) == row["sha256"])
    need(ENTRY in out and "python314/python.exe" in out and len(out) == 1232)
    return out


def snapshot(slot, pins):
    need(slot.is_absolute() and slot.resolve(strict=True) == slot)
    dirs = {p for n in pins for p in (slot/n).parents if p == slot or slot in p.parents}
    layout = {d:set() for d in dirs}
    for child in (dirs - {slot}) | {slot/n for n in pins}:
        layout[child.parent].add(child.name)
    ids = {}
    for d in sorted(dirs, key=lambda p: len(p.parts)):
        s = node(d, True)
        ids[d] = s.st_dev, s.st_ino
        need(set(os.listdir(d)) == layout[d])
    for name, pin in pins.items():
        path = slot/name
        s = node(path, False)
        read(path, pin)
        ids[path] = s.st_dev, s.st_ino
    return ids


@contextmanager
def held_snapshot(slot, evidence):
    # evidence is a map of external immutable inventory/lock bytes.
    node(slot, True)
    fixed = closure({n:read(slot/n, pin) for n,pin in PINS.items()}, evidence)
    pins = {n:digest(b) for n,b in fixed.items()}
    before = snapshot(slot, pins)
    with ExitStack() as stack:
        if os.name == "nt":
            need(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
            guard = ModuleType("_audited_integrity")
            path = Path(__file__).with_name("release_integrity.py")
            exec(compile(read(path, GUARD), "<audited-integrity>", "exec"), guard.__dict__)
            need(guard._WINDOWS_START_WITNESSED is False)
            installer = guard.load_installer(slot)
            stack.enter_context(guard.held_windows_source(installer, slot, pins))
        else:
            # Portable evidence only. Unix open descriptors do not deny other writers.
            for path in before:
                fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
                stack.callback(os.close, fd)
                s = os.fstat(fd)
                need(before[path] == (s.st_dev, s.st_ino))
        need(snapshot(slot, pins) == before)
        try:
            yield
        finally:
            need(snapshot(slot, pins) == before)


def _ordinary_job(slot):
    import ctypes as c
    from ctypes import wintypes as w

    need(os.name == "nt" and sys.version_info[:3] == (3, 11, 9) and
         sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode)
    kernel = c.WinDLL("kernel32", winmode=0x800)
    proc = kernel.GetCurrentProcess
    proc.restype, proc.argtypes = w.HANDLE, ()
    check = kernel.IsProcessInJob
    check.restype, check.argtypes = w.BOOL, (w.HANDLE,w.HANDLE,c.POINTER(w.BOOL))
    member = w.BOOL()
    need(check(proc(), None, c.byref(member)) and member.value)
    with ZipFile(BytesIO(read(slot/"product.zip", PINS["product.zip"]))) as z:
        code = z.read("preview/launch.py")
    need(digest(code) == "6f5ef8fd094e1eacefee3c577bc127bee7644f7444dd16d8ff85024039f9123e")
    guard = ModuleType("_pinned_product_token_check")
    guard.__file__ = str(slot/"preview/launch.py")
    exec(compile(code, "<pinned-product>", "exec"), guard.__dict__)
    need(guard._ordinary_windows_token())
    buf = c.create_unicode_buffer(260)
    system = kernel.GetSystemWindowsDirectoryW
    system.restype, system.argtypes = w.UINT, (w.LPWSTR,w.UINT)
    need(0 < system(buf, len(buf)) < len(buf) and Path(buf.value).is_absolute())
    return buf.value


def _witness_direct_refusal(slot, evidence, trusted_pwsh):
    """Internal test for an already managed, disposable standard-user Job ONLY.

    Trusted supervisor owns the interpreter, PowerShell, harness, protected
    ancestors, account identity, independent deadline and Job-zero readback.
    Never pass a CLI/config-supplied executable. No accepting launch path.
    """
    import subprocess

    need(os.name == "nt" and trusted_pwsh.is_absolute() and
         trusted_pwsh.name.lower() == "pwsh.exe")
    system = _ordinary_job(slot)
    gate = Path(__file__).with_name("managed_slot.ps1")
    gate_pin = "c233b4de5e8c616d28a4f82964ee1fce7eda753ef787e8be1f0915b3ebc7efec"

    def acl_and_bytes():
        read(gate, gate_pin)
        r = subprocess.run([str(trusted_pwsh), "-NoProfile", "-NonInteractive",
                            "-File", str(gate), "-Slot", str(slot)],
                           env={"SYSTEMROOT":system, "WINDIR":system},
                           stdin=subprocess.DEVNULL, capture_output=True,
                           cwd=trusted_pwsh.parent, timeout=90, check=False)
        need(r.returncode == 73 and not r.stderr and
             r.stdout in (b"DF_SLOT_SNAPSHOT_ONLY\r\n", b"DF_SLOT_SNAPSHOT_ONLY\n"))

    with held_snapshot(slot, evidence):
        acl_and_bytes()
        python = slot/"python314/python.exe"
        result = subprocess.run([str(python), "-I", "-B", "-S", str(slot/ENTRY)],
                                env={"SYSTEMROOT":system}, stdin=subprocess.DEVNULL,
                                capture_output=True, cwd=python.parent, timeout=20,
                                check=False)
        acl_and_bytes()
        need(result.returncode == 73 and result.stdout == b"" and
             result.stderr in (b"HOLD_NO_INDEPENDENT_USER_BOOTSTRAP\r\n",
                               b"HOLD_NO_INDEPENDENT_USER_BOOTSTRAP\n"))
    return "WINDOWS_HELD_DIRECT_REFUSAL_ONLY"


if __name__ == "__main__":
    raise SystemExit(73)
