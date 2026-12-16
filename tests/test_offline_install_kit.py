"""W14 offline transport format tests; independently check static ZIP metadata."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile

# Existing packaging tools are intentionally standalone project build scripts.
TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
try:
    import build_personal_cloud_install_kit as kit
finally:
    sys.path.remove(str(TOOLS))


INNER = b"existing candidate zip bytes, not repacked"
INSTALLER = b"unchanged historical installer"
GUIDE = b"# Verify both externally held pins\n"
PRODUCT_COMMIT = "1"*40
PRODUCT_TREE = "2"*40
KIT_COMMIT = "3"*40
KIT_TREE = "4"*40
INSTALLER_BLOB = "5"*40
GUIDE_BLOB = "6"*40
RECEIPT = {"sha256": sha256(INNER).hexdigest(), "candidate_commit": PRODUCT_COMMIT,
           "candidate_tree": PRODUCT_TREE, "package_label": "distillflow-personal-cloud@0.9.0"}


class OfflineInstallKitTests(unittest.TestCase):
    def test_exact_members_unchanged_payloads_and_fixed_zip_metadata(self):
        first = kit._assemble(INNER, RECEIPT, INSTALLER, GUIDE, KIT_COMMIT)
        self.assertEqual(first, kit._assemble(INNER, dict(reversed(list(RECEIPT.items()))),
                                              INSTALLER, GUIDE, KIT_COMMIT))
        with ZipFile(BytesIO(first)) as z:
            self.assertEqual(z.namelist(), sorted(("INSTALL.md", "bundle_installer.py",
                                                  "distillflow-product.zip", "kit-manifest.json")))
            self.assertEqual(z.comment, b"")
            for info in z.infolist():
                self.assertFalse(info.is_dir())
                self.assertNotIn("/", info.filename)
                self.assertNotIn(chr(92), info.filename)
                self.assertEqual((info.compress_type, info.date_time, info.create_system, info.external_attr),
                                 (ZIP_STORED, (2020,1,1,0,0,0), 3, 0o100644 << 16))
            reference = {"INSTALL.md": GUIDE, "bundle_installer.py": INSTALLER,
                         "distillflow-product.zip": INNER}
            manifest = json.loads(z.read("kit-manifest.json"))
            self.assertEqual(manifest["schema"], "DF-PERSONAL-CLOUD-INSTALL-KIT/1")
            self.assertEqual(manifest["candidate_commit"], PRODUCT_COMMIT)
            self.assertEqual(manifest["candidate_tree"], PRODUCT_TREE)
            self.assertEqual(manifest["kit_source_commit"], KIT_COMMIT)
            self.assertEqual(manifest["package_label"], RECEIPT["package_label"])
            self.assertEqual(manifest["inner_sha256"], RECEIPT["sha256"])
            self.assertEqual(set(manifest["members"]), set(reference))
            self.assertNotIn("outer_sha256", manifest)
            for name, expected in reference.items():
                self.assertEqual(z.read(name), expected)
                self.assertEqual(manifest["members"][name],
                                 {"bytes":len(expected), "sha256":sha256(expected).hexdigest()})

    def test_changed_inner_digest_or_missing_fixed_member_refused(self):
        with self.assertRaisesRegex(ValueError, "inner archive differs"):
            kit._assemble(INNER+b"!", RECEIPT, INSTALLER, GUIDE, KIT_COMMIT)
        with self.assertRaisesRegex(ValueError, "member size"):
            kit._assemble(INNER, RECEIPT, INSTALLER, b"", KIT_COMMIT)

    def test_inner_and_installer_from_product_but_instructions_from_exact_tooling(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, dest = Path(tmp), Path(tmp)/"kit.zip"
            def inner_builder(repo_arg, path, commit):
                self.assertEqual((repo_arg, commit), (repo, PRODUCT_COMMIT))
                self.assertEqual(path.name, "distillflow-product.zip")
                path.write_bytes(INNER)
                return dict(RECEIPT)
            def get_tree(repo_arg, tree, paths):
                self.assertEqual(repo_arg, repo)
                expected = {(PRODUCT_TREE, (kit.INSTALLER_SOURCE,)): {kit.INSTALLER_SOURCE:INSTALLER_BLOB},
                            (KIT_TREE, (kit.GUIDE_SOURCE,)): {kit.GUIDE_SOURCE:GUIDE_BLOB}}
                return expected[(tree, paths)]
            def get_blob(repo_arg, blob, limit):
                self.assertEqual(repo_arg, repo)
                return {INSTALLER_BLOB:INSTALLER, GUIDE_BLOB:GUIDE}[blob]
            pins = {f"{KIT_COMMIT}^{{commit}}": KIT_COMMIT, f"{KIT_COMMIT}^{{tree}}": KIT_TREE}
            with patch.object(kit.product, "build", side_effect=inner_builder) as product, patch.object(
                    kit.product, "object_id", side_effect=lambda r, p: pins[p]), patch.object(
                    kit.product, "tree_files", side_effect=get_tree) as trees, patch.object(
                    kit.product, "read_blob", side_effect=get_blob):
                report = kit.build(repo, dest, PRODUCT_COMMIT, kit_source_commit=KIT_COMMIT)
                self.assertEqual(product.call_count, 1)
                self.assertEqual(trees.call_count, 2)
                self.assertEqual(report["installer_sha256"], sha256(INSTALLER).hexdigest())
                self.assertEqual(report["inner_sha256"], RECEIPT["sha256"])
                self.assertEqual(report["kit_source_commit"], KIT_COMMIT)
                self.assertEqual(report["bytes"], len(dest.read_bytes()))
                self.assertEqual(report["outer_sha256"], sha256(dest.read_bytes()).hexdigest())

    def test_existing_destination_neither_rebuilt_nor_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"kit.zip"
            dest.write_bytes(b"previous kit")
            with patch.object(kit.product, "build") as product:
                with self.assertRaisesRegex(ValueError, "output already exists"):
                    kit.build(Path(tmp), dest, PRODUCT_COMMIT, kit_source_commit=KIT_COMMIT)
                product.assert_not_called()
            self.assertEqual(dest.read_bytes(), b"previous kit")
