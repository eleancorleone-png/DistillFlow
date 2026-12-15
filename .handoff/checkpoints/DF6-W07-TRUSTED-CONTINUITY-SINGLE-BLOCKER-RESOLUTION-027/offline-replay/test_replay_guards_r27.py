import importlib.util
import json
from pathlib import Path
import unittest
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location("replay_r27",HERE/"replay_r27.py")
r=importlib.util.module_from_spec(spec)
spec.loader.exec_module(r)
class Guards(unittest.TestCase):
    def test_exact_source_locks(self):
        p=r.check_pins()
        old=json.loads((HERE/"sources-r26.json").read_bytes())
        self.assertEqual(sum(len(v["sha256"]) for v in old.values()),284)
        for lane,row in old.items():
            self.assertTrue(row["sha256"].items() <= p[lane]["sha256"].items())
    def test_temp_alias_fails_before_build(self):
        r.validate_temp(r"C:\Users\Test\Local Temp")
        for path in (r"C:\USERS~1\Temp",r"\\host\share\temp",r"C:\X\..\Temp",r"C:\X.\Temp"):
            with self.assertRaises(ValueError):
                r.validate_temp(path)
    def test_false_on_every_present_flag(self):
        for row in ({"accepted":False,"old_q02_accepted":True},
                    {"accepted":True,"old_q02_accepted":False},
                    {"accepted":0},{"production":False},
                    {"accepted":False,"qualified":True}):
            with self.assertRaises(ValueError):
                r.require_isolated(row)
        r.require_isolated({"accepted":False,"old_q02_accepted":False})
if __name__=="__main__":
    unittest.main(verbosity=2)
