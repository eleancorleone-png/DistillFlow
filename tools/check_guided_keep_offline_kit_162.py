"""Build and check a private four-member candidate. Never install or run it."""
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
CANDIDATE = "3650d39bcc03ea83a9cf5e76a0f655c6d1a627ab"
TREE = "dacb274798b3ec4056aad138918d3b955487abb0"
INNER = "2f3caa3baccdfa53dc0bf386f3e41b0b63f75265b97e45053dae34daa4ab3309"
INSTALLER = "792a3b7ab82e3d42f7c81b57c2a135f55a38cd9f21c55b578aee0a7122cace32"
GUIDE = "79143170f1dc91caa267ec29cb6109d0960e371b019849bd7434938528e169f8"
LEGACY = "f093d91864749e90d5b3dc18db8f66a81e12070f"
LABEL = "distillflow-personal-cloud@0.91.0"
LIMITS = {"INSTALL.md": 65536, "bundle_installer.py": 262144,
          "distillflow-product.zip": 32 * 1024 * 1024, "kit-manifest.json": 65536}


def need(ok, phase):
    if not ok:
        raise RuntimeError(phase)


def digest(raw):
    return sha256(raw).hexdigest()


def build(output, source, candidate=CANDIDATE):
    return subprocess.run([sys.executable, "-B", "-S", str(REPO / "tools/build_personal_cloud_install_kit.py"),
                           "--output", str(output), "--candidate-commit", candidate,
                           "--kit-source-commit", source, "--kit-source-installer-sha256", INSTALLER,
                           "--guided-keep-guide"], cwd=REPO, stdin=subprocess.DEVNULL,
                          capture_output=True, check=False, timeout=60)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--kit-source", required=True)
    p.add_argument("--expected-outer")
    p.add_argument("--workflow-output", type=Path)
    a = p.parse_args()
    need(re.fullmatch("[a-f0-9]{40}", a.kit_source), "SOURCE")
    with tempfile.TemporaryDirectory(prefix="df162-") as tmp:
        root = Path(tmp).resolve()
        need(REPO not in root.parents, "ISOLATED")
        absent = root / "refused.zip"
        rejected = build(absent, a.kit_source, LEGACY)
        need(rejected.returncode == 2 and rejected.stdout == b"" and not absent.exists() and
             json.loads(rejected.stderr) == {"status":"HOLD",
                     "reason":"guided keep guide requires the exact approved candidate and installer pin"}, "LEGACY_PAIR_REFUSED")
        target = root / "candidate.zip"
        built = build(target, a.kit_source)
        need(built.returncode == 0 and built.stderr == b"", "ASSEMBLY")
        row = json.loads(built.stdout)
        outer = row["outer_sha256"]
        raw = target.read_bytes()
        need(len(raw) <= 34 * 1024 * 1024 and len(raw) == row["bytes"] and digest(raw) == outer and
             (a.expected_outer is None or a.expected_outer == outer), "OUTER")
        need(row["status"] == "PACKED_OFFLINE_INSTALL_KIT" and row["candidate_commit"] == CANDIDATE and
             row["candidate_tree"] == TREE and row["inner_sha256"] == INNER and row["installer_sha256"] == INSTALLER and
             row["kit_source_commit"] == a.kit_source == row["installer_source_commit"] and
             row["guide_variant"] == "GUIDED_KEEP_159_CANDIDATE" and row["package_label"] == LABEL, "BUILD_RECEIPT")
        with ZipFile(BytesIO(raw)) as kit:
            entries = kit.infolist()
            need(len(entries) == 4 and {e.filename for e in entries} == LIMITS.keys() and not kit.comment, "MEMBERS")
            need(all(e.orig_filename == e.filename and not e.is_dir() and 0 < e.file_size <= LIMITS[e.filename]
                     and e.compress_type == ZIP_STORED and e.create_system == 3 and
                     e.external_attr == 0o100644 << 16 for e in entries), "MEMBER_TYPES")
            files = {e.filename: kit.read(e) for e in entries}
        need(len(files["distillflow-product.zip"]) == 1280201 and digest(files["distillflow-product.zip"]) == INNER and
             digest(files["bundle_installer.py"]) == INSTALLER and digest(files["INSTALL.md"]) == GUIDE, "MEMBER_PINS")
        need(json.loads(files["kit-manifest.json"]) ==
             dict(schema="DF-PERSONAL-CLOUD-INSTALL-KIT/1", candidate_commit=CANDIDATE, candidate_tree=TREE,
                  package_label=LABEL, inner_sha256=INNER, kit_source_commit=a.kit_source,
                  members={k: {"bytes":len(v), "sha256":digest(v)} for k,v in files.items()
                           if k != "kit-manifest.json"}), "MANIFEST")
        guide = files["INSTALL.md"]
        need(all(marker in guide for marker in (CANDIDATE.encode(), INNER.encode(), INSTALLER.encode(),
                   b"local-verify-result retain-current", b"CONFIRM KEEP", b"--resume-status --expected-binding-sha256"))
             and LEGACY.encode() not in guide, "GUIDE_DECLARATION")
        stage = root / "isolated"
        stage.mkdir()
        for member in ("bundle_installer.py", "distillflow-product.zip"):
            with (stage / member).open("xb") as stream:
                stream.write(files[member])
        actual = subprocess.run([sys.executable, "-I", "-B", "-S", str(stage / "bundle_installer.py"),
                                 "verify", str(stage / "distillflow-product.zip"), "--sha256", INNER],
                                cwd=stage, stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        need(actual.returncode == 0 and actual.stderr == b"", "STANDALONE_VERIFY")
        receipt = json.loads(actual.stdout)
        need(receipt["status"] == "VERIFIED_NOT_INSTALLED" and receipt["package"]["id"] == "distillflow-personal-cloud"
             and receipt["package"]["version"] == "0.91.0" and len(receipt["package"]["files"]) == 102
             and set(p.name for p in stage.iterdir()) == {"bundle_installer.py","distillflow-product.zip"}, "NO_INSTALL")
    need(not root.exists(), "TEMP_CLEANUP")
    print("DF162_FOUR_FILE_RECEIPT " + json.dumps(row | {"guide_sha256":GUIDE, "entries":4,
          "archive_cli":"VERIFIED_NOT_INSTALLED", "native_install_replayed":False, "temp_absent":True}, sort_keys=True))
    if a.workflow_output:
        with a.workflow_output.open("a", encoding="utf-8", newline="\n") as stream:
            stream.write(f"outer={outer}\n")


if __name__ == "__main__":
    main()
