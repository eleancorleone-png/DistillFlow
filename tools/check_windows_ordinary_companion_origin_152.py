"""Windows-hosted non-admin installation-origin witness, never executes package files."""
import argparse
import csv
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys


LABEL = "distillflow-companion-candidate@0.1.0"
POISON = b"raise RuntimeError('DF152 fixture must never execute')\n"
MEMBER = Path("payload") / "reader.py"
MATCH = "PINNED_COMPANION_ORIGIN_MATCH"


def check(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def build(output):
    # Only the trusted parent invokes this mode and compares to a literal workflow pin.
    import bundle_installer as bi
    source = output.parent / "source"
    source.mkdir()
    (source / MEMBER.parent).mkdir()
    (source / MEMBER).write_bytes(POISON)
    bi.pack(source, output, "distillflow-companion-candidate", "0.1.0")


def witness(a):
    import ctypes
    import bundle_installer as bi

    check(os.name == "nt" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
          and os.environ.get("GITHUB_ACTIONS") == "true"
          and os.environ.get("GITHUB_REPOSITORY") == "eleancorleone-png/DistillFlow",
          "HOST")
    system = Path(os.environ["SystemRoot"]) / "System32"
    who = subprocess.run([str(system / "whoami.exe"), "/user", "/fo", "csv", "/nh"],
                         check=True, capture_output=True, text=True, timeout=10)
    rows = list(csv.reader(who.stdout.splitlines()))
    check(len(rows) == 1 and len(rows[0]) == 2 and rows[0][1] == a.sid
          and ctypes.windll.shell32.IsUserAnAdmin() == 0, "ORDINARY_TOKEN")
    check(not os.path.lexists(a.checkout_probe), "CHECKOUT_VISIBLE")
    archive = Path(os.path.abspath(a.archive))
    raw = archive.read_bytes()
    check(sha256(raw).hexdigest() == a.pin, "TRUSTED_PACKAGE_PIN")

    ws = Path.cwd() / "selected-workspace"
    ws.mkdir()
    bi.consent_workspace(ws, initialize=True)
    record = bi.install(ws, raw, a.pin)
    check(record["workspace_relative_path"] == LABEL, "INSTALL_LABEL")
    root = ws / LABEL
    tree = bi._ReadOnlyTree()
    check(tree.windows, "WINDOWS_TREE")
    def held_identity():
        with tree.absolute_parent(ws) as (pinned_ws, ancestor):
            with tree.directory(pinned_ws, ancestor) as (view, _):
                with tree.directory(root, view) as (_, held):
                    return held.st_dev, held.st_ino

    identity = held_identity()

    def verdict(**kw):
        args = dict(approved_workspace=ws, approved_label=LABEL,
                    approved_identity=identity, claimed_root=root,
                    archive=archive, package_sha256=a.pin)
        return bi.verify_installed_companion_origin(**(args | kw))

    def snapshot(path):
        return {p.relative_to(path).as_posix(): p.read_bytes()
                for p in path.rglob("*") if p.is_file()}

    before = snapshot(root)
    results = {"ordinary_sid": True}
    check(before.get(MEMBER.as_posix()) == POISON, "INERT_MEMBER")
    check(verdict() == MATCH, "APPROVED_READ")
    results["approved_read"] = "MATCH"
    check(verdict(package_sha256="0" * 64) == "HOLD", "WRONG_PIN")
    results["wrong_pin"] = "HOLD"
    clone = Path.cwd() / "other-root"
    shutil.copytree(root, clone)
    check(clone.parent != root.parent and clone.name != root.name
          and snapshot(clone) == before, "CROSS_ROOT_FIXTURE")
    check(verdict(claimed_root=clone) == "HOLD", "CROSS_ROOT")
    results["cross_root"] = "HOLD"
    retired = ws / "retired-original"
    root.rename(retired)
    try:
        shutil.copytree(retired, root)
        check(held_identity() != identity, "REPLACEMENT_ID")
        check(snapshot(root) == before, "REPLACEMENT_BYTES")
        check(verdict() == "HOLD", "SAME_LABEL_REPLACEMENT")
    finally:
        if root.exists():
            shutil.rmtree(root)
        retired.rename(root)

    results["same_label_replacement"] = "HOLD"
    check(held_identity() == identity, "BEFORE_AMEND_ID")
    member = root / MEMBER
    member.write_bytes(b"# DF152 changed fixture\n")
    try:
        check(held_identity() == identity, "DURING_AMEND_ID")
        check(verdict() == "HOLD", "AMENDED_MEMBER")
    finally:
        member.write_bytes(POISON)
    check(held_identity() == identity, "AFTER_AMEND_ID")
    results["amended_member"] = "HOLD"

    # A true native junction as a member directory. It points to an inert,
    # same-bytes fixture and is removed non-recursively even on assertion failure.
    payload = root / MEMBER.parent
    saved_payload = Path.cwd() / "retired-payload"
    check(held_identity() == identity, "BEFORE_REPARSE_ID")
    payload.rename(saved_payload)
    junction_error = None
    try:
        cmd = str(system / "cmd.exe")
        try:
            made = subprocess.run([cmd, "/d", "/c", "mklink", "/J", "payload",
                                   str(saved_payload)], cwd=root,
                                  capture_output=True, timeout=10)
        except subprocess.TimeoutExpired:
            junction_error = {"category": "PROCESS_TIMEOUT", "code": None}
        except OSError as error:
            junction_error = {"category": "PROCESS_START", "code": error.winerror}
        else:
            if made.returncode != 0:
                junction_error = {"category": "NATIVE_PROCESS_EXIT",
                                  "code": made.returncode}
        if junction_error is None:
            check(payload.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
                  and payload.resolve(strict=True) == saved_payload
                  and member.read_bytes() == POISON, "NATIVE_REPARSE_NOT_OBSERVED")
            check(held_identity() == identity, "DURING_REPARSE_ID")
            check(verdict() == "HOLD", "REPARSE_MEMBER")
    finally:
        if os.path.lexists(payload):
            # No recursion and no removal of an unexpected object/target.
            check(payload.lstat().st_reparse_tag == 0xA0000003
                  and payload.resolve(strict=True) == saved_payload, "UNSAFE_JUNCTION_CLEANUP")
            os.rmdir(payload)
            check(not os.path.lexists(payload) and saved_payload.is_dir(), "JUNCTION_CLEANUP")
        saved_payload.rename(payload)
    check(held_identity() == identity, "AFTER_REPARSE_ID")
    check(snapshot(root) == before and verdict() == MATCH, "RESTORED_APPROVED_READ")
    results.update(restored_read="MATCH", unchanged_bytes=True)
    if junction_error is None:
        results.update(native_junction="HOLD", overall="PASS")
        code = 0
    else:
        results.update(native_junction="NOT_RUN", native_junction_error=junction_error,
                       overall="HOLD")
        code = 75
    print("DF152_CASES " + json.dumps(results, sort_keys=True))
    return code


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--build", type=Path)
    p.add_argument("--archive", type=Path)
    p.add_argument("--pin")
    p.add_argument("--sid")
    p.add_argument("--checkout-probe", type=Path)
    a = p.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if a.build is not None:
        build(a.build)
    else:
        return witness(a)


if __name__ == "__main__":
    sys.exit(main())
