import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import bundle_installer as installer


class CompanionOriginAdmissionTests(unittest.TestCase):
    def test_wrong_claim_never_calls_install_verifier(self):
        from unittest.mock import patch
        workspace=Path(tempfile.gettempdir()).resolve()/"approved-but-not-present"
        with patch.object(installer, "verify_installed", side_effect=AssertionError("must not read")):
            self.assertEqual(installer.verify_installed_companion_origin(
                approved_workspace=workspace,approved_label="companion@0.1.0",
                approved_identity=(1,2),claimed_root=workspace/"unapproved",
                archive="unused",package_sha256="0"*64),"HOLD")


class CompanionOriginTests(unittest.TestCase):
    def setUp(self):
        if os.name!="posix" or os.geteuid()==0:
            self.skipTest("requires the real POSIX installer under a non-root user")
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        source=self.root/"source"
        source.mkdir()
        (source/"reader.py").write_bytes(b"raise RuntimeError('this fixture must not execute')\n")
        self.archive=self.root/"companion.zip"
        installer.pack(source,self.archive,"distillflow-companion-candidate","0.1.0")
        self.pin=installer.digest(self.archive.read_bytes())
        self.workspace=self.root/"approved"
        self.workspace.mkdir()
        installer.consent_workspace(self.workspace,initialize=True)
        record=installer.install(self.workspace,self.archive.read_bytes(),self.pin)
        self.label=record["workspace_relative_path"]
        self.installed=self.workspace/self.label
        info=self.installed.lstat()
        self.identity=(info.st_dev,info.st_ino)

    def verify(self, **kw):
        args=dict(approved_workspace=self.workspace,approved_label=self.label,
                  approved_identity=self.identity,claimed_root=self.installed,
                  archive=self.archive,package_sha256=self.pin)
        return installer.verify_installed_companion_origin(**(args|kw))

    def test_actual_approved_package_readback(self):
        self.assertEqual(self.verify(),"PINNED_COMPANION_ORIGIN_MATCH")
        self.assertEqual(self.verify(package_sha256="0"*64),"HOLD")

    def test_actual_installer_scan_receives_explicit_native_identity(self):
        with self.assertRaises(installer.Held):
            installer.verify_installed(self.workspace,self.archive,self.pin,
                                       expected_install_identity=(self.identity[0]+1,self.identity[1]),
                                       expected_install_label=self.label)

    def test_same_bytes_from_other_root_not_authorized(self):
        clone=self.root/"copy"
        shutil.copytree(self.installed,clone)
        self.assertEqual(self.verify(claimed_root=clone),"HOLD")

    def test_installed_identity_replacement_even_at_same_name_is_held(self):
        original=self.workspace/"retired"
        self.installed.rename(original)
        shutil.copytree(original,self.installed)
        self.assertEqual(self.verify(),"HOLD")

    def test_linked_and_amended_member_are_held(self):
        child=self.installed/"reader.py"
        outside=self.root/"outside.py"
        outside.write_bytes(child.read_bytes())
        child.unlink()
        child.symlink_to(outside)
        self.assertEqual(self.verify(),"HOLD")
        child.unlink()
        child.write_bytes(b"# changed\n")
        self.assertEqual(self.verify(),"HOLD")
