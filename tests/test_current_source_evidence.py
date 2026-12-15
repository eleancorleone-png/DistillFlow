"""Explicit selected live-source comparison; native Windows FILE only."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from distillflow import FilePersonal, LocalContext, LocalContextError, LocalEntry, LocalVersion, manifest_sha256
from distillflow._ollama import digest
from distillflow.current_source_evidence import compare_current_sources


@unittest.skipUnless(os.name == "nt", "native FILE")
class CurrentSources(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory(dir=Path.cwd())))
        self.root = root / "project"
        self.root.mkdir()
        self.src = self.root / "main.py"
        self.src.write_bytes(b"x=1\n")
        self.old = root / "old.py"
        self.old.write_bytes(b"x=0\n")
        files = FilePersonal.initialize(root / "store.p30db", principal_id="op", project_id="p")
        def version(path):
            raw = path.read_bytes()
            return LocalVersion.from_delivery(
                files.deliver(files.approve_new(path, sha256=digest(raw), length=len(raw))))
        pin = files.installation
        catalog = (LocalEntry("main.py", version(self.src), version(self.old)),)
        self.view = self.enterContext(LocalContext.open(
            files, retained_installation=pin, entries=catalog,
            expected_manifest_sha256=manifest_sha256(pin, catalog)))
        self.pick = (("main.py", 0, 1),)

    def compare(self, *, root=None, selection=None):
        return compare_current_sources(self.view,
            source_root=self.root if root is None else root,
            selection=self.pick if selection is None else selection)

    def test_full_file_not_just_selected_span_and_only_exact_path(self):
        from distillflow import _file_personal_r30 as engine
        self.root.joinpath("secret.py").write_bytes(b"not selected")
        with patch.object(engine, "read_source", wraps=engine.read_source) as read:
            result = self.compare(selection=self.pick + (("main.py", 0, 2),))
        self.assertEqual(result["status"], "MATCHED_CURRENT_SELECTION")
        read.assert_called_once_with(str(self.src), digest(b"x=1\n"), 4)
        self.assertEqual(result["physical_io"], "UNKNOWN")
        self.assertFalse(result["authorized_dispatch"])
        self.src.write_bytes(b"x=2\n")  # selected span 'x' unchanged
        self.assertEqual(self.compare()["sources"][0]["status"], "CONTENT_DRIFT")

    def test_preflight_denies_outside_catalog_and_unsigned_slice(self):
        with patch("distillflow.current_source_evidence._boundary") as boundary:
            for bad in (("secret.py", 0, 1), ("main.py", 0, 5), ("main.py", 0, 1, 0)):
                with self.assertRaises(LocalContextError):
                    self.compare(selection=self.pick + (bad,))
            boundary.assert_not_called()

    def test_historical_only_does_not_access_root(self):
        with patch("distillflow.current_source_evidence._boundary") as boundary:
            result = self.compare(root=object(), selection=(("main.py", 0, 1, True),))
        boundary.assert_not_called()
        self.assertEqual(result["status"], "NO_CURRENT_INPUT")
        self.assertEqual(result["historical_only"], ("main.py",))

    def test_bad_root_absent_and_hardlink_fail_closed(self):
        from distillflow import _file_personal_r30 as engine
        self.src.unlink()
        with patch.object(engine, "read_source", wraps=engine.read_source) as read:
            for illegal in (".", self.root / ".." / "project", self.root):
                self.assertEqual(self.compare(root=illegal)["status"], "HOLD")
            os.link(self.old, self.src)
            self.assertEqual(self.compare()["status"], "HOLD")
            read.assert_not_called()

    def test_changed_size_rejected_before_file_content(self):
        from distillflow import _file_personal_r30 as engine
        self.src.write_bytes(b"x=1\n# new\n")
        with patch.object(engine, "read_source", wraps=engine.read_source) as read:
            self.assertEqual(self.compare()["sources"][0]["status"], "CONTENT_DRIFT")
            read.assert_not_called()

    def test_reparse_root_refused_even_for_matching_bytes(self):
        import _winapi
        from distillflow import _file_personal_r30 as engine
        junction = self.root.parent / "linked-project"
        self.assertFalse(junction.exists())
        _winapi.CreateJunction(str(self.root), str(junction))
        try:
            with patch.object(engine, "read_source", wraps=engine.read_source) as read:
                self.assertEqual(self.compare(root=junction)["status"], "HOLD")
                read.assert_not_called()
        finally:
            os.rmdir(junction)
