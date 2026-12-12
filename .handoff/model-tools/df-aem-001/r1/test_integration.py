import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from registry import canonical, digest
import test_registry

CLI=Path(__file__).with_name("aem.py")

class Integration(unittest.TestCase):
    def test_archive_then_fresh_gate_and_deny_missing(self):
        with tempfile.TemporaryDirectory() as work:
            root=Path(work)
            s=root/"cas"
            def invoke(*args):
                r=subprocess.run([sys.executable,"-B",str(CLI),*map(str,args)],capture_output=True,text=True,timeout=15)
                return r.returncode,json.loads(r.stdout)
            self.assertEqual(invoke("init-private",s)[0],0)
            f=test_registry.GateTests(); f.setUp()
            # Rebind the fixture review's exact scope to immutable CAS locations.
            for x in f.doc["records"]:
                x["location"]="cas:private:sha256:"+x["sha256"]
            scope=f.check("review")["review_scope"]
            f.receipt(scope)
            f.rows["ir"]["location"]="cas:private:sha256:"+f.trust
            snap=root/"scope.json"; snap.write_bytes(canonical(f.doc))
            pin=digest(snap.read_bytes())
            for name in ("in","out","ir","dep"):
                if name=="dep":
                    code,out=invoke("gate-local",s,"close",snap,pin,"--review-pin",f.trust)
                    self.assertEqual(code,79)
                    self.assertFalse(out["allowed"])
                    self.assertEqual(out["technical_status"],"actual_run")
                row=f.rows[name]
                b=root/name; b.write_bytes(f.data[name])
                code,out=invoke("recover-local",s,"DF","t","r1",row["sha256"],row["size"],b)
                self.assertEqual(code,0,out)
            code,out=invoke("gate-local",s,"close",snap,pin,"--review-pin",f.trust)
            self.assertEqual(code,0,out)
            self.assertTrue(out["allowed"])
            self.assertFalse(out["task_closed"])
            self.assertEqual(invoke("gate-local",s,"close",snap,pin)[0],79)
if __name__=="__main__":
    unittest.main()
