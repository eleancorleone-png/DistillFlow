"""155 hosted witness: explicit source/digest; known inner bytes; no release."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZIP_STORED, ZipFile

REPO = Path(__file__).resolve().parents[1]
BASE = "7319df5b4c7e1b748871d5172de7f6ba4e1ac025"
CANDIDATE = "f093d91864749e90d5b3dc18db8f66a81e12070f"
INNER = "c899fde598dcc5609d60ea62f9f678e90ed095da08be097f3aa9f86ab3761982"
INSTALLER = "792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32"
LEGACY = "6233f43079b21cabab3c4b70ca3216252776df4848cfea5ac1b263fa2daec3ba"
LABEL = "distillflow-personal-cloud@0.91.0"
FILES = {"INSTALL.md": 65536, "bundle_installer.py": 262144,
         "distillflow-product.zip": 32 * 1024 * 1024, "kit-manifest.json": 65536}


def need(ok, tag):
    if not ok:
        raise RuntimeError(tag)


def digest(raw):
    return sha256(raw).hexdigest()


def run(cwd, script, *args):
    return subprocess.run([sys.executable, "-I", "-B", "-S", str(script), *map(str, args)],
                          cwd=cwd, capture_output=True, text=True, timeout=45)


def json_ok(result, tag):
    need(result.returncode == 0 and result.stderr == "", tag)
    return json.loads(result.stdout)


def build(target, source, *opts):
    return subprocess.run([sys.executable, "-B", "-S",
                           str(REPO / "tools/build_personal_cloud_install_kit.py"),
                           "--candidate-commit", CANDIDATE, "--kit-source-commit", source,
                           "--output", str(target), *opts],
                          cwd=REPO, capture_output=True, text=True, timeout=45)


def member_bytes(raw, outer):
    need(len(raw) <= 34 * 1024 * 1024 and digest(raw) == outer, "OUTER")
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        need(len(entries) == 4 and {e.filename for e in entries} == FILES.keys(), "MEMBERS")
        for e in entries:
            need(e.orig_filename == e.filename and not e.is_dir() and
                 0 < e.file_size <= FILES[e.filename] and e.compress_type == ZIP_STORED
                 and e.create_system == 3 and e.external_attr == 0o100644 << 16,
                 "MEMBER_METADATA")
        return {e.filename: archive.read(e) for e in entries}


def smoke(files, directory):
    need(sys.platform.startswith("linux") and os.geteuid() != 0, "ORDINARY_LINUX")
    staging = directory / "isolated-stage"
    workspace = directory / "deliberately-selected-private-workspace"
    staging.mkdir()
    workspace.mkdir()
    for name, raw in files.items():
        with (staging / name).open("xb") as stream:
            need(stream.write(raw) == len(raw), "STAGE")
    tool = staging / "bundle_installer.py"
    inner = staging / "distillflow-product.zip"
    need(json_ok(run(staging, tool, "init-workspace", workspace), "INIT") ==
         {"status": "WORKSPACE_READY"}, "INIT_RECEIPT")
    args = (inner, "--sha256", INNER, "--workspace", workspace)
    installed = json_ok(run(staging, tool, "install", *args), "INSTALL")
    need(installed["status"] == "FILES_INSTALLED_NOT_EXECUTED" and
         installed["workspace_relative_path"] == LABEL and installed["sha256"] == INNER, "INSTALL_RECEIPT")
    verified = json_ok(run(staging, tool, "verify-installed", *args), "VERIFY")
    need(verified["status"] == "INSTALLED_TREE_MATCH" and verified["sha256"] == INNER and
         verified["scope"] == "PINNED_PACKAGE_TREE_AT_CHECK_TIME" and
         verified["workspace_relative_path"] == LABEL and "next_action" not in verified, "VERIFY_RECEIPT")

    def snapshot():
        return {p.relative_to(workspace).as_posix(): digest(p.read_bytes())
                for p in workspace.rglob("*") if p.is_file()}

    before = snapshot()
    hold = run(staging, tool, "verify-installed", inner, "--sha256", "0" * 64, "--workspace", workspace)
    need(hold.returncode == 2 and hold.stdout == "" and len(hold.stderr.splitlines()) == 1 and
         json.loads(hold.stderr) == {"status": "HOLD", "reason": "VERIFY_INSTALLED_ARCHIVE",
                                     "next_action": "CHECK_ARCHIVE_AND_INDEPENDENT_PIN"} and
         str(directory) not in hold.stderr and snapshot() == before, "SAFE_HOLD")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--kit-source", required=True)
    p.add_argument("--linux-smoke", action="store_true")
    p.add_argument("--expected-outer")
    p.add_argument("--workflow-output", type=Path)
    a = p.parse_args()
    need(re.fullmatch(r"[a-f0-9]{40}", a.kit_source), "KIT_SOURCE")
    with tempfile.TemporaryDirectory(prefix="df155-") as tmp:
        directory = Path(tmp).resolve()
        need(REPO not in directory.parents, "SOURCE_ISOLATION")
        invalid = directory / "should-stay-absent.zip"
        denied = build(invalid, a.kit_source, "--kit-source-installer-sha256", "0" * 64)
        need(denied.returncode == 2 and denied.stdout == "" and not invalid.exists() and
             json.loads(denied.stderr) == {"status": "HOLD",
                                           "reason": "kit-source installer does not match independent SHA-256"}, "WRONG_PIN")
        target = directory / "kit.zip"
        report = json_ok(build(target, a.kit_source, "--kit-source-installer-sha256", INSTALLER), "BUILD")
        outer = report["outer_sha256"]
        need(re.fullmatch(r"[a-f0-9]{64}", outer) and report["status"] == "PACKED_OFFLINE_INSTALL_KIT" and
             report["candidate_commit"] == CANDIDATE and report["kit_source_commit"] == a.kit_source and
             report["installer_source_commit"] == a.kit_source and report["package_label"] == LABEL and
             report["inner_sha256"] == INNER and report["installer_sha256"] == INSTALLER, "PROVENANCE")
        if a.expected_outer is not None:
            need(a.expected_outer == outer, "CROSS_PLATFORM_OUTER_MISMATCH")
        raw = target.read_bytes()
        need(len(raw) == report["bytes"], "OUTER_SIZE")
        files = member_bytes(raw, outer)
        need(digest(files["distillflow-product.zip"]) == INNER and
             digest(files["bundle_installer.py"]) == INSTALLER, "FIXED_MEMBER_BYTES")
        manifest = json.loads(files["kit-manifest.json"])
        need(manifest == dict(schema="DF-PERSONAL-CLOUD-INSTALL-KIT/1", candidate_commit=CANDIDATE,
                              candidate_tree=report["candidate_tree"], package_label=LABEL,
                              inner_sha256=INNER, kit_source_commit=a.kit_source,
                              members={k: {"bytes": len(v), "sha256": digest(v)}
                                       for k, v in files.items() if k != "kit-manifest.json"}), "LEGACY_MANIFEST")
        if a.linux_smoke:
            legacy = directory / "legacy.zip"
            old_report = json_ok(build(legacy, a.kit_source), "LEGACY_DEFAULT_BUILD")
            old_members = member_bytes(legacy.read_bytes(), old_report["outer_sha256"])
            need("installer_source_commit" not in old_report and old_report["installer_sha256"] == LEGACY and
                 old_members["INSTALL.md"] == files["INSTALL.md"] and
                 old_members["distillflow-product.zip"] == files["distillflow-product.zip"] and
                 digest(old_members["bundle_installer.py"]) == LEGACY, "LEGACY_DEFAULT_STAYS_OLD")
            smoke(files, directory)
        print("DF155_FIXED_KIT " + json.dumps(report | {"linux_ordinary_smoke": a.linux_smoke}, sort_keys=True))
    need(not directory.exists(), "CLEANUP")
    if a.workflow_output:
        with a.workflow_output.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(f"outer={outer}\n")


if __name__ == "__main__":
    main()
