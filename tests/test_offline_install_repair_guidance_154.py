"""Fresh isolated CLI tests using the shipped offline kit transport builder."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import build_personal_cloud_install_kit as kit
from bundle_installer import _verify_installed_next_action

PIN = "97fc8023495ea9d35bb9944b0111f0f780b065a59410fe1d02b1bd4604ff9237"
PAYLOAD = b"raise RuntimeError('DF154 synthetic member must not execute')\n"
LABEL = "df154-synthetic@0.1.0"
MARKER = ".df-workspace-bundles-v1"


class OfflineInstallRepairGuidanceTests(unittest.TestCase):
    def setUp(self):
        if not sys.platform.startswith("linux") or os.geteuid() == 0:
            self.skipTest("requires non-root Linux (enforced by the dedicated hosted job)")
        temp = tempfile.TemporaryDirectory(prefix="df154-private-sentinel-")
        self.addCleanup(temp.cleanup)
        self.scratch = Path(temp.name).resolve()
        self.assertNotIn(ROOT, self.scratch.parents)
        src = self.scratch / "src"
        src.mkdir()
        (src / "reader.py").write_bytes(PAYLOAD)
        raw = self.scratch / "input.zip"
        source_installer = ROOT / kit.INSTALLER_SOURCE
        output = self.invoke(source_installer, "pack", src, raw, "df154-synthetic", "0.1.0")
        self.assertEqual(output.returncode, 0)
        self.assertEqual(output.stderr, "")
        self.assertEqual(sha256(raw.read_bytes()).hexdigest(), PIN)
        # Use the production transport assembly with a fixed synthetic inner
        # pin. Candidate/tree strings below are fixture metadata, not provenance.
        receipt = dict(sha256=PIN, candidate_commit="1" * 40,
                       candidate_tree="2" * 40, package_label=LABEL)
        archive = self.scratch / "offline-kit.zip"
        archive.write_bytes(kit._assemble(raw.read_bytes(), receipt, source_installer.read_bytes(),
                                          (ROOT / kit.GUIDE_SOURCE).read_bytes(), "3" * 40))
        self.isolated = self.scratch / "standalone"
        self.isolated.mkdir()
        with ZipFile(archive) as zipped:
            self.assertEqual(set(zipped.namelist()), kit.MEMBERS)
            for name in sorted(kit.MEMBERS):
                (self.isolated / name).write_bytes(zipped.read(name))
        # No source tree, imports, build input or workspace in the CLI launch directory.
        raw.unlink()
        (src / "reader.py").unlink()
        src.rmdir()
        self.installer = self.isolated / kit.INSTALLER_NAME
        self.archive = self.isolated / kit.PRODUCT_NAME
        self.workspace = self.scratch / "explicitly-selected-private-workspace"
        self.workspace.mkdir()
        self.assertEqual(self.ok("init-workspace", self.workspace), {"status": "WORKSPACE_READY"})
        installed = self.ok("install", self.archive, "--sha256", PIN, "--workspace", self.workspace)
        self.assertEqual(installed["status"], "FILES_INSTALLED_NOT_EXECUTED")
        self.assertEqual(installed["workspace_relative_path"], LABEL)

    def invoke(self, script, *args):
        return subprocess.run([sys.executable, "-I", "-B", "-S", str(script), *map(str, args)],
                              cwd=script.parent if script.parent != ROOT / "tools" else self.scratch,
                              env={"PATH": os.defpath}, capture_output=True, text=True, timeout=10)

    def ok(self, *args):
        result = self.invoke(self.installer, *args)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stderr, "")
        return json.loads(result.stdout)

    def check_hold(self, reason, action, *, pin=PIN):
        def snapshot():
            return {p.relative_to(self.workspace).as_posix(): p.read_bytes()
                    for p in self.workspace.rglob("*") if p.is_file()}
        before = snapshot()
        actual = self.invoke(self.installer, "verify-installed", self.archive,
                             "--sha256", pin, "--workspace", self.workspace)
        self.assertEqual(actual.returncode, 2)
        self.assertEqual(actual.stdout, "")
        self.assertEqual(len(actual.stderr.splitlines()), 1)
        self.assertEqual(json.loads(actual.stderr), dict(status="HOLD", reason=reason, next_action=action))
        for sensitive in (str(self.scratch), self.workspace.name, self.archive.name, "reader.py", PIN):
            self.assertNotIn(sensitive, actual.stderr)
        self.assertEqual(snapshot(), before)

    def test_intact_packaged_installer_keeps_exact_stdout(self):
        positive = self.ok("verify-installed", self.archive, "--sha256", PIN, "--workspace", self.workspace)
        self.assertEqual(positive, dict(status="INSTALLED_TREE_MATCH", scope="PINNED_PACKAGE_TREE_AT_CHECK_TIME",
                                        sha256=PIN, workspace_relative_path=LABEL, file_count=2, directory_count=0))

    def test_wrong_independent_pin(self):
        self.check_hold("VERIFY_INSTALLED_ARCHIVE", "CHECK_ARCHIVE_AND_INDEPENDENT_PIN", pin="0" * 64)

    def test_missing_marker_keeps_original_reason(self):
        (self.workspace / MARKER).unlink()
        self.check_hold("VERIFY_INSTALLED_OBJECT", "CHECK_SELECTED_WORKSPACE")
        self.assertFalse((self.workspace / MARKER).exists())

    def test_modified_installed_member(self):
        member = self.workspace / LABEL / "reader.py"
        member.write_bytes(PAYLOAD.replace(b"DF154", b"CHG01"))
        self.check_hold("VERIFY_INSTALLED_CONTENT", "KEEP_INSTALL_UNCHANGED")

    def test_other_verb_error_keeps_old_schema(self):
        result = self.invoke(self.installer, "verify", self.archive, "--sha256", "0" * 64)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertEqual(set(json.loads(result.stderr)), {"reason", "status"})


class RepairGuidanceAdapterTests(unittest.TestCase):
    def test_unknown_legacy_failure_has_fixed_fallback(self):
        self.assertEqual(_verify_installed_next_action("UNKNOWN_LEGACY_REASON"),
                         "KEEP_INSTALL_UNCHANGED")


if __name__ == "__main__":
    unittest.main()
