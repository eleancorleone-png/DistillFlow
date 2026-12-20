"""Portable archive/contract verification, not Windows acceptance."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path, PurePosixPath
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

TOOLS = Path(__file__).resolve().parents[1] / "tools"
with patch.object(sys, "path", [str(TOOLS), *sys.path]):
    import bundle_installer as installer
    import build_private_read_companion_141 as builder
    import private_read_companion_141 as companion
    from freeze_local_registration_host_140 import freeze


def archive(items):
    buf = BytesIO()
    with ZipFile(buf, "w") as out:
        for name, data in items:
            out.writestr(name, data)
    return buf.getvalue()


class CompanionArchive(unittest.TestCase):
    def setUp(self):
        current = {
            companion.SERVER: freeze((TOOLS / "local_mcpb_host_preview_128.py").read_bytes(),
                                     candidate=companion.S, label=companion.LABEL,
                                     archive_sha256=companion.P, launcher_sha256=companion.L),
            companion.CORE: (TOOLS / "local_preview_mcp_protocol.py").read_bytes(),
            companion.MCPB: (TOOLS / "mcpb_manifest_128.json").read_bytes(),
            companion.MCPB_SCHEMA: b"portable-test-schema",
            "sdk/mcp/__init__.py": b"",
            "sdk/mcp-1.30.0.dist-info/METADATA": b"Name: mcp\nVersion: 1.30.0\n",
            "sdk/win32/data.bin": b"synthetic",
            "sdk/win32/lib/data.bin": b"synthetic",
            "sdk/pywin32_system32/data.bin": b"synthetic",
        }
        self.members = list(current.items())
        self.runtime = {key: value for key, value in current.items() if key not in companion._AUX}
        changed = patch.object(companion, "SCHEMA", sha256(current[companion.MCPB_SCHEMA]).hexdigest())
        changed.start()
        self.addCleanup(changed.stop)

    def test_fixed_rotation_and_exact_runtime_allowlist(self):
        raw = archive(self.members)
        self.assertEqual(companion.read_assets(raw, sha256(raw).hexdigest(), installer.validate_names),
                         self.runtime)
        self.assertEqual(companion.directory_map(self.runtime)[PurePosixPath(".")], {"selection.json", "sdk", "server"})
        with self.assertRaises(ValueError):
            companion.read_assets(raw, "0"*64, installer.validate_names)

    def test_rejects_missing_members_foreign_controls_and_repinning(self):
        for items in (self.members[1:],
                      self.members + [("selection.json", b"not for product")],
                      self.members + [("server/other.py", b"not for product")],
                      self.members + [("sdk/../replacement", b"not for product")],
                      self.members + [("sdk/mcp/__INIT__.py", b"case alias")],
                      [(key, b"modified" if key == companion.SERVER else data) for key,data in self.members]):
            with self.subTest(len=len(items)):
                raw = archive(items)
                with self.assertRaises(ValueError):
                    companion.read_assets(raw, sha256(raw).hexdigest(), installer.validate_names)

    def test_lock_versions_are_exact_and_labeled(self):
        lock = (TOOLS / "local_mcp_preview_126_windows.lock").read_bytes()
        versions = builder.expected_versions(lock)
        self.assertEqual((versions["mcp"], versions["pywin32"]), ("1.30.0","311"))
        with self.assertRaises(ValueError):
            builder.expected_versions(lock + b"\n")

    @unittest.skipIf(sys.platform == "win32", "Linux negative only")
    def test_real_cli_refuses_native_prepare_before_any_write(self):
        with TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            before = set(root.iterdir())
            command = [sys.executable, "-I", "-B", "-S", str(TOOLS / "private_read_companion_141.py"),
                       "prepare", "--installer", str(root / "installer"),
                       "--product-archive", str(root / "product"),
                       "--product-workspace", str(root / "workspace"),
                       "--assets", str(root / "assets"), "--assets-sha256", "1"*64,
                       "--selection", str(root / "selection"), "--selection-sha256", "2"*64,
                       "--confirm-prepare"]
            done = subprocess.run(command, capture_output=True, check=False)
            self.assertEqual((done.returncode, done.stdout, done.stderr.strip()),
                             (2, b"", b"PRIVATE_READ_COMPANION_UNAVAILABLE"))
            self.assertEqual(set(root.iterdir()), before)


if __name__ == "__main__":
    unittest.main()
