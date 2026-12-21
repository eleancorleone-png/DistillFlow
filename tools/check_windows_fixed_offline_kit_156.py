"""Bounded candidate witness, not an installer or an installed product launcher."""
import argparse
import csv
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from zipfile import ZIP_STORED, ZipFile

OUTER = "04543f78ac650a00dc8056acf060e04cee19711e6d60bbc3e7e9ee41a2eb07d2"
INNER = "c899fde598dcc5609d60ea62f9f678e90ed095da08be097f3aa9f86ab3761982"
INSTALLER = "792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32"
SOURCE = "2362e66fe5c25f3588e8526fc28c45a7cdd37c5e"
PRODUCT = "f093d91864749e90d5b3dc18db8f66a81e12070f"
SIZE = 1_290_367
LABEL = "distillflow-personal-cloud@0.91.0"
LIMITS = {"INSTALL.md": 65536, "bundle_installer.py": 262144,
          "distillflow-product.zip": 32 * 1024 * 1024, "kit-manifest.json": 65536}


def need(ok, code):
    if not ok:
        raise RuntimeError(code)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(tool, *args):
    return subprocess.run([sys.executable, "-I", "-B", "-S", str(tool), *map(str, args)],
                          cwd=tool.parent, capture_output=True, text=True, timeout=25)


def expect_ok(result, code):
    need(result.returncode == 0 and not result.stderr and len(result.stdout.splitlines()) == 1, code)
    return json.loads(result.stdout)


def confirm_sid(sid):
    import ctypes
    system = Path(os.environ["SystemRoot"]) / "System32"
    result = subprocess.run([str(system / "whoami.exe"), "/user", "/fo", "csv", "/nh"],
                            capture_output=True, text=True, timeout=8)
    row = list(csv.reader(result.stdout.splitlines()))
    need(result.returncode == 0 and result.stderr == "" and len(row) == 1 and len(row[0]) == 2
         and row[0][1] == sid and ctypes.windll.shell32.IsUserAnAdmin() == 0, "ORDINARY_SID")


def local_snapshot(root):
    records = {}
    for path in root.rglob("*"):
        st = path.lstat()
        need(not getattr(st, "st_file_attributes", 0) & 1024, "SNAPSHOT_REPARSE")
        kind = "dir" if stat.S_ISDIR(st.st_mode) else "file"
        if kind == "file":
            need(stat.S_ISREG(st.st_mode) and st.st_size <= 16 * 1024 * 1024, "SNAPSHOT_FILE")
        records[path.relative_to(root).as_posix()] = (kind, st.st_mode, st.st_ino, st.st_size,
            st.st_mtime_ns, st.st_ctime_ns, sha(path.read_bytes()) if kind == "file" else None)
    return records


def kit_witness(kit, scratch, *, exact183=False):
    size, outer, inner_pin, source, product = (
        (1353852, "a45673687e37a33e1294813ce5c9a2a34a26df2e0c62180c17624936d007db2d",
         "b8b37aa385d9e72eb6c2cd93da574eee39d87ed1ef86d1e436784f3484aa1ec7",
         "69ca43fe87f10f2d996e6646040c741177116f1d", "f6351277ddf4ecf84cae634e133d237a1de50cf2")
        if exact183 else (SIZE, OUTER, INNER, SOURCE, PRODUCT))
    with kit.open("rb") as stream:
        raw = stream.read(size + 1)
    need(len(raw) == size and sha(raw) == outer, "OUTER")
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == 4 and {e.filename for e in entries} == LIMITS.keys(), "MEMBERS")
        files = {}
        for entry in entries:
            need(entry.orig_filename == entry.filename and not entry.is_dir() and
                 0 < entry.file_size <= LIMITS[entry.filename] and entry.create_system == 3 and
                 entry.external_attr == (0o100644 << 16) and entry.compress_type == ZIP_STORED, "MEMBER_TYPE")
            files[entry.filename] = archive.read(entry)
    need(sha(files["distillflow-product.zip"]) == inner_pin and
         sha(files["bundle_installer.py"]) == INSTALLER, "MEMBER_PINS")
    manifest = json.loads(files["kit-manifest.json"])
    need(manifest["candidate_commit"] == product and manifest["kit_source_commit"] == source and
         manifest["inner_sha256"] == inner_pin and manifest["package_label"] == LABEL, "KIT_PROVENANCE")

    staging = scratch / "staged"
    workspace = scratch / "workspace"
    staging.mkdir()
    workspace.mkdir()
    for name, data in files.items():
        with (staging / name).open("xb") as stream:
            need(stream.write(data) == len(data), "EXTRACT_WRITE")
    tool, inner = staging / "bundle_installer.py", staging / "distillflow-product.zip"
    need(sha(tool.read_bytes()) == INSTALLER and sha(inner.read_bytes()) == inner_pin, "STAGED_PINS")
    if exact183:
        archive_verified = expect_ok(run(tool, "verify", inner, "--sha256", inner_pin), "VERIFY_ARCHIVE")
        need(archive_verified["status"] == "VERIFIED_NOT_INSTALLED", "VERIFY_ARCHIVE")
    initialized = expect_ok(run(tool, "init-workspace", workspace), "INIT")
    need(initialized == {"status": "WORKSPACE_READY"}, "INIT_RECEIPT")
    args = (inner, "--sha256", inner_pin, "--workspace", workspace)
    installed = expect_ok(run(tool, "install", *args), "INSTALL")
    need(installed["status"] == "FILES_INSTALLED_NOT_EXECUTED" and
         installed["workspace_relative_path"] == LABEL and installed["sha256"] == inner_pin, "INSTALL_RECEIPT")
    verified = expect_ok(run(tool, "verify-installed", *args), "VERIFY")
    need(verified["status"] == "INSTALLED_TREE_MATCH" and verified["scope"] == "PINNED_PACKAGE_TREE_AT_CHECK_TIME"
         and verified["sha256"] == inner_pin and verified["workspace_relative_path"] == LABEL and
         "next_action" not in verified, "VERIFY_RECEIPT")
    before = local_snapshot(workspace)
    if exact183:
        launch = workspace / LABEL / "preview" / "launch.py"
        diagnosis = expect_ok(run(launch, "doctor"), "DOCTOR")
        need(diagnosis == {"status":"INSTALLED_SOURCE_CONSISTENT","scope":"INSTALLED_SOURCE_RECORD_ONLY"}
             and before == local_snapshot(workspace) and sha(inner.read_bytes()) == inner_pin
             and sha(tool.read_bytes()) == INSTALLER, "DOCTOR_NO_WRITE")
        return dict(outer_sha256=outer, inner_sha256=inner_pin, installer_sha256=INSTALLER, members=4,
                    install_status=installed["status"], verify_status=verified["status"],
                    verify_scope=verified["scope"], installed_doctor=diagnosis["status"],
                    installed_doctor_no_write=True)
    result = run(tool, "verify-installed", inner, "--sha256", "0" * 64, "--workspace", workspace)
    expected = {"status": "HOLD", "reason": "VERIFY_INSTALLED_ARCHIVE",
                "next_action": "CHECK_ARCHIVE_AND_INDEPENDENT_PIN"}
    need(result.returncode == 2 and result.stdout == "" and len(result.stderr.splitlines()) == 1
         and json.loads(result.stderr) == expected and before == local_snapshot(workspace)
         and sha(inner.read_bytes()) == inner_pin and sha(tool.read_bytes()) == INSTALLER, "WRONG_PIN")
    return dict(outer_sha256=outer, inner_sha256=inner_pin, installer_sha256=INSTALLER, members=4,
                init_status=initialized["status"], install_status=installed["status"],
                verify_status=verified["status"], verify_scope=verified["scope"],
                wrong_pin_exit=result.returncode, wrong_pin=expected, wrong_pin_no_write=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--sid", required=True)
    parser.add_argument("--checkout-probe", type=Path, required=True)
    parser.add_argument("--worker", action="store_true")
    a = parser.parse_args()
    ref = os.environ.get("GITHUB_REF")
    exact183 = ref == "refs/heads/work/w14-final-outer-kit-ordinary-install-183"
    tag = "DF183" if exact183 else "DF156"
    need(os.name == "nt" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted" and
         os.environ.get("GITHUB_ACTIONS") == "true" and
         os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow" and
         (exact183 or ref == "refs/heads/work/w14-ordinary-windows-fixed-offline-kit-156"), "HOST")
    need(a.scratch.is_absolute(), "SOURCE_ISOLATION")
    if exact183:
        try:
            with a.checkout_probe.open("rb"):
                raise RuntimeError("SOURCE_UNEXPECTED_ACCESS")
        except PermissionError:
            pass
    else:
        need(not os.path.lexists(a.checkout_probe), "SOURCE_ISOLATION")
    here = Path(__file__).resolve().parent
    receipt = a.scratch / "witness-receipt.json"
    if a.worker:
        confirm_sid(a.sid)
        try:
            row = kit_witness(here / "kit.zip", a.scratch, exact183=exact183)
        except Exception as error:
            # Preserve the failing phase independently of child console inheritance.
            why = str(error)
            known = {"OUTER", "MEMBERS", "MEMBER_TYPE", "MEMBER_PINS", "KIT_PROVENANCE",
                     "EXTRACT_WRITE", "STAGED_PINS", "INIT", "INIT_RECEIPT", "INSTALL",
                     "INSTALL_RECEIPT", "VERIFY", "VERIFY_RECEIPT", "SNAPSHOT_REPARSE",
                     "SNAPSHOT_FILE", "WRONG_PIN", "VERIFY_ARCHIVE", "DOCTOR", "DOCTOR_NO_WRITE"}
            with receipt.open("x", encoding="ascii") as stream:
                json.dump({"hold": why if why in known else "WORKER_UNKNOWN"}, stream)
            return 74
        with receipt.open("x", encoding="ascii") as stream:
            json.dump(row, stream, sort_keys=True)
        return 0

    sys.path.insert(0, str(here))
    from private_job import supervise

    code, total, active = supervise(Path(__file__).resolve(), [*sys.argv[1:], "--worker"], 100,
                                    dict(os.environ), require_natural_zero=True)
    need(receipt.is_file() and receipt.stat().st_size <= 4096, "WORKER_RECEIPT")
    row = json.loads(receipt.read_text(encoding="ascii"))
    if code != 0:
        need("hold" not in row, row.get("hold", "WORKER_EXIT"))
        raise RuntimeError("WORKER_EXIT")
    positive = "installed_doctor_no_write" if exact183 else "wrong_pin_no_write"
    need(total >= 6 and active == 0 and row.get(positive) is True, "JOB")
    row.update(status=("PASS_EXACT_OUTER_ORDINARY_INSTALLED_DOCTOR" if exact183 else
                       "PASS_FIXED_KIT_ORDINARY_WINDOWS_OBSERVED"),
               ordinary_sid=True, worker_exit=code, native_job_total=total,
               natural_active_zero=True, active_after_cleanup=active)
    if exact183:
        row["protected_tool_probe_denied"] = True
    print(tag + "_CASES " + json.dumps(row, sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        import re
        tag = str(error)
        prefix = ("DF183" if os.environ.get("GITHUB_REF") == "refs/heads/work/w14-final-outer-kit-ordinary-install-183"
                  else "DF156")
        print(prefix + "_HOLD:" + (tag if re.fullmatch("[A-Z0-9_]{1,60}", tag) else "UNKNOWN"),
              file=sys.stderr)
        sys.exit(74)
