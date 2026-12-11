import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
DIGEST = hashlib.sha256(b"original").hexdigest()

class Locator(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name).resolve()
        self.root = self.base / "project"
        self.root.mkdir()
        self.file = self.root / "artifact.zip"
        self.file.write_bytes(b"original")
        self.manifest = self.base / "manifest.json"

    def run_cli(self, relative="artifact.zip", root=None, raw=None):
        self.manifest.write_text(raw if raw is not None else json.dumps({"schema":1,
          "items":[{"id":"x","relative_path":relative,"sha256":DIGEST}]}), encoding="utf-8")
        p = subprocess.run([sys.executable, "-I", "-B", str(HERE/"find_originals.py"),
            "--root", str(root or self.root), "--manifest", str(self.manifest)],
            capture_output=True, text=True, check=False)
        return p.returncode, json.loads(p.stdout)["items"][0]["status"] if p.stdout else None

    def test_matching_bytes(self):
        self.assertEqual(self.run_cli(), (0,"HASH_MATCH"))
        self.assertEqual(self.file.read_bytes(), b"original")

    def test_mismatch(self):
        self.file.write_bytes(b"counterfeit")
        self.assertEqual(self.run_cli(), (1,"HASH_MISMATCH"))

    def test_missing(self):
        self.assertEqual(self.run_cli("absent.zip"), (1,"NOT_FOUND_AT_LISTED_PATH"))

    def test_missing_root(self):
        self.assertEqual(self.run_cli(root=self.base/"missing"), (1,"ROOT_UNAVAILABLE"))

    def test_traversal_and_windows_special_paths(self):
        for name in ("../artifact.zip", "/artifact.zip", "aux.txt", "file:alternate", "AUX .txt", "folder//x"):
            self.assertEqual(self.run_cli(name), (2,None))

    def test_link_refused(self):
        link = self.root/"link.zip"
        try:
            link.symlink_to(self.file)
        except OSError:
            self.skipTest("host cannot create symlink")
        self.assertEqual(self.run_cli("link.zip"), (1,"UNAVAILABLE_OR_REFUSED"))

    def test_duplicate_key_refused(self):
        self.assertEqual(self.run_cli(raw='{"schema":1,"schema":1,"items":[]}'), (2,None))

    def test_wrong_type(self):
        (self.root/"fake.zip").mkdir()
        self.assertEqual(self.run_cli("fake.zip"), (1,"UNAVAILABLE_OR_REFUSED"))

    def test_known_manifest_valid(self):
        sys.path.insert(0, str(HERE))
        import find_originals
        self.assertEqual(len(list(find_originals.plan(json.loads((HERE/"w07-known.json").read_text())))),3)

if __name__ == "__main__":
    unittest.main(verbosity=2)
