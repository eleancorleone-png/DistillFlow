"""103 hosted witness: external verifier first, installed code only afterward."""
import argparse
import ctypes
import errno
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import zipfile


MANIFEST = "bundle-manifest.json"
INERT = "SOURCE-PROVENANCE.json"
BOUND = 32 * 1024 * 1024
PHASE = "BOOT"
FAULT = "UNCLASSIFIED"


class Hold(Exception):
    pass


def need(ok, label):
    if not ok:
        raise Hold(label)


def sha(raw):
    return sha256(raw).hexdigest()


def unique(pairs):
    obj = dict(pairs)
    need(len(obj) == len(pairs), "DUPLICATE_WIRE_FIELD")
    return obj


def row(raw):
    need(type(raw) is bytes and 0 < len(raw) <= 524288, "WIRE_BOUND")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
    need(type(obj) is dict, "WIRE_SHAPE")
    return obj


def reparse(info):
    return bool(getattr(info, "st_file_attributes", 0) & 0x400)


def plain(path, *, directory=False):
    st = path.lstat()
    need(not reparse(st) and (stat.S_ISDIR(st.st_mode) if directory else
         stat.S_ISREG(st.st_mode) and st.st_nlink == 1), "FIXTURE_OBJECT")
    return st


def capture(workspace):
    """Independent observational equality; ignore access-time effects of reads."""
    entries, todo = {}, [workspace]
    while todo:
        path = todo.pop()
        rel = path.relative_to(workspace).as_posix()
        st = path.lstat()
        need(len(entries) < 15000, "SNAPSHOT_MEMBERS")
        kind = stat.S_IFMT(st.st_mode)
        payload = None
        if reparse(st) or stat.S_ISLNK(st.st_mode):
            payload = "INDIRECT_NOT_FOLLOWED"
        elif stat.S_ISDIR(st.st_mode):
            todo.extend(path.iterdir())
        else:
            need(stat.S_ISREG(st.st_mode) and st.st_size <= BOUND, "SNAPSHOT_FILE")
            payload = sha(path.read_bytes())
        entries[rel] = (kind, st.st_mode, st.st_dev, st.st_ino, st.st_nlink,
                        st.st_size, st.st_mtime_ns, payload)
    return entries


def launch(tool, *argv, cwd):
    global FAULT
    result = subprocess.run([sys.executable, "-I", "-B", "-S", str(tool), *map(str,argv)],
                            cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=60)
    need(len(result.stdout) <= 524288 and len(result.stderr) <= 4096, "PROCESS_BOUND")
    FAULT = "EXIT_" + str(result.returncode) if 0 <= result.returncode <= 999 else "EXIT_OTHER"
    return result


def checkout_unavailable(probe):
    try:
        fd = os.open(probe, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    except FileNotFoundError:
        return sys.platform.startswith("linux")
    except PermissionError:
        return os.name == "nt"
    else:
        os.close(fd)
        return False


def create_workspace(root, label, a):
    work = root / label
    work.mkdir(mode=0o700)
    ready = launch(a.installer, "init-workspace", work, cwd=root)
    need(ready.returncode == 0 and not ready.stderr and row(ready.stdout) ==
         {"status":"WORKSPACE_READY"}, "WORKSPACE_INIT")
    installed = launch(a.installer, "install", a.bundle, "--sha256", a.sha256,
                       "--workspace", work, cwd=root)
    need(installed.returncode == 0 and not installed.stderr, "INSTALL_EXTERNAL")
    receipt = row(installed.stdout)
    need(receipt.get("status") == "FILES_INSTALLED_NOT_EXECUTED" and receipt.get("sha256") == a.sha256
         and receipt.get("workspace_relative_path") == a.package_label, "INSTALL_RECEIPT")
    target = work / a.package_label
    plain(target,directory=True)
    return work, target


def verify(a, work, *, pin=None, success=None, expected_reasons=()):
    global FAULT
    before = capture(work)
    r = launch(a.installer,"verify-installed",a.bundle,"--sha256",pin or a.sha256,
               "--workspace",work,cwd=a.scratch)
    need(capture(work) == before, "VERIFIER_CHANGED_WORKSPACE")
    current_reason = None
    if r.returncode == 2 and r.stdout == b"" and r.stderr:
        try:
            refused = row(r.stderr)
            code = refused.get("reason")
            if set(refused) == {"status","reason"} and refused.get("status") == "HOLD" and \
               type(code) is str and re.fullmatch(r"VERIFY_INSTALLED_[A-Z0-9_]{1,40}",code):
                current_reason = code
        except (ValueError, Hold):
            pass
    if current_reason is not None:
        FAULT = current_reason  # diagnostic only; never consulted by an assertion
    if success is not None:
        need(r.returncode == 0 and r.stderr == b"" and row(r.stdout) == success, "MATCH_EXPECTED")
    else:
        need(r.returncode == 2 and r.stdout == b"" and current_reason is not None
             and current_reason in expected_reasons, "HOLD_EXPECTED")


def old_doctor(a, work, target):
    before = capture(work)
    d = launch(target/"preview"/"launch.py","doctor",cwd=a.scratch)
    need(d.returncode == 0 and not d.stderr and row(d.stdout) ==
         {"status":"INSTALLED_SOURCE_CONSISTENT","scope":"INSTALLED_SOURCE_RECORD_ONLY"},
         "OLD_DOCTOR_CONTRAST")
    need(capture(work) == before, "DOCTOR_CHANGED_WORKSPACE")


def exercise(a):
    global PHASE
    PHASE = "HOST_SCOPE"
    need(os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         os.environ.get("GITHUB_EVENT_NAME") == "push" and
         os.environ.get("GITHUB_REF") == "refs/heads/work/v1-independent-installed-tree-verify-103" and
         os.environ.get("GITHUB_SHA") == a.candidate_commit, "HOST_SCOPE")
    need(all(re.fullmatch(r"[0-9a-f]{64}", x) for x in (a.sha256,a.installer_sha256)) and
         re.fullmatch(r"[0-9a-f]{40}", a.candidate_commit) and
         a.package_label == "distillflow-personal-cloud@0.82.0", "FIXED_INPUT")
    if os.name == "nt":
        need(ctypes.windll.shell32.IsUserAnAdmin() == 0,"ORDINARY_REQUIRED")
    else:
        need(sys.platform.startswith("linux") and os.geteuid() != 0,"ORDINARY_REQUIRED")
    need(all(path.is_absolute() for path in
         (a.installer,a.bundle,a.scratch,a.checkout_probe)) and checkout_unavailable(a.checkout_probe),
         "CHECKOUT_REACHABLE")
    plain(a.scratch,directory=True)
    if os.name != "nt":
        st = a.scratch.stat()
        need(st.st_uid == os.geteuid() and stat.S_IMODE(st.st_mode) == 0o700,"SCRATCH_PRIVATE")
    need(0 < plain(a.installer).st_size <= 262144 and sha(a.installer.read_bytes()) == a.installer_sha256
         and 0 < plain(a.bundle).st_size <= BOUND and sha(a.bundle.read_bytes()) == a.sha256,
         "STAGED_PINS")
    PHASE = "EXTERNAL_EXPECTATION"
    with zipfile.ZipFile(a.bundle) as z:
        expected = row(z.read(MANIFEST))
        member_files = set(expected["files"])
        need(INERT in member_files and len(member_files) <= 1024 and set(z.namelist()) ==
             member_files | {MANIFEST}, "ARCHIVE_FILE_SET")
        need(row(z.read(INERT)).get("candidate_commit") == a.candidate_commit, "ARCHIVE_PROVENANCE")
    need(expected["id"]+"@"+expected["version"] == a.package_label,"ARCHIVE_LABEL")
    dirs = set()
    for name in member_files:
        dirs.update(p.as_posix() for p in PurePosixPath(name).parents if p != PurePosixPath("."))
    match = {"status":"INSTALLED_TREE_MATCH","scope":"PINNED_PACKAGE_TREE_AT_CHECK_TIME",
             "sha256":a.sha256,"workspace_relative_path":a.package_label,
             "file_count":len(member_files)+1,"directory_count":len(dirs)}

    PHASE = "FIRST_EXTERNAL_MATCH"
    work,target = create_workspace(a.scratch,"a",a)
    need(a.installer.parent != target and target not in a.installer.parents,"INDEPENDENT_INSTALLER")
    verify(a,work,success=match)
    PHASE = "FIRST_AUTHORIZED_TARGET_DOCTOR"
    old_doctor(a,work,target)

    PHASE = "BAD_PACKAGE_PIN"
    other_pin = ("0" if a.sha256[0] != "0" else "1") + a.sha256[1:]
    verify(a,work,pin=other_pin,expected_reasons=("VERIFY_INSTALLED_ARCHIVE",))

    PHASE = "EXTRA_CONTRAST"
    work,target = create_workspace(a.scratch,"b",a)
    verify(a,work,success=match)
    with (target/"INERT_DF103_TEST.txt").open("xb") as f:
        f.write(b"nondispatching synthetic witness")
    verify(a,work,expected_reasons=("VERIFY_INSTALLED_TREE",))
    old_doctor(a,work,target)

    PHASE = "MISSING_INERT_FILE"
    work,target = create_workspace(a.scratch,"c",a)
    (target/INERT).unlink()
    verify(a,work,expected_reasons=("VERIFY_INSTALLED_TREE",))

    PHASE = "CHANGED_INERT_FILE"
    work,target = create_workspace(a.scratch,"d",a)
    inert = target/INERT
    original = inert.read_bytes()
    need(len(original) > 0 and original[:1] == b"{","INERT_FIXTURE")
    inert.write_bytes(b"[" + original[1:])
    verify(a,work,expected_reasons=("VERIFY_INSTALLED_CONTENT",))

    PHASE = "CHANGED_RECEIPT"
    work,target = create_workspace(a.scratch,"e",a)
    receipt = target/MANIFEST
    old_receipt = row(receipt.read_bytes())
    old_receipt["sha256"] = other_pin
    receipt.write_bytes(json.dumps(old_receipt,sort_keys=True).encode("ascii"))
    verify(a,work,expected_reasons=("VERIFY_INSTALLED_RECEIPT",))

    PHASE = "HARDLINK_REFUSAL"
    work,target = create_workspace(a.scratch,"f",a)
    source = a.scratch/"inert.bin"
    source.write_bytes(original)
    (target/INERT).unlink()
    os.link(source,target/INERT)
    need((target/INERT).lstat().st_nlink > 1,"HARDLINK_NOT_OBSERVED")
    verify(a,work,expected_reasons=("VERIFY_INSTALLED_OBJECT",))
    need(source.read_bytes() == original,"HARDLINK_SOURCE_CHANGED")

    PHASE = "SYMLINK_REFUSAL"
    work,target = create_workspace(a.scratch,"g",a)
    inert = target/INERT
    inert.unlink()
    supported = True
    try:
        os.symlink(source,inert)
    except (OSError,NotImplementedError) as exc:
        if os.name != "nt" or not (getattr(exc,"winerror",None) in (5,50,1314)
                                    or getattr(exc,"errno",None) == errno.ENOSYS
                                    or isinstance(exc,NotImplementedError)):
            raise
        supported = False
    if supported:
        need(stat.S_ISLNK(inert.lstat().st_mode) or reparse(inert.lstat()),"SYMLINK_NOT_OBSERVED")
        verify(a,work,expected_reasons=("VERIFY_INSTALLED_OBJECT",))
        need(source.read_bytes() == original,"SYMLINK_SOURCE_CHANGED")

    PHASE = "FINAL_PINS"
    need(checkout_unavailable(a.checkout_probe) and sha(a.installer.read_bytes()) == a.installer_sha256
         and sha(a.bundle.read_bytes()) == a.sha256,"FINAL_PINS")
    return {"status":"DF103_INSTALLED_TREE_WITNESS_PASS","source_free":True,"ordinary":True,
            "external_verifier_before_target_code":True,"bad_package_pin_denied":True,
            "extra_denied_doctor_pass":True,"missing_denied":True,"changed_content_denied":True,
            "changed_receipt_denied":True,"hardlink_denied":True,
            "symlink":"DENIED" if supported else "NOT_SUPPORTED_BY_RUNNER_TOKEN",
            "workspace_observed_unchanged":True,"file_count":match["file_count"],
            "directory_count":match["directory_count"],"bundle_sha256":a.sha256,
            "installer_sha256":a.installer_sha256}


def main():
    p=argparse.ArgumentParser(allow_abbrev=False)
    for name in ("installer","bundle","scratch","checkout-probe"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("sha256","installer-sha256","package-label","candidate-commit"):
        p.add_argument("--"+name,required=True)
    a=p.parse_args()
    try:
        proof = exercise(a)
    except (Hold,OSError,ValueError,KeyError,TypeError,RuntimeError,subprocess.SubprocessError,zipfile.BadZipFile) as e:
        detail = str(e) if isinstance(e,Hold) else type(e).__name__
        code = getattr(e,"winerror",None) or getattr(e,"errno",None) or 0
        print(f"DF103_HOLD:{PHASE}:{detail}:{FAULT}:{code:d}",file=sys.stderr)
        return 2
    print(json.dumps(proof,sort_keys=True,separators=(",",":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
