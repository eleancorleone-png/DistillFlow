import hashlib
import importlib.util
import json
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("r24", HERE / "replay_r24.py")
r = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)

class Pins(unittest.TestCase):
    def test_good(self):
        self.assertGreaterEqual(sum(len(row["sha256"]) for row in r.check_pins().values()), 252)
    def test_original_W06_typo_precedes_git(self):
        old = r.W06_COMMIT
        try:
            r.W06_COMMIT = old.replace("9109", "910")
            with self.assertRaisesRegex(ValueError, "w06 commit"):
                r.check_pins()
        finally:
            r.W06_COMMIT = old
    def test_manifest_input(self):
        spec = importlib.util.spec_from_file_location("validator", HERE / "pin_contract_r24.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        raw = (HERE / "sources.json").read_bytes().replace(b"\r\n", b"\n")
        def verify(candidate, digest=r.MANIFEST_SHA256):
            return m.verify_manifest(candidate, digest, r.W06_COMMIT, r.W06_TREE)
        self.assertEqual(verify(raw), verify(raw.replace(b"\n", b"\r\n")))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            verify(raw.replace(b'"dev": {', b'"dev": {}, "dev": {', 1))
        for key, bad, error in [("commit", "a"*39, "dev commit"), ("tree", "g"*40, "dev tree"),
                                 ("commit", "a"*40, "pinned digest")]:
            pins = json.loads(raw)
            pins["dev"][key] = bad
            with self.assertRaisesRegex(ValueError, error):
                verify(json.dumps(pins).encode())

if __name__ == "__main__":
    unittest.main(verbosity=2)
