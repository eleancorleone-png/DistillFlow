import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from discover_tools import discover

class RegistryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.pkg=self.root/"sample.zip"
        self.pkg.write_bytes(b"test bytes")
        self.base={"id":"example","version":"1.0.0","capabilities":["receipt"],"package":"sample.zip",
                   "sha256":hashlib.sha256(b"test bytes").hexdigest(),"entry":["read.py"],
                   "usage":"local_helper","review":"not_independently_reviewed"}
    def write(self, filename="a", **updates):
        (self.root/(filename+".tool.json")).write_text(json.dumps(dict(self.base,**updates)),encoding="utf-8")
    def test_refresh_sees_new_manifest_and_deletion(self):
        self.assertEqual(discover(self.root,[],False)["tools"],[])
        self.write()
        self.assertEqual(discover(self.root,["receipt"],False)["tools"][0]["status"],"PACKAGE_VERIFIED")
        (self.root/"a.tool.json").unlink()
        self.assertEqual(discover(self.root,[],False)["tools"],[])
    def test_filters_candidate(self):
        self.write(usage="integration_candidate")
        self.assertEqual(discover(self.root,[],False)["tools"],[])
        self.assertEqual(len(discover(self.root,["receipt"],True)["tools"]),1)
        self.assertEqual(discover(self.root,["unknown"],True)["tools"],[])
    def test_hash_mismatch_and_missing(self):
        self.write()
        self.pkg.write_bytes(b"changed")
        self.assertEqual(discover(self.root,[],False)["tools"][0]["status"],"PACKAGE_HASH_MISMATCH")
        self.pkg.unlink()
        self.assertEqual(discover(self.root,[],False)["tools"][0]["status"],"PACKAGE_UNAVAILABLE")
    def test_duplicate_refuses_selection(self):
        self.write()
        self.write("b",version="2.0.0")
        r=discover(self.root,[],True)
        self.assertEqual(r["status"],"INCOMPLETE")
        self.assertEqual(r["tools"][0]["status"],"CONFLICT")
        self.assertNotIn("entry",r["tools"][0])
    def test_invalid_path_not_read(self):
        self.write(package="../sample.zip")
        r=discover(self.root,[],True)
        self.assertEqual(r["status"],"INCOMPLETE")
        self.assertEqual(r["tools"],[])
    def test_never_executes_and_no_readiness_claim(self):
        self.write()
        r=discover(self.root,[],True)
        self.assertFalse(r["executed_any_tool"])
        self.assertEqual(r["tools"][0]["readiness"],"requires_caller_environment_check")
    def test_symlink_refused(self):
        target=self.root/"a.tool.json"
        self.write()
        (self.root/"b.tool.json").symlink_to(target)
        self.assertEqual(discover(self.root,[],True)["errors"][0]["status"],"UNVERIFIED_MANIFEST")

if __name__=="__main__":
    unittest.main(verbosity=2)
