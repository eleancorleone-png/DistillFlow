"""Hosted Windows 101 witness: protected observer + source-free installed candidate."""
import csv
import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import runpy
import uuid
import subprocess
import sys
from zipfile import ZipFile

_LIMIT = 12288


class Hold(RuntimeError):
    pass


def need(ok, tag):
    if not ok:
        raise Hold(tag)


def line():
    b = sys.stdin.buffer.readline(_LIMIT + 1)
    if not b:
        return None
    need(len(b) <= _LIMIT and b.endswith(b"\n"), "LINE_BOUND")
    def unique(pairs):
        obj = dict(pairs)
        need(len(obj) == len(pairs), "DUPLICATE_FIELD")
        return obj
    return json.loads(b.decode("ascii"), object_pairs_hook=unique)


def send(obj):
    wire = json.dumps(obj, separators=(",", ":"), ensure_ascii=True)
    need(len(wire) < _LIMIT, "RESULT_BOUND")
    print(wire, flush=True)


def elevated():
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.argtypes = ()
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    adv.OpenProcessToken.argtypes = (wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE))
    adv.OpenProcessToken.restype = wintypes.BOOL
    adv.GetTokenInformation.argtypes = (wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID,
                                        wintypes.DWORD, ctypes.POINTER(wintypes.DWORD))
    adv.GetTokenInformation.restype = wintypes.BOOL
    token = wintypes.HANDLE()
    need(adv.OpenProcessToken(kernel.GetCurrentProcess(), 8, ctypes.byref(token)), "TOKEN_OPEN")
    try:
        field, size = wintypes.DWORD(), wintypes.DWORD()
        need(adv.GetTokenInformation(token, 20, ctypes.byref(field), ctypes.sizeof(field),
                                     ctypes.byref(size)), "TOKEN_ELEVATION")
        return bool(field.value)
    finally:
        kernel.CloseHandle(token)


def token_sids(flag):
    executable = Path(os.environ["SYSTEMROOT"]) / "System32" / "whoami.exe"
    result = subprocess.run([str(executable), flag, "/fo", "csv", "/nh"],
                            env={"SYSTEMROOT": os.environ["SYSTEMROOT"]}, stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=15)
    need(result.returncode == 0 and not result.stderr, "WHOAMI")
    return {val for row in csv.reader(result.stdout.decode("ascii", errors="replace").splitlines())
            for val in row if re.fullmatch(r"S-[0-9-]+", val)}


def file_denied(path, mode):
    try:
        fd = os.open(path, mode | os.O_BINARY)
    except PermissionError as exc:
        return getattr(exc, "winerror", None) in (None, 5)
    except FileNotFoundError:
        # Protected fixtures must actually exist on this probe.
        return False
    else:
        os.close(fd)
        return False


def dir_add_file_denied(path):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                   wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    kernel.CreateFileW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.CloseHandle.restype = wintypes.BOOL
    # FILE_ADD_FILE access, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS; no write is attempted.
    handle = kernel.CreateFileW(str(path), 2, 7, None, 3, 0x02000000, None)
    if handle == ctypes.c_void_p(-1).value:
        return ctypes.get_last_error() == 5
    kernel.CloseHandle(handle)
    return False


def wire(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def pin(raw):
    return sha256(raw).hexdigest()


def regular(path):
    s = path.lstat()
    return path.is_file() and not s.st_file_attributes & 0x400 and s.st_nlink == 1


def ordinary_token(cfg):
    user, groups = token_sids("/user"), token_sids("/groups")
    need(user == {cfg["candidate_sid"]} and cfg["candidate_sid"] != cfg["broker_sid"]
         and "S-1-5-32-545" in groups and "S-1-5-32-544" not in groups
         and not elevated(), "ORDINARY_TOKEN")


def launch_path(cfg):
    return Path(cfg["scratch"]) / "workspace" / cfg["package_label"] / "preview" / "launch.py"


def install(cfg):
    base = Path(cfg["scratch"])
    source_probe = Path(cfg["checkout_probe"])
    need(file_denied(source_probe, os.O_RDONLY), "SOURCE_ACCESS")
    stage = Path(cfg["inputs"])
    installer, bundle = stage / "bundle_installer.py", stage / "candidate.zip"
    need(regular(installer) and regular(bundle)
         and pin(bundle.read_bytes()) == cfg["bundle_sha256"], "STAGED_INPUT")
    workspace = base / "workspace"
    workspace.mkdir()

    def invoke(script, *words):
        r = subprocess.run([sys.executable, "-I", "-B", "-S", str(script), *map(str, words)],
                           cwd=base, stdin=subprocess.DEVNULL, capture_output=True, timeout=35)
        need(r.returncode == 0 and not r.stderr and len(r.stdout) <= 65536, "INSTALL_OPERATION")
        return json.loads(r.stdout)

    verified = invoke(installer, "verify", bundle, "--sha256", cfg["bundle_sha256"])
    need(verified["status"] == "VERIFIED_NOT_INSTALLED" and
         verified["package"]["id"] + "@" + verified["package"]["version"] == cfg["package_label"], "VERIFY")
    need(invoke(installer, "init-workspace", workspace) == {"status":"WORKSPACE_READY"}, "WORKSPACE")
    received = invoke(installer, "install", bundle, "--sha256", cfg["bundle_sha256"], "--workspace", workspace)
    need(received["status"] == "FILES_INSTALLED_NOT_EXECUTED" and
         received["workspace_relative_path"] == cfg["package_label"] and received["sha256"] == cfg["bundle_sha256"],
         "INSTALL_RECEIPT")
    expected_doctor = {"status":"INSTALLED_SOURCE_CONSISTENT","scope":"INSTALLED_SOURCE_RECORD_ONLY"}
    need(invoke(launch_path(cfg), "doctor") == expected_doctor, "DOCTOR")
    send({"kind":"installed","source_free":True})



def candidate(cfg):
    ordinary_token(cfg)
    send({"kind":"hello","pid":os.getpid(),"ordinary":True,"elevated":False})
    while (req := line()) is not None:
        if req == {"kind":"stop"}:
            return
        if req == {"kind":"install"}:
            install(cfg)
            continue
        need(type(req) is dict and set(req) == {"kind","project_id"} and req["kind"] == "probe", "ACL_REQUEST")
        identity = req["project_id"]
        need(type(identity) is str and str(uuid.UUID(identity)) == identity, "ACL_PROJECT")
        root = Path(cfg["protected"])
        db = root / identity / "project.sqlite3"
        head = root / identity / "protected-head.json"
        flags = {"root_add_denied":dir_add_file_denied(root),
                 "project_add_denied":dir_add_file_denied(root/identity),
                 "db_read_denied":file_denied(db,os.O_RDONLY), "db_write_denied":file_denied(db,os.O_WRONLY),
                 "head_read_denied":file_denied(head,os.O_RDONLY), "head_write_denied":file_denied(head,os.O_WRONLY)}
        need(all(flags.values()) and file_denied(Path(cfg["checkout_probe"]), os.O_RDONLY), "ACL_DIRECT_ACCESS")
        send({"kind":"acl",**flags})


def product(cfg):
    ordinary_token(cfg)
    need(file_denied(Path(cfg["checkout_probe"]), os.O_RDONLY), "PRODUCT_SOURCE_ACCESS")
    argv = cfg["product_argv"]
    need(type(argv) is list and 10 <= len(argv) <= 12 and all(type(x) is str and 1 <= len(x) <= 256 for x in argv)
         and argv[0] == "local-project", "PRODUCT_ARGV")
    installed = launch_path(cfg)
    need(regular(installed) and file_denied(installed, os.O_WRONLY)
         and dir_add_file_denied(installed.parent) and dir_add_file_denied(Path(cfg["scratch"])),
         "PRODUCT_LAUNCH_TRUST_BOUNDARY")
    os.chdir(Path(cfg["scratch"]))
    # Parent retains stdin; EOF is a strict start barrier for the child.
    need(sys.stdin.buffer.read(1) == b"", "PRODUCT_START")
    sys.argv = [str(installed), *argv]
    runpy.run_path(str(installed), run_name="__main__")


def installed_inputs(cfg):
    bundle = Path(cfg["inputs"]) / "candidate.zip"
    base = launch_path(cfg).parents[1]
    need(regular(bundle) and pin(bundle.read_bytes()) == cfg["bundle_sha256"], "TRUSTED_BUNDLE")
    with ZipFile(bundle) as z:
        manifest = json.loads(z.read("bundle-manifest.json"))
        need(manifest["id"]+"@"+manifest["version"] == cfg["package_label"], "TRUSTED_PKG")
        receipt_path = base / "bundle-manifest.json"
        need(regular(receipt_path), "TRUSTED_INSTALL_RECEIPT")
        receipt = json.loads(receipt_path.read_bytes())
        need(receipt == {"status":"FILES_INSTALLED_NOT_EXECUTED","sha256":cfg["bundle_sha256"],
                         "package":manifest,"workspace_relative_path":cfg["package_label"]},
             "TRUSTED_INSTALL_RECEIPT")
        leaves = set()
        pending = [base]
        visitors = 0
        while pending:
            parent = pending.pop()
            for child in parent.iterdir():
                visitors += 1
                need(visitors <= 1024 and not child.lstat().st_file_attributes & 0x400, "TRUSTED_INSTALL_TREE")
                if child.is_dir():
                    pending.append(child)
                else:
                    need(regular(child), "TRUSTED_INSTALL_LEAF")
                    leaves.add(child.relative_to(base).as_posix())
        need(leaves == {*manifest["files"], "bundle-manifest.json"}, "TRUSTED_EXACT_FILE_SET")
        fg = {"bundle-manifest.json":pin(receipt_path.read_bytes())}
        for name, digest in manifest["files"].items():
            p = base / name
            need(regular(p) and pin(p.read_bytes()) == digest, "TRUSTED_INSTALLED_PIN")
            fg[name] = digest
        source = json.loads((base/"SOURCE-PROVENANCE.json").read_bytes())
        need(source["candidate_commit"] == cfg["source_commit"], "TRUSTED_SOURCE")
    return fg



def protected_entry(path, *, directory=False):
    try:
        flags = path.lstat().st_file_attributes
    except FileNotFoundError:
        return False
    # Never descend through, or count, a reparse object.
    return not flags & 0x400 and bool(flags & 0x10) == directory


def broker(cfg):
    need(token_sids("/user") == {cfg["broker_sid"]} and cfg["broker_sid"] != cfg["candidate_sid"]
         and elevated(), "BROKER_TOKEN")
    root = Path(cfg["protected"])
    need(root.is_dir() and not root.lstat().st_file_attributes & 0x400, "APPROVED_ROOT")
    files = installed_inputs(cfg)
    # Observer uses the pinned installed authority implementation, not a witness replacement.
    sys.path.insert(0, str(launch_path(cfg).parents[1]))
    from distillflow.local_project import LocalProjectCoordinator, LocalProjectError
    authority = LocalProjectCoordinator(root, broker_sid=cfg["broker_sid"], candidate_sid=cfg["candidate_sid"])
    send({"kind":"broker-ready","pid":os.getpid()})
    for _ in range(32):
        req = line()
        if req is None or req == {"kind":"stop"}:
            return
        if req == {"kind":"verify-install"}:
            send({"kind":"install-verified","unchanged":installed_inputs(cfg)==files})
            continue
        need(type(req) is dict and req.get("kind") in {"serve","pins","diagnose"}, "BROKER_REQUEST")
        identity = req.get("project_id")
        need(type(identity) is str and str(uuid.UUID(identity)) == identity, "BROKER_PROJECT")
        if req["kind"] == "diagnose":
            need(set(req) == {"kind","project_id"}, "DIAGNOSTIC_FIELDS")
            directory = root / identity
            root_ok = protected_entry(root, directory=True)
            project_ok = root_ok and protected_entry(directory, directory=True)
            leaves = {"guard":"protected-transition.lock","pending":"protected-pending.json",
                      "head":"protected-head.json","sqlite":"project.sqlite3"}
            send({"kind":"diagnostic","root":root_ok,"project":project_ok,
                  **{label:project_ok and protected_entry(directory / filename)
                     for label,filename in leaves.items()}})
            continue
        if req["kind"] == "pins":
            need(set(req) == {"kind","project_id"}, "PIN_FIELDS")
            directory = root / identity
            db, head = directory / "project.sqlite3", directory / "protected-head.json"
            need(all(regular(f) and 0 < f.stat().st_size < 262144 for f in (db,head)), "PIN_FILE")
            send({"kind":"pins","digest":pin(wire([pin(db.read_bytes()),pin(head.read_bytes())])),
                  "revision_store_digest":pin(db.read_bytes())})
            continue
        operation = req.get("operation")
        required = {"kind","operation","project_id","channel","expected_client_pid","expected_client_start"}
        if operation == "create":
            required.add("name")
        need(set(req) == required and operation in {"create","close","reopen"}
             and type(req["expected_client_start"]) is int and req["expected_client_start"] > 0, "SERVE_FIELDS")
        try:
            metadata = authority.serve_once(operation=operation, project_id=identity, name=req.get("name"),
                                            channel=req["channel"], expected_client_pid=req["expected_client_pid"],
                                            expected_client_start=req["expected_client_start"])
        except LocalProjectError as exc:
            reason = str(exc)
            send({"kind":"served","ok":False,"reason":reason if re.fullmatch(r"[A-Z0-9_]{1,48}", reason) else "BROKER_REFUSED"})
        else:
            need(type(metadata) is dict and set(metadata) == {"project_id","name","revision"}
                 and metadata["project_id"] == identity, "AUTHORITY_RESULT")
            send({"kind":"served","ok":True})
    raise Hold("BROKER_REQUEST_BOUND")


def main():
    try:
        cfg = json.loads(os.environ.pop("DF101_TEST_BOOT"))
        mode = sys.argv[1:]
        if mode == ["candidate"]:
            candidate(cfg)
        elif mode == ["product"]:
            product(cfg)
        elif mode == ["broker"]:
            broker(cfg)
        else:
            raise Hold("MODE")
    except Hold as exc:
        sys.stderr.write("DF101_WITNESS_HOLD:" + str(exc) + "\n")
        return 99
    except (OSError, ValueError, KeyError, TypeError, ImportError, RuntimeError) as exc:
        # Never place paths, authorization material, or request bodies in CI output.
        sys.stderr.write("DF101_WITNESS_HOLD:" + type(exc).__name__ + "\n")
        return 98
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
